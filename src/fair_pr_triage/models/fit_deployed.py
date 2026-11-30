"""Fit the deployed model and its fair thresholds, and write them to fair_pr_triage/artifacts/.

The deployed model is a logistic regression ("Logistic Regression" or "Logistic Regression + text"), refitted with the
hyperparameters selected by `train.py` (random search, repository-grouped 5-fold CV, PR-AUC) on the chronological
training split (oldest 70%), exactly as evaluated. Logistic regression is used because its explanations are exact.

Thresholds are chosen on out-of-fold *training* predictions only (see fair_pr_triage.app.deploy).

Usage: python -m fair_pr_triage.models.fit_deployed <dataset.parquet> <run_info.json> [model name] [artifacts_dir]
"""
from __future__ import annotations

import json
import pathlib
import sys

import joblib
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score
from sklearn.model_selection import GroupKFold, cross_val_predict

from fair_pr_triage.app.deploy import fair_thresholds
from fair_pr_triage.features import pipeline as fp

SEED = 42


def main():
    data, run_info = sys.argv[1], json.loads(pathlib.Path(sys.argv[2]).read_text(encoding="utf-8"))
    name = sys.argv[3] if len(sys.argv) > 3 else "Logistic Regression + text"
    out = pathlib.Path(sys.argv[4]) if len(sys.argv) > 4 else pathlib.Path(__file__).resolve().parents[1] / "artifacts"
    out.mkdir(parents=True, exist_ok=True)
    params = {k.replace("model__", ""): v for k, v in run_info["best_params"][name].items()}
    text = "+ text" in name

    df = fp.load_frame(data)
    train, test = fp.time_split(df, 0.7)
    Xtr, ytr = fp.xy(train)
    Xte, yte = fp.xy(test)
    model = fp.make_pipeline(LogisticRegression(class_weight="balanced", max_iter=4000, random_state=SEED,
                                                **{"solver": "saga", **params}), scale=True, text=text)
    oof = cross_val_predict(model, Xtr, ytr, groups=train["repo"].to_numpy(), cv=GroupKFold(5), method="predict_proba")[:, 1]
    model.fit(Xtr, ytr)
    s = model.predict_proba(Xte)[:, 1]

    newcomer = train["first_time_in_repo"].to_numpy() & ~train["is_agent"].to_numpy() & (train["repo_history_days"].to_numpy() >= 90)
    cfg = fair_thresholds(oof, ytr, newcomer)
    grid = np.linspace(0.05, 0.95, 181)
    t_acc = float(grid[np.argmax([((oof >= g) == ytr).mean() for g in grid])])
    cfg.update({
        "model_name": name,
        "model_file": "model.joblib",
        "hyperparameters": params,
        "n_train": int(len(train)),
        "n_repos": int(train["repo"].nunique()),
        "train_period": [str(train["created_at"].min())[:10], str(train["created_at"].max())[:10]],
        "test_pr_auc": round(float(average_precision_score(yte, s)), 4),
        "test_accuracy_at_accuracy_threshold": round(float(((s >= t_acc) == yte).mean()), 4),
        "sklearn_version": __import__("sklearn").__version__,
    })
    joblib.dump(model, out / "model.joblib", compress=3)
    (out / "deploy.json").write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    print(json.dumps(cfg, indent=2))


if __name__ == "__main__":
    main()
