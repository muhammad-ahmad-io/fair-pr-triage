"""Fetch one pull request from GitHub and compute exactly the features the model was trained on.

Mirrors 05-src/data/build_dataset.py. `parity_check()` compares both on PRs from the dataset.
The token is read from the GITHUB_TOKEN environment variable.
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

import pandas as pd

from fair_pr_triage.app.context_live import fetch_context

API = "https://api.github.com/graphql"

PR_FIELDS = """
      databaseId number title body createdAt closedAt mergedAt state isDraft authorAssociation
      headRefName additions deletions changedFiles
      author { __typename login ... on User { createdAt followers { totalCount } } }
      closingIssuesReferences { totalCount }
      files(first: 100) { nodes { path } }
      commits(first: 1) { totalCount nodes { commit { statusCheckRollup { state } } } }
"""
REPO_FIELDS = "nameWithOwner stargazerCount forkCount primaryLanguage { name }"
PR_QUERY = """
query($owner: String!, $name: String!, $number: Int!) {
  repository(owner: $owner, name: $name) {
    %s
    pullRequest(number: $number) { %s }
  }
}
""" % (REPO_FIELDS, PR_FIELDS)
OPEN_QUERY = """
query($owner: String!, $name: String!, $n: Int!) {
  repository(owner: $owner, name: $name) {
    %s
    pullRequests(states: OPEN, first: $n, orderBy: {field: CREATED_AT, direction: DESC}) { nodes { %s } }
  }
}
""" % (REPO_FIELDS, PR_FIELDS)
COUNT_QUERY = """query($q: String!) { search(query: $q, type: ISSUE, first: 1) { issueCount } }"""

HISTORY_START = "2024-12-01"
AGENT_BRANCHES = {"codex/": "OpenAI_Codex", "copilot/": "Copilot", "cursor/": "Cursor"}
EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿]")
CODE_REF = re.compile(r"`[^`\n]+`|\b[\w/.-]+\.(py|js|ts|tsx|go|rs|java|rb|cpp|c|h|md|json|ya?ml)\b|\b\w+\(\)")
ISSUE_LINK = re.compile(r"(?i)(fix(es|ed)?|close[sd]?|resolve[sd]?)\s+#\d+")
TEST_PATH = re.compile(r"(?i)(^|/)(tests?|__tests__|spec)(/|$)|\.(test|spec)\.|_test\.")
DOC_PATH = re.compile(r"(?i)\.(md|rst|txt)$")
LOCK_PATH = re.compile(r"(?i)(package-lock\.json|yarn\.lock|pnpm-lock\.yaml|poetry\.lock|Cargo\.lock|go\.sum)$")
BLOCKED_PATH = re.compile(r"(?i)^(README\.md|SECURITY\.md|LICENSE(\.\w+)?|CODE_OF_CONDUCT\.md)$")


def _gql(query: str, variables: dict, token: str, attempts: int = 4) -> dict:
    """GraphQL call with retries for GitHub's transient 5xx errors and dropped connections."""
    for i in range(attempts):
        req = urllib.request.Request(API, data=json.dumps({"query": query, "variables": variables}).encode(),
                                     headers={"Authorization": f"bearer {token}", "Content-Type": "application/json",
                                              "User-Agent": "fair-pr-triage"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                data = json.loads(r.read())
            break
        except urllib.error.HTTPError as e:
            # 5xx = GitHub hiccup; 403/429 = secondary rate limit after a burst (wait as long as GitHub asks)
            if (e.code < 500 and e.code not in (403, 429)) or i == attempts - 1:
                raise
            wait = e.headers.get("Retry-After") if e.headers else None
            if wait and wait.isdigit():
                time.sleep(min(int(wait), 30))
                continue
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if i == attempts - 1:
                raise
        time.sleep(2 * (i + 1))
    if data.get("errors"):
        raise RuntimeError(data["errors"][0].get("message", "GitHub API error"))
    return data["data"]


def parse_pr_url(url: str):
    m = re.search(r"github\.com/([^/]+)/([^/]+)/pull/(\d+)", url)
    if not m:
        raise ValueError("Expected a URL like https://github.com/owner/repo/pull/123")
    return m.group(1), m.group(2), int(m.group(3))


def _count(q: str, token: str) -> int:
    return _gql(COUNT_QUERY, {"q": q}, token)["search"]["issueCount"]


def fetch_features(url: str, token: str | None = None) -> pd.DataFrame:
    """Fetch one PR from GitHub and return its single-row feature frame."""
    token = token or os.environ["GITHUB_TOKEN"]
    owner, name, number = parse_pr_url(url)
    repo = _gql(PR_QUERY, {"owner": owner, "name": name, "number": number}, token)["repository"]
    pr = repo["pullRequest"]
    created = datetime.fromisoformat(pr["createdAt"].replace("Z", "+00:00"))
    author = (pr.get("author") or {}).get("login") or "ghost"
    before = (created - timedelta(seconds=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    week_ago = (created - timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
    full = repo["nameWithOwner"]
    # Author history strictly before this PR, counted from the same start date as the training data
    # (collection began 2024-12-01) so the model sees features defined the way it was trained.
    prior_repo = _count(f"repo:{full} is:pr author:{author} created:{HISTORY_START}..{before}", token)
    prs_prev_7d = _count(f"repo:{full} is:pr created:{week_ago}..{before}", token)
    pr = repo["pullRequest"]
    context = fetch_context(_gql, full, author, created, (pr.get("additions") or 0) + (pr.get("deletions") or 0), token, HISTORY_START)
    return build_row(repo, prior_repo, prs_prev_7d, context)


def build_row(repo: dict, prior_repo: int, prs_prev_7d: int, context: dict | None = None) -> pd.DataFrame:
    """Pure function: GraphQL repository object (with `pullRequest`) + history counts + context features -> feature row.

    No network access, so it is unit-tested directly (tests/test_live_features.py).
    """
    pr = repo["pullRequest"]
    number = pr["number"]
    created = datetime.fromisoformat(pr["createdAt"].replace("Z", "+00:00"))
    author = (pr.get("author") or {}).get("login") or "ghost"
    body, title = pr.get("body") or "", pr.get("title") or ""
    paths = [n["path"] for n in (pr.get("files") or {}).get("nodes", [])]
    full = repo["nameWithOwner"]

    agent = None
    for prefix, a in AGENT_BRANCHES.items():
        if (pr.get("headRefName") or "").startswith(prefix):
            agent = a
    if agent is None:
        if re.search(r"(?i)Generated with Claude Code|Co-Authored-By: Claude", body):
            agent = "Claude_Code"
        elif re.search(r"(?i)Co-authored-by: Copilot", body):
            agent = "Copilot"
        elif re.search(r"(?i)Co-authored-by: Cursor", body):
            agent = "Cursor"

    author_created = (pr.get("author") or {}).get("createdAt")
    commit_nodes = (pr.get("commits") or {}).get("nodes") or []
    rollup = (commit_nodes[0]["commit"].get("statusCheckRollup") or {}) if commit_nodes else {}
    row = {
        "repo": full.lower(), "number": number, "created_at": created, "author": author,
        "agent": agent or "human", "is_agent": agent is not None,
        "first_time_in_repo": prior_repo == 0,
        "author_prior_prs_repo": prior_repo, "repo_prs_prev_7d": prs_prev_7d,
        "additions": pr["additions"], "deletions": pr["deletions"], "changed_files": pr["changedFiles"],
        "n_commits": pr["commits"]["totalCount"], "is_draft": pr["isDraft"],
        "title_len": len(title), "body_len": len(body), "body_empty": body.strip() == "",
        "body_lines": body.count("\n"), "body_has_code": "```" in body,
        "body_links_issue": bool(ISSUE_LINK.search(body)),
        "body_has_checklist": bool(re.search(r"(?i)- \[[ x]\]", body)),
        "body_has_url": bool(re.search(r"(?i)https?://", body)),
        "title_conventional": bool(re.match(r"^(feat|fix|docs|chore|refactor|test|ci|build|perf|style)(\(.+\))?!?:", title)),
        "title_wip": bool(re.search(r"(?i)\b(wip|draft|do not merge)\b", title)),
        "title_docs_typo": bool(re.search(r"(?i)\b(typo|readme|docs?)\b", title)),
        "n_linked_issues": pr["closingIssuesReferences"]["totalCount"],
        "test_files": sum(bool(TEST_PATH.search(p)) for p in paths),
        "doc_files": sum(bool(DOC_PATH.search(p)) for p in paths),
        "lockfiles": sum(bool(LOCK_PATH.search(p)) for p in paths),
        # calendar-day difference in local time, matching DuckDB date_diff('day', ...) in the dataset builder
        "author_account_age_days": (created.astimezone().date()
                                    - datetime.fromisoformat(author_created.replace("Z", "+00:00")).astimezone().date()).days
        if author_created else None,
        "author_followers": ((pr.get("author") or {}).get("followers") or {}).get("totalCount"),
        "repo_stars": repo["stargazerCount"], "repo_forks": repo["forkCount"],
        "repo_language": (repo.get("primaryLanguage") or {}).get("name") or "unknown",
        "created_hour_utc": created.astimezone(timezone.utc).hour,
        "created_dow": int(created.strftime("%w")),
        "ci_state": rollup.get("state") or "NONE",
        # raw fields for the rule baselines
        "title": title, "body": body, "head_ref": pr.get("headRefName"),
        "n_emoji": len(EMOJI.findall(title + " " + body)),
        "n_code_refs": len(CODE_REF.findall(body)),
        "touches_blocked_path": any(BLOCKED_PATH.search(p) for p in paths),
        "username_spammy": bool(re.fullmatch(r"\d+", author) or re.search(r"\d\d", author)
                                or re.search(r"(^|[-_])ai([-_]|$)", author.lower())),
        "paths": " ".join(paths),
        "url": f"https://github.com/{full}/pull/{number}", "state": pr["state"],
        # display only (never a feature: authorAssociation reflects today's status, see the leakage notes)
        "outside_contributor": (pr.get("authorAssociation") not in {"OWNER", "MEMBER", "COLLABORATOR"}
                                and (pr.get("author") or {}).get("__typename") == "User" and "bot" not in author.lower()),
        "merged_at": pr.get("mergedAt"),
    }
    row.update(context or {})
    return pd.DataFrame([row])
