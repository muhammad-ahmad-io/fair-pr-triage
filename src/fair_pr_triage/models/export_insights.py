"""Export the evaluation results the web app's "Model lab" shows, into fair_pr_triage/artifacts/insights.json.

Everything comes from a training run's outputs (train.py) - nothing is recomputed or tuned here:
model comparison, ROC / precision-recall / budget curves, and the deployed model's test-set scores
with the newcomer flag, so the fairness slider in the UI works on the real held-out predictions.

Usage: python -m fair_pr_triage.models.export_insights <outputs_dir> [artifacts_dir]
"""
from __future__ import annotations

import json
import pathlib
import sys

import numpy as np
import pandas as pd
from sklearn.metrics import precision_recall_curve, roc_curve

CURVE_MODELS = ["Linear SVM (calibrated)", "Ensemble (LR + text, XGBoost)", "Logistic Regression + text", "MLP (neural net)",
                "XGBoost", "Logistic Regression", "Rule: anti-slop (lite)", "Rule: PR Slop Gate (lite)"]
COLUMNS = ["pr_auc", "roc_auc", "accuracy_acc_threshold", "precision", "recall", "f1", "brier", "recall_at_20pct",
           "precision_at_20pct", "budget20_fpr_first_time_humans", "budget20_fpr_everyone_else", "budget20_fpr_ratio_ft_vs_rest"]


def _thin(x: np.ndarray, y: np.ndarray, n: int = 80) -> list[list[float]]:
    idx = np.unique(np.linspace(0, len(x) - 1, min(n, len(x))).astype(int))
    return [[round(float(x[i]), 4), round(float(y[i]), 4)] for i in idx]


def build(out: pathlib.Path, deploy: dict) -> dict:
    full = pd.read_csv(out / "tables" / "model_comparison_full.csv", index_col=0)
    short = pd.read_csv(out / "tables" / "model_comparison.csv", index_col=0)
    full = full.join(short[[c for c in ("accuracy_acc_threshold",) if c in short and c not in full]])
    scores = pd.read_parquet(out / "metrics" / "test_scores.parquet")
    meta = pd.read_parquet(out / "metrics" / "test_meta.parquet")
    run = json.loads((out / "metrics" / "run_info.json").read_text(encoding="utf-8"))
    y = scores["y"].to_numpy()

    curves = {}
    for m in CURVE_MODELS:
        s = scores[m].to_numpy()
        fpr, tpr, _ = roc_curve(y, s)
        p, r, _ = precision_recall_curve(y, s)
        order = np.argsort(-s)
        budgets = np.linspace(0.05, 0.6, 12)
        curves[m] = {"roc": _thin(fpr, tpr), "pr": _thin(r[::-1], p[::-1]),
                     "budget": [[round(float(b), 3), round(float(y[order[:int(len(s) * b)]].sum() / y.sum()), 4)] for b in budgets]}

    newcomer = (meta["first_time_in_repo"] & ~meta["is_agent"] & (meta["repo_history_days"] >= 90)).to_numpy()
    deployed = deploy["model_name"]
    table = full[[c for c in COLUMNS if c in full]].round(3)  # same rounding as the report tables
    return {
        "split": run["split"],
        "deployed": {k: deploy[k] for k in ("model_name", "threshold_high_rest", "threshold_high_newcomer", "threshold_low", "budget")},
        "comparison": [{"model": m, **{k: (None if pd.isna(v) else float(v)) for k, v in r.items()}} for m, r in table.iterrows()],
        "curves": curves,
        "positive_rate": round(float(y.mean()), 4),
        # The deployed model's held-out predictions, for the interactive fairness explorer.
        "test": {"score": [round(float(v), 6) for v in scores[deployed]], "y": [int(v) for v in y],
                 "newcomer": [int(v) for v in newcomer]},
    }


def main():
    out = pathlib.Path(sys.argv[1])
    art = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else pathlib.Path(__file__).resolve().parents[1] / "artifacts"
    deploy = json.loads((art / "deploy.json").read_text(encoding="utf-8"))
    data = build(out, deploy)
    (art / "insights.json").write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    print(f"wrote {art / 'insights.json'} ({(art / 'insights.json').stat().st_size / 1e3:.0f} kB, {len(data['test']['y'])} test PRs)")


if __name__ == "__main__":
    main()
