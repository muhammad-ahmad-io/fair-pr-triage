"""Fair PR Triage: score GitHub pull requests by how likely they are to go unmerged, with reasons,
without penalising first-time contributors.

    from fair_pr_triage import score_pr, rank_queue

    result = score_pr("https://github.com/owner/repo/pull/123")   # needs a GitHub token
    print(result["risk"], result["band"])
    for reason in result["reasons"]:
        print(reason["feature"], reason["direction"])

    queue = rank_queue("owner/repo", limit=10)

The token comes from the `token` argument or the GITHUB_TOKEN environment variable.
"""
from __future__ import annotations

import os

__version__ = "0.3.1"
__all__ = ["score_pr", "rank_queue", "score_features", "model_info", "__version__"]


def _token(token: str | None) -> str:
    token = token or os.environ.get("GITHUB_TOKEN")
    if not token:
        raise ValueError("A GitHub token is needed to read pull requests. Pass token=... or set the GITHUB_TOKEN "
                         "environment variable (a fine-grained token with read-only public access is enough).")
    return token


def score_pr(url: str, token: str | None = None) -> dict:
    """Score one pull request from its GitHub link.

    Returns a dict with `risk` (0-1 chance it goes unmerged within 30 days), `band`
    ("likely to land" / "normal" / "review later"), `reasons` (the features that pushed the score up or down),
    `newcomer_threshold_applied`, and what the two rule-based filters (anti-slop, PR Slop Gate) would have done.
    """
    from fair_pr_triage.app.scoring import score_url
    return score_url(url, _token(token))


def rank_queue(repo: str, limit: int = 15, token: str | None = None) -> dict:
    """Score the open pull requests from outside contributors in a repository ("owner/repo" or its GitHub link)."""
    from fair_pr_triage.app.queue import fetch_queue
    return fetch_queue(repo, limit=limit, token=_token(token))


def score_features(row) -> dict:
    """Score a single-row pandas DataFrame you built yourself (same columns as the training data)."""
    from fair_pr_triage.app.scoring import score_row
    return score_row(row)


def model_info() -> dict:
    """The packaged model's name, training size and decision thresholds."""
    from fair_pr_triage.app.scoring import load
    cfg, _ = load()
    return {"model": cfg["model_name"], "n_train": cfg["n_train"], "n_repos": cfg["n_repos"],
            "train_period": cfg["train_period"], "test_pr_auc": cfg.get("test_pr_auc"),
            "thresholds": {k: cfg[k] for k in ("threshold_low", "threshold_high_rest", "threshold_high_newcomer")}}
