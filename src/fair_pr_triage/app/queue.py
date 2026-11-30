"""Rank a repository's open pull requests: the maintainer's queue view.

History is fetched once for the repository and once per author, then every PR's features are computed from it
(the same `context_from_history` the single-PR path uses), so a queue of 15 PRs costs a handful of API calls.
Each PR also reports how it would be treated by a single threshold, so the UI can show what the newcomer-fair
threshold changes.
"""
from __future__ import annotations

import os
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

from fair_pr_triage.app.context_live import _search, context_from_history
from fair_pr_triage.app.live_features import HISTORY_START, OPEN_QUERY, _gql, build_row
from fair_pr_triage.app.scoring import load, score_row


def parse_repo(text: str) -> tuple[str, str]:
    m = re.search(r"(?:github\.com/)?([\w.-]+)/([\w.-]+?)(?:\.git)?/?$", text.strip())
    if not m:
        raise ValueError("Expected owner/repo or https://github.com/owner/repo")
    return m.group(1), m.group(2)


def outside_contributor(pr: dict) -> bool:
    """The population the model was trained on: outside, human authors (no owners, members, collaborators or bots)."""
    return bool(build_row({"nameWithOwner": "x/y", "stargazerCount": 0, "forkCount": 0, "pullRequest": pr}, 0, 0)
                .iloc[0]["outside_contributor"])


def _ts(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def fetch_queue(repo: str, limit: int = 15, token: str | None = None) -> dict:
    token = token or os.environ["GITHUB_TOKEN"]
    owner, name = parse_repo(repo)
    r = _gql(OPEN_QUERY, {"owner": owner, "name": name, "n": max(1, min(limit, 25))}, token)["repository"]
    if r is None:
        raise ValueError(f"Repository {owner}/{name} not found")
    nodes = [p for p in r["pullRequests"]["nodes"] if p]
    prs = [p for p in nodes if outside_contributor(p)]
    skipped = [{"number": p["number"], "url": f"https://github.com/{r['nameWithOwner']}/pull/{p['number']}", "title": p["title"],
                "author": (p.get("author") or {}).get("login") or "ghost", "why": "maintainer or bot (not what the model was trained on)"}
               for p in nodes if not outside_contributor(p)]
    full = r["nameWithOwner"]
    if not prs:
        return {"repo": full, "items": [], "skipped": skipped, "protected_newcomers": 0}
    t0s = [_ts(p["createdAt"]) for p in prs]
    since = (min(t0s) - timedelta(days=180)).strftime("%Y-%m-%dT%H:%M:%SZ")
    authors = sorted({(p.get("author") or {}).get("login") or "ghost" for p in prs} - {"ghost"})
    with ThreadPoolExecutor(max_workers=6) as pool:  # the GitHub searches are independent: run them together
        repo_job = pool.submit(_search, _gql, f"repo:{full} is:pr created:>={since}", token, 10)
        author_jobs = {a: pool.submit(_search, _gql, f"repo:{full} is:pr author:{a} created:>={HISTORY_START}", token, 2)
                       for a in authors}
        repo_prs = repo_job.result()
        author_prs = {a: j.result() for a, j in author_jobs.items()}
    cfg, _ = load()
    items = []
    for pr, t0 in zip(prs, t0s):
        author = (pr.get("author") or {}).get("login") or "ghost"
        mine = author_prs.get(author, [])
        prior = sum(1 for x in mine if x["created_at"] < t0)
        prev7 = sum(1 for x in repo_prs if t0 - timedelta(days=7) <= x["created_at"] < t0)
        size = (pr.get("additions") or 0) + (pr.get("deletions") or 0)
        ctx = context_from_history(t0, author, size, repo_prs, mine)
        res = score_row(build_row({**{k: r[k] for k in ("nameWithOwner", "stargazerCount", "forkCount", "primaryLanguage")},
                                   "pullRequest": pr}, prior, prev7, ctx))
        newcomer = res["newcomer_threshold_applied"]
        items.append({
            "url": res["url"], "number": pr["number"], "title": res["title"], "author": author,
            "created_at": pr["createdAt"], "is_draft": pr["isDraft"], "first_time_in_repo": res["first_time_in_repo"],
            "agent": res["agent"], "risk": res["risk"], "band": res["band"], "threshold_used": res["threshold_used"],
            "newcomer": newcomer,
            # What a single threshold (no fairness fix) would have done with this PR:
            "band_single_threshold": "review later" if res["risk"] >= cfg["threshold_high_rest"] else res["band"],
            "top_reason": res["reasons"][0]["feature"] if res["reasons"] else "",
            "top_reason_direction": res["reasons"][0]["direction"] if res["reasons"] else "",
            "anti_slop_would_close": res["anti_slop"]["would_close"],
        })
    items.sort(key=lambda d: -d["risk"])
    return {"repo": full, "items": items, "skipped": skipped,
            "protected_newcomers": sum(1 for i in items if i["band_single_threshold"] == "review later" and i["band"] != "review later")}
