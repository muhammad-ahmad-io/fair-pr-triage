"""Train, tune and evaluate all models + rule baselines for Fair PR Triage.

- Chronological 70/30 split (train on older PRs, test on newer).
- Hyperparameter search with GroupKFold by repository inside the training set
  (a repo never appears on both sides of a CV fold), scored by PR-AUC.
- Decision threshold picked on out-of-fold train predictions (best F1), never on test.
- Fairness audit at a fixed review budget (top 20% flagged) and at each tool's own rule.

Usage: python -m fair_pr_triage.models.train <dataset.parquet> <outputs_dir> [--quick]
"""
from __future__ import annotations

import json
import os
import sys
import time
import warnings

import joblib
import numpy as np
import pandas as pd
from scipy.stats import loguniform, randint, uniform
from sklearn.calibration import CalibratedClassifierCV
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score
from sklearn.model_selection import GroupKFold, RandomizedSearchCV, cross_val_predict
from sklearn.naive_bayes import GaussianNB
from sklearn.neural_network import MLPClassifier
from sklearn.svm import LinearSVC
from sklearn.tree import DecisionTreeClassifier
from xgboost import XGBClassifier

from fair_pr_triage.evaluation.metrics import best_f1_threshold, budget_metrics, fairness_audit, score_metrics, threshold_for_flag_rate  # noqa: E402
from fair_pr_triage.features import pipeline as fp
from fair_pr_triage.models.baselines import anti_slop_lite, pr_slop_gate_lite

warnings.filterwarnings("ignore", category=UserWarning)
N_JOBS = 4          # keep the laptop responsive
BUDGET = 0.20       # maintainers review the top 20% most suspicious PRs first
SEED = 42

# Author-history signals; dropped in the "newcomer-blind" variant to test whether fairness improves.
NEWCOMER_FEATURES = ["first_time_in_repo", "author_prior_prs_repo", "author_account_age_days", "author_followers",
                     "author_prior_merged_repo", "author_prior_resolved_repo", "author_prior_rejected_repo",
                     "author_last_outcome_repo", "author_open_prs_repo", "days_since_author_last_pr_repo",
                     "author_prior_merge_rate_repo", "repo_newcomer_merge_rate_90d"]


def model_specs(pos_weight: float, quick: bool):
    n_iter = 4 if quick else 12
    return {
        "Dummy (prior)": (DummyClassifier(strategy="prior"), {}, True, 0),
        "Logistic Regression": (
            LogisticRegression(class_weight="balanced", max_iter=3000),
            {"model__C": loguniform(1e-3, 1e2), "model__l1_ratio": [0.0, 0.5, 1.0],
             "model__solver": ["saga"]}, True, n_iter),
        "Logistic Regression + text": (
            LogisticRegression(class_weight="balanced", max_iter=4000, solver="saga", random_state=SEED),
            {"model__C": loguniform(0.03, 3.0)}, True, max(4, n_iter // 2)),
        "Gaussian Naive Bayes": (GaussianNB(), {"model__var_smoothing": loguniform(1e-11, 1e-5)}, True, n_iter),
        "Decision Tree": (
            DecisionTreeClassifier(class_weight="balanced", random_state=SEED),
            {"model__max_depth": randint(3, 16), "model__min_samples_leaf": randint(5, 200),
             "model__ccp_alpha": loguniform(1e-6, 1e-2)}, False, n_iter),
        "Random Forest": (
            RandomForestClassifier(n_estimators=300, class_weight="balanced_subsample", n_jobs=N_JOBS, random_state=SEED),
            {"model__max_depth": randint(4, 24), "model__min_samples_leaf": randint(1, 50),
             "model__max_features": uniform(0.2, 0.6)}, False, n_iter),
        "XGBoost": (
            XGBClassifier(n_estimators=400, tree_method="hist", eval_metric="aucpr", n_jobs=N_JOBS,
                          scale_pos_weight=pos_weight, random_state=SEED),
            {"model__learning_rate": loguniform(0.01, 0.3), "model__max_depth": randint(2, 9),
             "model__subsample": uniform(0.6, 0.4), "model__colsample_bytree": uniform(0.5, 0.5),
             "model__min_child_weight": loguniform(1, 50), "model__reg_lambda": loguniform(0.1, 20)}, False, n_iter),
        "Linear SVM (calibrated)": (
            CalibratedClassifierCV(LinearSVC(class_weight="balanced", max_iter=5000), cv=3),
            {"model__estimator__C": loguniform(1e-3, 10)}, True, n_iter),
        "MLP (neural net)": (
            MLPClassifier(hidden_layer_sizes=(64, 32), early_stopping=True, max_iter=300, random_state=SEED),
            {"model__alpha": loguniform(1e-5, 1e-1), "model__learning_rate_init": loguniform(1e-4, 1e-2),
             "model__hidden_layer_sizes": [(64,), (64, 32), (128, 64)]}, True, n_iter),
    }


def fit_one(name, estimator, params, scale, n_iter, Xtr, ytr, groups, features):
    pipe = fp.make_pipeline(estimator, scale=scale, features=features, text="+ text" in name)
    cv = GroupKFold(n_splits=5)
    t0 = time.time()
    if params and n_iter:
        search = RandomizedSearchCV(pipe, params, n_iter=n_iter, scoring="average_precision", cv=cv,
                                    n_jobs=1 if "Forest" in name or "XGB" in name else N_JOBS,
                                    random_state=SEED, refit=True)
        search.fit(Xtr, ytr, groups=groups)
        best, best_params, cv_score = search.best_estimator_, search.best_params_, search.best_score_
    else:
        best, best_params, cv_score = pipe.fit(Xtr, ytr), {}, np.nan
    oof = cross_val_predict(best, Xtr, ytr, groups=groups, cv=cv, method="predict_proba", n_jobs=1)[:, 1]
    thr = best_f1_threshold(ytr, oof)
    return best, {k: (v if isinstance(v, (int, float, str, list, tuple)) else str(v)) for k, v in best_params.items()}, cv_score, thr, time.time() - t0, oof


def main():
    data_path, out = sys.argv[1], sys.argv[2]
    quick = "--quick" in sys.argv
    for sub in ("metrics", "tables", "models"):
        os.makedirs(os.path.join(out, sub), exist_ok=True)

    df = fp.load_frame(data_path)
    train, test = fp.time_split(df, 0.7)
    Xtr, ytr = fp.xy(train)
    Xte, yte = fp.xy(test)
    groups = train["repo"].to_numpy()
    pos_weight = float((ytr == 0).sum() / max(1, (ytr == 1).sum()))
    split_info = {
        "rows_total": len(df), "rows_train": len(train), "rows_test": len(test),
        "train_period": [str(train["created_at"].min()), str(train["created_at"].max())],
        "test_period": [str(test["created_at"].min()), str(test["created_at"].max())],
        "pos_rate_train": float(ytr.mean()), "pos_rate_test": float(yte.mean()),
        "repos_train": int(train["repo"].nunique()), "repos_test": int(test["repo"].nunique()),
        "features": fp.FEATURES,
    }
    print(json.dumps({k: v for k, v in split_info.items() if k != "features"}, indent=2))

    rows, scores_out, params_out, oof_out = [], {"y": yte}, {}, {"y": ytr}

    def evaluate(name, scores, thr, is_prob, own_rule_flags=None, extra=None):
        m = score_metrics(yte, scores, thr, is_prob=is_prob)
        m.update(budget_metrics(yte, scores))
        budget_thr = threshold_for_flag_rate(scores, BUDGET)
        fa = fairness_audit(test, yte, scores >= budget_thr)
        m.update({f"budget20_{k}": v for k, v in fa.items()})
        if own_rule_flags is not None:
            fo = fairness_audit(test, yte, own_rule_flags)
            m.update({f"ownrule_{k}": v for k, v in fo.items()})
            m["ownrule_flag_rate"] = float(own_rule_flags.mean())
        m["model"] = name
        if extra:
            m.update(extra)
        rows.append(m)
        scores_out[name] = scores

    # Rule baselines (no training).
    s, flags = anti_slop_lite(test)
    evaluate("Rule: anti-slop (lite)", s, 4, False, own_rule_flags=flags)
    s, flags = pr_slop_gate_lite(test)
    evaluate("Rule: PR Slop Gate (lite)", s, 0.5, False, own_rule_flags=flags)

    blind = [f for f in fp.FEATURES if f not in NEWCOMER_FEATURES]
    for name, (est, params, scale, n_iter) in model_specs(pos_weight, quick).items():
        best, bp, cvs, thr, secs, oof = fit_one(name, est, params, scale, n_iter, Xtr, ytr, groups, fp.FEATURES)
        oof_out[name] = oof
        proba = best.predict_proba(Xte)[:, 1]
        evaluate(name, proba, thr, True, extra={"cv_pr_auc": cvs, "threshold": thr, "fit_seconds": round(secs, 1)})
        params_out[name] = bp
        joblib.dump(best, os.path.join(out, "models", f"{name.split(' (')[0].replace(' ', '_').lower()}.joblib"))
        print(f"{name:28s} cv PR-AUC={cvs:.3f}  test PR-AUC={rows[-1]['pr_auc']:.3f}  ({secs:.0f}s)", flush=True)

    # Ensemble: average of the text model and XGBoost (threshold from their averaged out-of-fold predictions).
    if "Logistic Regression + text" in scores_out and "XGBoost" in scores_out:
        ens_oof = (oof_out["Logistic Regression + text"] + oof_out["XGBoost"]) / 2
        ens = (scores_out["Logistic Regression + text"] + scores_out["XGBoost"]) / 2
        oof_out["Ensemble (LR + text, XGBoost)"] = ens_oof
        evaluate("Ensemble (LR + text, XGBoost)", ens, best_f1_threshold(ytr, ens_oof), True,
                 extra={"cv_pr_auc": float(average_precision_score(ytr, ens_oof)), "threshold": best_f1_threshold(ytr, ens_oof)})

    # Newcomer-blind XGBoost: same tuned settings, author-history features removed.
    xgb_params = {k.replace("model__", ""): v for k, v in params_out.get("XGBoost", {}).items()}
    est = XGBClassifier(n_estimators=400, tree_method="hist", eval_metric="aucpr", n_jobs=N_JOBS,
                        scale_pos_weight=pos_weight, random_state=SEED, **xgb_params)
    pipe = fp.make_pipeline(est, scale=False, features=blind)
    t0 = time.time()
    pipe.fit(Xtr[blind], ytr)
    oof = cross_val_predict(pipe, Xtr[blind], ytr, groups=groups, cv=GroupKFold(5), method="predict_proba")[:, 1]
    thr = best_f1_threshold(ytr, oof)
    oof_out["XGBoost (newcomer-blind)"] = oof
    proba = pipe.predict_proba(Xte[blind])[:, 1]
    evaluate("XGBoost (newcomer-blind)", proba, thr, True, extra={"threshold": thr, "fit_seconds": round(time.time() - t0, 1)})
    joblib.dump(pipe, os.path.join(out, "models", "xgboost_newcomer_blind.joblib"))

    res = pd.DataFrame(rows).set_index("model")
    res["accuracy"] = (res["tp"] + res["tn"]) / (res["tp"] + res["tn"] + res["fp"] + res["fn"])
    # accuracy when the threshold is tuned for accuracy (on out-of-fold training predictions, never on test)
    grid = np.linspace(0.05, 0.95, 181)
    for name in res.index:
        if name in oof_out and name in scores_out:
            t = grid[np.argmax([((oof_out[name] >= g) == ytr).mean() for g in grid])]
            res.loc[name, "accuracy_acc_threshold"] = ((scores_out[name] >= t) == yte).mean()
            res.loc[name, "acc_threshold"] = t
    res.to_csv(os.path.join(out, "tables", "model_comparison_full.csv"))
    cols = ["pr_auc", "roc_auc", "accuracy", "accuracy_acc_threshold", "precision", "recall", "specificity", "f1", "brier",
            "recall_at_20pct", "precision_at_20pct", "budget20_fpr_first_time_humans", "budget20_fpr_everyone_else",
            "budget20_fpr_ratio_ft_vs_rest"]
    res[cols].round(3).to_csv(os.path.join(out, "tables", "model_comparison.csv"))
    with open(os.path.join(out, "tables", "model_comparison.md"), "w", encoding="utf-8") as f:
        f.write(res[cols].round(3).to_markdown())
    pd.DataFrame(scores_out).to_parquet(os.path.join(out, "metrics", "test_scores.parquet"))
    # Out-of-fold train predictions: used to choose thresholds (incl. the fairness mitigation) without touching test.
    pd.DataFrame(oof_out).to_parquet(os.path.join(out, "metrics", "oof_train_scores.parquet"))
    train_meta = train[["repo", "number", "created_at", "is_agent", "first_time_in_repo", "repo_history_days"]]
    train_meta.reset_index(drop=True).to_parquet(os.path.join(out, "metrics", "train_meta.parquet"))
    test[["repo", "number", "created_at", "author", "agent", "is_agent", "first_time_in_repo", "repo_history_days"]] \
        .reset_index(drop=True).to_parquet(os.path.join(out, "metrics", "test_meta.parquet"))
    with open(os.path.join(out, "metrics", "run_info.json"), "w", encoding="utf-8") as f:
        json.dump({"split": split_info, "best_params": params_out, "budget": BUDGET, "seed": SEED,
                   "quick": quick, "newcomer_features_removed_in_blind": NEWCOMER_FEATURES}, f, indent=2, default=str)
    print(res[cols].round(3).to_string())


if __name__ == "__main__":
    main()
