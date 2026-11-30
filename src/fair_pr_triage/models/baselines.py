"""Rule-based baselines replicating the parts of two real slop filters that our data supports.

anti_slop_lite  — peakoss/anti-slop (AGPL-3.0), README defaults as of 2026-11-16.
                  We replicate 9 of its ~34 checks; the rest need data we do not collect
                  (profile completeness, fork rate, reactions, commit authorship, global merge ratio).
                  Real tool: close when failures >= max-failures (default 4).
pr_slop_gate_lite — allenwu-blip/pr-slop-gate (MIT), heuristics.js / decide.js.
                  We replicate 4 of 9 signals (aiBoilerplate, sprawl, lowEffortBody, title)
                  and renormalise their weights. Real tool: label at score >= 0.5.

Both return a continuous score (for PR-AUC / budget ranking) and the tool's own binary decision.
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

ANTI_SLOP_MAX_FAILURES = 4

_STRONG = re.compile(
    r"as an ai language model|as a large language model|i'?m an ai|i cannot (?:provide|assist|browse)"
    r"|here'?s the (?:updated|improved|enhanced) (?:code|version)"
    r"|let me know if you need any further (?:changes|help|assistance)", re.I)
_FILLER = re.compile(
    r"improves? code quality|follows? best practices|enhances? the codebase"
    r"|for better (?:performance|maintainability|readability)"
    r"|various (?:improvements|enhancements|changes)|significantly improves?", re.I)
_ISSUE_REF = re.compile(r"(?:fix(?:es|ed)?|close[sd]?|resolve[sd]?)\s+#\d+", re.I)
_VAGUE_TITLE = re.compile(r"^update\b|\b(?:improve|enhance|optimi[sz]e)\b.*\b(?:codebase|performance|quality)\b", re.I)


def anti_slop_failures(df: pd.DataFrame) -> pd.DataFrame:
    body = df["body"].fillna("")
    checks = pd.DataFrame({
        "blocked_source_branch": df["head_ref"].isin(["main", "master"]),
        "max_changed_files_50": df["changed_files"] > 50,
        "max_changed_lines_10000": (df["additions"] + df["deletions"]) > 10000,
        "require_description": body.str.strip() == "",
        "max_description_length_2500": body.str.len() > 2500,
        "max_emoji_count_2": df["n_emoji"] > 2,
        "max_code_references_5": df["n_code_refs"] > 5,
        "blocked_paths": df["touches_blocked_path"].astype(bool),
        "spam_username": df["username_spammy"].astype(bool),
        "min_account_age_30d": df["author_account_age_days"] < 30,
    }, index=df.index)
    return checks


def anti_slop_lite(df: pd.DataFrame):
    checks = anti_slop_failures(df)
    failures = checks.sum(axis=1).to_numpy(dtype=float)
    return failures, failures >= ANTI_SLOP_MAX_FAILURES


def pr_slop_gate_lite(df: pd.DataFrame):
    body = df["body"].fillna("")
    title = df["title"].fillna("")
    text = title + "\n" + body

    strong = text.str.contains(_STRONG)
    filler_hits = text.str.count(_FILLER)
    ai_boiler = np.where(strong, 1.0, np.select([filler_hits >= 3, filler_hits == 2, filler_hits == 1], [0.9, 0.6, 0.3], 0.0))

    files, lines = df["changed_files"].fillna(0), (df["additions"] + df["deletions"]).fillna(0)
    sprawl = (np.select([files >= 30, files >= 15, files >= 8], [0.6, 0.35, 0.15], 0.0)
              + np.select([lines >= 2000, lines >= 800], [0.4, 0.2], 0.0)
              + np.where((df["lockfiles"] > 0) & (files >= 8), 0.15, 0.0))
    sprawl = np.clip(sprawl, 0, 1)

    has_ref = body.str.contains(_ISSUE_REF)
    blen = body.str.strip().str.len()
    low_effort = np.select(
        [has_ref, blen == 0, blen < 40, (filler_hits > 0) & (blen < 400)], [0.0, 0.7, 0.4, 0.4], 0.0)

    title_sig = np.select([title.str.strip() == "", title.str.contains(_VAGUE_TITLE)], [0.4, 0.3], 0.0)

    weights = {"ai": 0.3, "sprawl": 0.15, "low": 0.1, "title": 0.05}
    total = sum(weights.values())
    score = (weights["ai"] * ai_boiler + weights["sprawl"] * sprawl
             + weights["low"] * low_effort + weights["title"] * title_sig) / total
    fired = (np.vstack([ai_boiler, sprawl, low_effort, title_sig]) >= 0.3).sum(axis=0)
    score = np.clip(score + np.select([fired >= 3], [0.08], 0.0), 0, 1)
    return score, score >= 0.5
