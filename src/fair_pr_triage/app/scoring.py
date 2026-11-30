"""Scoring core shared by the web demo and the GitHub Action: load the model, score a PR, explain the score.

Run (GITHUB_TOKEN set):  uvicorn fair_pr_triage.app.server:app --port 8000
The model and deploy.json are read from $FPT_OUTPUTS, default: the packaged fair_pr_triage/artifacts.
Then open http://127.0.0.1:8000
"""
from __future__ import annotations

import json
import os
import pathlib
from functools import lru_cache

import joblib
import numpy as np
import pandas as pd

from fair_pr_triage.app.deploy import band as queue_band
from fair_pr_triage.app.live_features import fetch_features
from fair_pr_triage.features import pipeline as fp
from fair_pr_triage.models.baselines import anti_slop_failures, anti_slop_lite, pr_slop_gate_lite

PACKAGED = pathlib.Path(__file__).resolve().parents[1] / "artifacts"


def artifacts_dir() -> pathlib.Path:
    """$FPT_OUTPUTS (a training-run outputs dir or an artifacts dir) or the packaged artifacts."""
    d = pathlib.Path(os.environ.get("FPT_OUTPUTS", PACKAGED))
    return d / "models" if (d / "models" / "deploy.json").exists() else d


@lru_cache(maxsize=1)
def load():
    """(config, model) — loaded once, on first use."""
    d = artifacts_dir()
    cfg = json.loads((d / "deploy.json").read_text(encoding="utf-8"))
    return cfg, joblib.load(d / cfg["model_file"])

FRIENDLY = {
    "author_prior_prs_repo": "author's earlier PRs to this repo",
    "first_time_in_repo": "first PR to this repo",
    "author_account_age_days": "author account age",
    "author_followers": "author followers",
    "repo_stars": "repository popularity (stars)",
    "repo_forks": "repository forks",
    "repo_prs_prev_7d": "repo's PR load in the past week",
    "body_len": "description length", "body_lines": "description lines", "body_empty": "empty description",
    "title_len": "title length", "additions": "lines added", "deletions": "lines deleted",
    "changed_files": "files changed", "n_commits": "number of commits", "test_files": "test files touched",
    "doc_files": "documentation files touched", "lockfiles": "lockfiles touched",
    "body_links_issue": "links an issue", "n_linked_issues": "linked issues", "body_has_code": "code block in description",
    "body_has_checklist": "checklist in description", "body_has_url": "links in description",
    "title_conventional": "conventional-commit title", "title_wip": "WIP/draft title", "title_docs_typo": "docs/typo title",
    "is_agent": "made by an AI coding agent", "is_draft": "opened as draft",
    "created_hour_utc": "hour opened (UTC)", "created_dow": "day of week opened",
    "repo_prior_merge_rate_90d": "repo's merge rate for outside PRs (last 90 days)",
    "repo_newcomer_merge_rate_90d": "repo's merge rate for first-time contributors (last 90 days)",
    "repo_prior_resolved_90d": "outside PRs the repo decided on (last 90 days)",
    "repo_median_merge_hours_30d": "repo's typical time to merge (hours)",
    "repo_merges_prev_7d": "repo's merges in the past week", "repo_hours_since_last_merge": "hours since the repo's last merge",
    "repo_open_outside_backlog": "outside PRs waiting in the repo", "size_vs_repo_merged_median": "size vs. the repo's typical merged PR",
    "author_prior_merged_repo": "author's merged PRs in this repo", "author_prior_resolved_repo": "author's decided PRs in this repo",
    "author_prior_rejected_repo": "author's rejected PRs in this repo", "author_last_outcome_repo": "outcome of the author's last PR here",
    "author_open_prs_repo": "author's other open PRs here", "days_since_author_last_pr_repo": "days since the author's last PR here",
    "author_prior_merge_rate_repo": "author's merge rate in this repo",
}


def explain(row: pd.DataFrame, top: int = 6):
    """Per-feature contributions to the log-odds (exact for the linear model)."""
    _, model = load()
    prep, est = model.named_steps["prep"], model.named_steps["model"]
    names = list(prep.get_feature_names_out())
    x = prep.transform(row[fp.FEATURES + [fp.TEXT]])
    x = np.asarray(x.todense() if hasattr(x, "todense") else x)[0]
    if hasattr(est, "coef_"):
        contrib = est.coef_[0] * x
    else:  # tree models: SHAP
        import shap
        contrib = shap.TreeExplainer(est).shap_values(x.reshape(1, -1))
        contrib = np.asarray(contrib)[-1] if np.ndim(contrib) == 3 else np.asarray(contrib).ravel()
    order = np.argsort(-np.abs(contrib))[:top]
    out = []
    vocab = getattr(prep.named_transformers_.get("txt"), "vocabulary_", {}) if hasattr(prep, "named_transformers_") else {}
    for i in order:
        name = names[i]
        if name in vocab and name not in FRIENDLY:  # a word or two-word phrase from the PR text
            out.append({"feature": f'text mentions "{name}"', "raw": name, "effect": float(contrib[i]),
                        "direction": "raises risk" if contrib[i] > 0 else "lowers risk"})
            continue
        base = next((k for k in FRIENDLY if name == k or name.startswith(k + "_")), None)
        label = FRIENDLY.get(base, name.replace("_", " "))
        if base is None and "_" in name:
            label = name.replace("ci_state_", "CI on first commit = ").replace("agent_", "agent = ").replace("repo_language_", "language = ")
        if base is not None and base in row.columns:  # show the PR's actual value next to the reason
            v = row[base].iloc[0]
            if base == "author_last_outcome_repo":
                v = {1: "merged", 0: "rejected"}.get(int(v), "none yet")
            elif isinstance(v, (bool, np.bool_)):
                v = "yes" if v else "no"
            elif isinstance(v, (int, float, np.integer, np.floating)):
                v = f"{v:.2f}" if base.endswith(("_rate_90d", "_rate_repo", "_median")) else f"{v:,.0f}"
            label = f"{label}: {v}"
        out.append({"feature": label, "raw": name, "effect": float(contrib[i]),
                    "direction": "raises risk" if contrib[i] > 0 else "lowers risk"})
    return out


def score_url(url: str, token: str | None = None) -> dict:
    return score_row(fetch_features(url, token))


def prepare(row: pd.DataFrame) -> pd.DataFrame:
    """Fill the defaults a live row may lack, so it matches the training columns."""
    row = row.copy()
    row["agent"] = row["agent"].fillna("human")
    for c in fp.CONTEXT:  # missing history -> NaN, filled by the training-set median inside the pipeline
        if c not in row.columns:
            row[c] = np.nan
    return row


def score_row(row: pd.DataFrame) -> dict:
    """Score one feature row (from fetch_features / build_row)."""
    cfg, model = load()
    row = fp.add_text(prepare(row))
    p = float(model.predict_proba(row[fp.FEATURES + [fp.TEXT]])[0, 1])
    newcomer = bool(row["first_time_in_repo"].iloc[0]) and not bool(row["is_agent"].iloc[0])
    band, high = queue_band(p, newcomer, cfg)  # newcomer-fair thresholds
    as_fail, as_close = anti_slop_lite(row)
    psg_score, psg_label = pr_slop_gate_lite(row)
    checks = anti_slop_failures(row).iloc[0]
    r = row.iloc[0]
    return {
        "url": r["url"], "title": r["title"], "author": r["author"],
        "first_time_in_repo": bool(r["first_time_in_repo"]), "agent": r["agent"],
        "risk": p, "band": band, "model": cfg["model_name"], "threshold_used": high, "newcomer_threshold_applied": newcomer,
        "reasons": explain(row),
        "anti_slop": {"failures": int(as_fail[0]), "would_close": bool(as_close[0]),
                      "failed_checks": [k for k, v in checks.items() if v]},
        "pr_slop_gate": {"score": float(psg_score[0]), "would_label": bool(psg_label[0])},
        "actual": {"state": r["state"], "merged_at": r["merged_at"]},
        "outside_contributor": bool(r.get("outside_contributor", True)),
    }
