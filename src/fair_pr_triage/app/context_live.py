"""Track-record ("context") features for a live PR, mirroring data/context_features.py.

`context_from_history` is a pure function (unit-tested); `fetch_context` gets its inputs from the GitHub search API.
Every feature uses only events before the PR's creation time t0.

Known approximation (documented in the project notes and checked by the parity check): live history covers the 180 days
before t0, while training used the full history since 2024-12-01, so "first PR to the repo" for *earlier* PRs
(used by repo_newcomer_merge_rate_90d) is judged on a shorter window.
"""
from __future__ import annotations

import statistics
from datetime import datetime, timedelta

# Smoothing priors measured on the training data (outside, human PRs).
GLOBAL_MERGE_RATE = 0.769666
NEWCOMER_MERGE_RATE = 0.501924
K = 10
OUTSIDE = {"CONTRIBUTOR", "NONE"}

SEARCH_QUERY = """
query($q: String!, $after: String, $first: Int!) {
  search(query: $q, type: ISSUE, first: $first, after: $after) {
    pageInfo { hasNextPage endCursor }
    nodes { ... on PullRequest { createdAt closedAt mergedAt authorAssociation additions deletions author { login __typename } } }
  }
}
"""


def _ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")) if s else None


def normalise(nodes: list[dict]) -> list[dict]:
    """GraphQL search nodes -> plain records."""
    out = []
    for n in nodes:
        if not n:
            continue
        a = n.get("author") or {}
        out.append({"created_at": _ts(n["createdAt"]), "closed_at": _ts(n.get("closedAt")), "merged_at": _ts(n.get("mergedAt")),
                    "assoc": n.get("authorAssociation"), "author": a.get("login") or "ghost", "author_type": a.get("__typename"),
                    "size": (n.get("additions") or 0) + (n.get("deletions") or 0)})
    return out


def _is_outside(p):
    return p["assoc"] in OUTSIDE and p["author_type"] == "User" and "bot" not in p["author"].lower()


def context_from_history(t0: datetime, author: str, size: int, repo_prs: list[dict], author_prs: list[dict]) -> dict:
    """Compute the 15 context features from records of earlier PRs (see normalise())."""
    d90, d30, d7 = t0 - timedelta(days=90), t0 - timedelta(days=30), t0 - timedelta(days=7)
    first_at = {}
    for p in repo_prs + author_prs:
        if p["created_at"] < t0:
            first_at[p["author"]] = min(first_at.get(p["author"], p["created_at"]), p["created_at"])
    outside = [p for p in repo_prs if _is_outside(p)]

    def resolved_90(ps):
        return [p for p in ps if p["closed_at"] and d90 <= p["closed_at"] < t0]

    res90 = resolved_90(outside)
    merged90 = [p for p in res90 if p["merged_at"] and p["merged_at"] < t0]
    new90 = [p for p in res90 if first_at.get(p["author"]) == p["created_at"]]
    new_merged90 = [p for p in new90 if p["merged_at"] and p["merged_at"] < t0]
    merged_30 = [p for p in repo_prs if p["merged_at"] and d30 <= p["merged_at"] < t0]
    merged_90 = [p for p in repo_prs if p["merged_at"] and d90 <= p["merged_at"] < t0]
    merged_before = [p["merged_at"] for p in repo_prs if p["merged_at"] and p["merged_at"] < t0]

    a_out = [p for p in author_prs if _is_outside(p)]
    a_merged = [p for p in author_prs if p["created_at"] < t0 and p["merged_at"] and p["merged_at"] < t0]
    a_resolved = [p for p in a_out if p["closed_at"] and p["closed_at"] < t0]
    a_rejected = [p for p in a_resolved if not p["merged_at"]]
    a_open = [p for p in a_out if p["created_at"] < t0 and (p["closed_at"] is None or p["closed_at"] >= t0)]
    a_earlier = [p["created_at"] for p in author_prs if p["created_at"] < t0]
    last = max(a_resolved, key=lambda p: p["closed_at"]) if a_resolved else None
    med_size = statistics.median([p["size"] for p in merged_90]) if merged_90 else None

    return {
        "repo_prior_resolved_90d": len(res90),
        "repo_prior_merge_rate_90d": (len(merged90) + K * GLOBAL_MERGE_RATE) / (len(res90) + K),
        "repo_newcomer_merge_rate_90d": (len(new_merged90) + K * NEWCOMER_MERGE_RATE) / (len(new90) + K),
        "repo_median_merge_hours_30d": statistics.median([(p["merged_at"] - p["created_at"]).total_seconds() / 3600 for p in merged_30]) if merged_30 else None,
        "repo_merges_prev_7d": sum(1 for p in repo_prs if p["merged_at"] and d7 <= p["merged_at"] < t0),
        "repo_hours_since_last_merge": (t0 - max(merged_before)).total_seconds() / 3600 if merged_before else None,
        "repo_open_outside_backlog": sum(1 for p in outside if d90 <= p["created_at"] < t0 and (p["closed_at"] is None or p["closed_at"] >= t0)),
        "size_vs_repo_merged_median": size / max(1, med_size) if med_size is not None else float(size),
        "author_prior_merged_repo": len(a_merged),
        "author_prior_resolved_repo": len(a_resolved),
        "author_prior_rejected_repo": len(a_rejected),
        "author_last_outcome_repo": (1 if last["merged_at"] else 0) if last else -1,
        "author_open_prs_repo": len(a_open),
        "days_since_author_last_pr_repo": (t0 - max(a_earlier)).total_seconds() / 86400 if a_earlier else -1,
        "author_prior_merge_rate_repo": (len(a_merged) + 2 * GLOBAL_MERGE_RATE) / (max(len(a_resolved), len(a_merged)) + 2),
    }


def _search(gql, q: str, token: str, max_pages: int) -> list[dict]:
    import urllib.error
    nodes, after, first = [], None, 100
    for _ in range(max_pages * 4):
        try:
            s = gql(SEARCH_QUERY, {"q": q, "after": after, "first": first}, token)["search"]
        except urllib.error.HTTPError as e:  # GitHub times out on large result pages: retry with smaller pages
            if e.code >= 500 and first > 25:
                first //= 2
                continue
            raise
        nodes += s["nodes"]
        if not s["pageInfo"]["hasNextPage"]:
            break
        after = s["pageInfo"]["endCursor"]
    return normalise(nodes)


def fetch_context(gql, full: str, author: str, t0: datetime, size: int, token: str, history_start: str) -> dict:
    """Fetch the repository's last 180 days of PRs and the author's PRs, then compute the features."""
    before = (t0 - timedelta(seconds=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    since = (t0 - timedelta(days=180)).strftime("%Y-%m-%dT%H:%M:%SZ")
    repo_prs = _search(gql, f"repo:{full} is:pr created:{since}..{before}", token, max_pages=10)
    author_prs = _search(gql, f"repo:{full} is:pr author:{author} created:{history_start}..{before}", token, max_pages=3)
    return context_from_history(t0, author, size, repo_prs, author_prs)
