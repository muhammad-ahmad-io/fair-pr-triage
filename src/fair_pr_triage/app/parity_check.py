"""Train/serve parity check: recompute features live from GitHub for random dataset PRs and compare.

Usage (GITHUB_TOKEN set): python -m fair_pr_triage.app.parity_check <dataset.parquet> [n=8] [seed=7]
"""
import os
import sys

import numpy as np
import pandas as pd

from fair_pr_triage.app.live_features import fetch_features
from fair_pr_triage.features.pipeline import FEATURES

# Features that legitimately differ between collection time and now.
CURRENT_STATE = {"repo_stars", "repo_forks", "author_followers", "repo_language"}

ds = pd.read_parquet(sys.argv[1])
n = int(sys.argv[2]) if len(sys.argv) > 2 else 8
seed = int(sys.argv[3]) if len(sys.argv) > 3 else 7
ds["agent"] = ds["agent"].fillna("human")
ds["repo_language"] = ds["repo_language"].fillna("unknown")

mism = {}
for _, r in ds.sample(n, random_state=seed).iterrows():
    live = fetch_features(f"https://github.com/{r.repo}/pull/{r.number}").iloc[0]
    for c in FEATURES:
        a, b = r[c], live[c]
        num = isinstance(a, (int, float, np.integer, np.floating)) and not pd.isna(a) and not pd.isna(b)
        same = (pd.isna(a) and pd.isna(b)) or str(a).lower() == str(b).lower() or (num and float(a) == float(b))
        if not same:
            mism.setdefault(c, []).append((r.repo, int(r.number), a, b))

print(f"exact match on {sum(c not in mism for c in FEATURES)}/{len(FEATURES)} features across {n} PRs")
for c, v in mism.items():
    print(f"{c:28s} {'(current-state, expected)' if c in CURRENT_STATE else 'MISMATCH'}  e.g. {v[:2]}")
