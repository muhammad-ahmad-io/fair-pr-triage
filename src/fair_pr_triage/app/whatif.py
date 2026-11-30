"""What-if coach: how would the model's risk change if the contributor changed something they control?

Only contributor-controllable edits are tried (link an issue, add tests, write a description, mark ready,
split the PR, ...), and only the ones that apply to this PR. Each edit is re-scored with the deployed model.
These are the model's associations, not causal promises, and the UI says so.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from fair_pr_triage.app.scoring import load
from fair_pr_triage.features import pipeline as fp

HELPS = 0.01  # minimum drop in risk to suggest an edit


def risk(row: pd.DataFrame) -> float:
    """Deployed-model risk for a prepared feature row (see scoring.prepare)."""
    _, model = load()
    r = fp.add_text(row.copy())
    return float(model.predict_proba(r[fp.FEATURES + [fp.TEXT]])[0, 1])


def _edits(r: pd.Series) -> list[tuple[str, str, dict]]:
    """(key, label, column updates) for every edit that applies to this PR."""
    out = []
    if not r["body_links_issue"]:
        out.append(("link_issue", "Link the issue this PR fixes (\"Fixes #123\")",
                    {"body_links_issue": True, "n_linked_issues": max(1, int(r["n_linked_issues"] or 0))}))
    if (r["test_files"] or 0) == 0:
        out.append(("add_tests", "Add or update a test",
                    {"test_files": 1, "changed_files": int(r["changed_files"]) + 1}))
    if r["body_empty"] or (r["body_len"] or 0) < 200:
        out.append(("describe", "Write a short description of what changed and why",
                    {"body_empty": False, "body_len": 600, "body_lines": 12}))
    if r["is_draft"]:
        out.append(("ready", "Mark the PR ready for review", {"is_draft": False, "title_wip": False}))
    elif r["title_wip"]:
        out.append(("no_wip", "Remove \"WIP\" from the title", {"title_wip": False}))
    size_ratio = r.get("size_vs_repo_merged_median")
    if size_ratio is not None and not pd.isna(size_ratio) and size_ratio > 2:
        k = float(size_ratio)  # shrink to the size of a typical merged PR in this repository
        out.append(("split", "Split it into smaller PRs of a typical size for this project",
                    {"additions": int(np.ceil(r["additions"] / k)), "deletions": int(np.ceil(r["deletions"] / k)),
                     "changed_files": max(1, int(np.ceil(r["changed_files"] / k))), "size_vs_repo_merged_median": 1.0}))
    if not r["title_conventional"]:
        out.append(("conventional", "Use a conventional title, e.g. \"fix(parser): ...\"", {"title_conventional": True}))
    return out


def what_if(row: pd.DataFrame, base_risk: float | None = None) -> list[dict]:
    """Re-score each applicable edit; most helpful first. `row` is the prepared row used for the score."""
    base = risk(row) if base_risk is None else base_risk
    r = row.iloc[0]
    results = []
    for key, label, updates in _edits(r):
        edited = row.copy()
        for col, val in updates.items():
            edited[col] = val
        after = risk(edited)
        # Only edits that lower the risk by at least one point are offered as advice: the model learned
        # associations, so an edit that "raises" risk (e.g. linking an issue, in some repos) is not a real penalty.
        results.append({"key": key, "change": label, "risk_before": base, "risk_after": after, "delta": after - base,
                        "helps": after - base <= -HELPS})
    return sorted(results, key=lambda d: d["delta"])
