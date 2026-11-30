"""Feature definitions and the leakage-free preprocessing pipeline for Fair PR Triage.

Every feature here is known at the moment a PR is opened. Columns listed in LEAKY_OR_META
are never passed to a model.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler

TARGET = "y_not_merged_30d"

# Identifiers, outcome, and anything that reflects state after creation or current status.
LEAKY_OR_META = [
    "repo", "number", "pr_id", "created_at", "author", "aidev_agent",
    "y_not_merged_30d", "y_closed_unmerged", "state", "hours_to_close", "assoc", "author_prior_merged_repo_approx",
    "author_prior_prs_any",
]
# author_prior_prs_any is excluded: it counts PRs across *our sampled repos only*, a sampling artifact
# that a live tool cannot reproduce (found by the parity check in app/parity_check.py).
# author_prior_merged_repo_approx is superseded by the exact, time-respecting author_prior_merged_repo (CONTEXT).

NUMERIC_LOG = [
    "additions", "deletions", "changed_files", "n_commits",
    "title_len", "body_len", "body_lines", "n_linked_issues",
    "test_files", "doc_files", "lockfiles",
    "author_prior_prs_repo", "repo_prs_prev_7d",
    "author_account_age_days", "author_followers", "repo_stars", "repo_forks",
]
NUMERIC_RAW = ["created_hour_utc", "created_dow"]
BOOLEAN = [
    "is_agent", "first_time_in_repo", "is_draft", "body_empty", "body_has_code",
    "body_links_issue", "body_has_checklist", "body_has_url", "title_conventional",
    "title_wip", "title_docs_typo",
]
CATEGORICAL = ["agent", "repo_language", "ci_state"]

# Track record of the repository and the author, computed strictly from events before the PR was opened
# (data/context_features.py). Some use -1 for "no history", hence the signed log transform.
CONTEXT = [
    "repo_prior_resolved_90d", "repo_prior_merge_rate_90d", "repo_newcomer_merge_rate_90d",
    "repo_median_merge_hours_30d", "repo_merges_prev_7d", "repo_hours_since_last_merge",
    "repo_open_outside_backlog", "size_vs_repo_merged_median",
    "author_prior_merged_repo", "author_prior_resolved_repo", "author_prior_rejected_repo",
    "author_last_outcome_repo", "author_open_prs_repo", "days_since_author_last_pr_repo",
    "author_prior_merge_rate_repo",
]

FEATURES = NUMERIC_LOG + NUMERIC_RAW + BOOLEAN + CATEGORICAL + CONTEXT
TEXT = "text"  # title + description + touched file paths + branch name (text models only)

# Group used by the fairness audit: first-time, human (non-agent) authors.
FAIRNESS_GROUP = {"first_time_in_repo": True, "is_agent": False}


def _tokens(s: pd.Series) -> pd.Series:
    return s.fillna("").astype(str).str.replace(r"[/._-]", " ", regex=True)


def add_text(df: pd.DataFrame) -> pd.DataFrame:
    """The text column used by text models: title, description, file paths and branch name."""
    parts = [df.get("title", pd.Series("", index=df.index)).fillna(""),
             df.get("body", pd.Series("", index=df.index)).fillna("").str.slice(0, 5000),
             _tokens(df.get("paths", pd.Series("", index=df.index))).str.slice(0, 3000),
             "branch " + _tokens(df.get("head_ref", pd.Series("", index=df.index)))]
    df[TEXT] = parts[0] + " \n " + parts[1] + " \n " + parts[2] + " \n " + parts[3]
    return df


def load_frame(path: str) -> pd.DataFrame:
    df = pd.read_parquet(path)
    df["agent"] = df["agent"].fillna("human")
    df["repo_language"] = df["repo_language"].fillna("unknown")
    for c in BOOLEAN:
        df[c] = df[c].fillna(False).astype(bool)
    df = add_text(df)
    df = df.sort_values("created_at").reset_index(drop=True)
    return df


def time_split(df: pd.DataFrame, train_frac: float = 0.7):
    """Chronological split: the earliest `train_frac` of PRs train, the rest test."""
    cut = int(len(df) * train_frac)
    return df.iloc[:cut].copy(), df.iloc[cut:].copy()


def _to_float(x):
    return np.asarray(x, dtype=float)


def _log1p_clip(x):
    return np.log1p(np.clip(np.asarray(x, dtype=float), 0, None))


def _signed_log1p(x):
    x = np.asarray(x, dtype=float)
    return np.sign(x) * np.log1p(np.abs(x))


def make_preprocessor(scale: bool = True, features: list[str] | None = None, text: bool = False) -> ColumnTransformer:
    """Fit on train only. Tree models can pass scale=False. `features` restricts the columns used.

    text=True adds TF-IDF word and bigram features of the TEXT column (fitted on training folds only).
    """
    keep = set(features or FEATURES)
    num_log_steps = [("impute", SimpleImputer(strategy="median")),
                     ("log1p", FunctionTransformer(_log1p_clip, feature_names_out="one-to-one"))]
    num_raw_steps = [("impute", SimpleImputer(strategy="median"))]
    ctx_steps = [("impute", SimpleImputer(strategy="median")),
                 ("slog1p", FunctionTransformer(_signed_log1p, feature_names_out="one-to-one"))]
    if scale:
        for steps in (num_log_steps, num_raw_steps, ctx_steps):
            steps.append(("scale", StandardScaler()))
    parts = [
        ("num_log", Pipeline(num_log_steps), [c for c in NUMERIC_LOG if c in keep]),
        ("num_raw", Pipeline(num_raw_steps), [c for c in NUMERIC_RAW if c in keep]),
        ("bool", FunctionTransformer(_to_float, feature_names_out="one-to-one"), [c for c in BOOLEAN if c in keep]),
        ("cat", OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=50, sparse_output=False),
         [c for c in CATEGORICAL if c in keep]),
        ("ctx", Pipeline(ctx_steps), [c for c in CONTEXT if c in keep]),
    ]
    if text:
        parts.append(("txt", TfidfVectorizer(ngram_range=(1, 2), min_df=5, max_features=30000, sublinear_tf=True), TEXT))
    return ColumnTransformer([p for p in parts if p[2]], remainder="drop", verbose_feature_names_out=False,
                             sparse_threshold=0.3 if text else 0)


def make_pipeline(estimator, scale: bool = True, features: list[str] | None = None, text: bool = False) -> Pipeline:
    return Pipeline([("prep", make_preprocessor(scale=scale, features=features, text=text)), ("model", estimator)])


def xy(df: pd.DataFrame):
    """All model inputs (tabular features + the text column; each pipeline selects what it uses) and the target."""
    return df[FEATURES + [TEXT]], df[TARGET].astype(int).to_numpy()
