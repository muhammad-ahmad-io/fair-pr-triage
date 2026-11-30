"""Evaluation helpers: threshold metrics, budget metrics and the fairness audit."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import (average_precision_score, brier_score_loss, confusion_matrix, f1_score,
                             precision_score, recall_score, roc_auc_score)


def threshold_for_flag_rate(scores: np.ndarray, flag_rate: float) -> float:
    """Score above which the top `flag_rate` share of PRs are flagged."""
    return float(np.quantile(scores, 1 - flag_rate))


def best_f1_threshold(y: np.ndarray, scores: np.ndarray) -> float:
    cands = np.unique(np.quantile(scores, np.linspace(0.5, 0.99, 50)))
    f1s = [f1_score(y, scores >= t, zero_division=0) for t in cands]
    return float(cands[int(np.argmax(f1s))])


def score_metrics(y: np.ndarray, scores: np.ndarray, threshold: float, is_prob: bool = True) -> dict:
    pred = scores >= threshold
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    out = {
        "pr_auc": average_precision_score(y, scores),
        "roc_auc": roc_auc_score(y, scores) if len(np.unique(y)) > 1 else np.nan,
        "precision": precision_score(y, pred, zero_division=0),
        "recall": recall_score(y, pred, zero_division=0),
        "specificity": tn / (tn + fp) if (tn + fp) else np.nan,
        "f1": f1_score(y, pred, zero_division=0),
        "flag_rate": pred.mean(),
        "tp": int(tp), "fp": int(fp), "tn": int(tn), "fn": int(fn),
    }
    out["brier"] = brier_score_loss(y, scores) if is_prob else np.nan
    return out


def budget_metrics(y: np.ndarray, scores: np.ndarray, budgets=(0.1, 0.2, 0.3)) -> dict:
    """If maintainers review the top-k% most suspicious PRs first, what share of the wasted PRs do they catch?"""
    out = {}
    order = np.argsort(-scores, kind="stable")
    for b in budgets:
        k = max(1, int(round(len(scores) * b)))
        top = order[:k]
        out[f"recall_at_{int(b * 100)}pct"] = y[top].sum() / max(1, y.sum())
        out[f"precision_at_{int(b * 100)}pct"] = y[top].mean()
    return out


def fairness_audit(df: pd.DataFrame, y: np.ndarray, flagged: np.ndarray) -> dict:
    """False-positive rate (a good PR flagged as waste) for first-time humans vs everyone else."""
    good = y == 0
    ft_human = df["first_time_in_repo"].to_numpy() & ~df["is_agent"].to_numpy()
    if "repo_history_days" in df:
        ft_human &= df["repo_history_days"].to_numpy() >= 90  # only where the first-time flag is reliable
    rest = ~ft_human

    def fpr(mask):
        m = good & mask
        return flagged[m].mean() if m.sum() else np.nan

    fpr_ft, fpr_rest = fpr(ft_human), fpr(rest)
    return {
        "n_good_first_time_humans": int((good & ft_human).sum()),
        "fpr_first_time_humans": fpr_ft,
        "fpr_everyone_else": fpr_rest,
        "fpr_ratio_ft_vs_rest": fpr_ft / fpr_rest if fpr_rest else np.nan,
    }
