"""Fair decision thresholds for the deployed model.

All thresholds come from out-of-fold *training* predictions, never from the test set:

- threshold_high_rest      flag threshold for returning contributors and AI agents;
                           re-filled so the overall flag rate stays at the review budget
- threshold_high_newcomer  stricter threshold for first-time human contributors, chosen so their
                           false-positive rate matches everyone else's (equality of opportunity, Hardt et al. 2016)
- threshold_low            below this a PR is shown as "likely to land" (training median)
"""
from __future__ import annotations

import numpy as np

GRID = np.linspace(0, 1, 801)


def _fpr(flags: np.ndarray, y: np.ndarray, mask: np.ndarray) -> float:
    good = (y == 0) & mask
    return float(flags[good].mean()) if good.any() else float("nan")


def fair_thresholds(scores: np.ndarray, y: np.ndarray, newcomer: np.ndarray, budget: float = 0.20) -> dict:
    scores, y, newcomer = np.asarray(scores, float), np.asarray(y, int), np.asarray(newcomer, bool)
    base = float(np.quantile(scores, 1 - budget))
    fpr_rest = _fpr(scores >= base, y, ~newcomer)
    t_new = float(min((t for t in GRID if t >= base), key=lambda t: abs(_fpr(scores >= t, y, newcomer) - fpr_rest)))
    t_rest = float(min(GRID, key=lambda t: abs(np.where(newcomer, scores >= t_new, scores >= t).mean() - budget)))
    flags = np.where(newcomer, scores >= t_new, scores >= t_rest)
    return {
        "budget": budget,
        "threshold_high_rest": round(t_rest, 4),
        "threshold_high_newcomer": round(t_new, 4),
        "threshold_low": round(float(np.median(scores)), 4),
        "fairness": "group-aware thresholds (equalised false-positive rate for first-time human contributors), chosen on training data",
        "train_check": {"fpr_newcomer": round(_fpr(flags, y, newcomer), 3), "fpr_rest": round(_fpr(flags, y, ~newcomer), 3),
                        "flag_rate": round(float(flags.mean()), 3)},
    }


def band(risk: float, newcomer: bool, cfg: dict) -> tuple[str, float]:
    """Queue band for one PR, and the threshold that was applied."""
    high = cfg["threshold_high_newcomer"] if newcomer else cfg["threshold_high_rest"]
    if risk >= high:
        return "review later", high
    return ("normal" if risk >= cfg["threshold_low"] else "likely to land"), high
