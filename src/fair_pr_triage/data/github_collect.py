"""Collect pull requests for a list of repos from the GitHub GraphQL API.

Reads the token from the GITHUB_TOKEN environment variable (never from a file argument).
Writes one JSON object per PR to <out_dir>/prs.jsonl and per-request cost to <out_dir>/cost_log.csv.

Usage: python -m fair_pr_triage.data.github_collect <repos_csv> <out_dir> [since=2024-12-01] [cap_per_repo=1000]
"""
import csv
import http.client
import json
import os
import sys
import time
import urllib.error
import urllib.request

API = "https://api.github.com/graphql"

QUERY = """
query($owner: String!, $name: String!, $after: String, $pageSize: Int!) {
  rateLimit { cost remaining resetAt }
  repository(owner: $owner, name: $name) {
    nameWithOwner
    pullRequests(first: $pageSize, after: $after, orderBy: {field: CREATED_AT, direction: DESC}) {
      pageInfo { hasNextPage endCursor }
      nodes {
        databaseId number title body createdAt closedAt mergedAt state isDraft
        authorAssociation headRefName baseRefName
        additions deletions changedFiles
        author { __typename login ... on User { createdAt followers { totalCount } } }
        mergedBy { login }
        comments { totalCount }
        reviews { totalCount }
        labels(first: 10) { nodes { name } }
        closingIssuesReferences { totalCount }
        files(first: 100) { totalCount nodes { path additions deletions } }
        commits(first: 1) { totalCount nodes { commit { committedDate statusCheckRollup { state } } } }
      }
    }
  }
}
"""


def post(token, variables):
    req = urllib.request.Request(
        API,
        data=json.dumps({"query": QUERY, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json",
                 "User-Agent": "fair-pr-triage-research"},
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.loads(resp.read())


def fetch_page(token, variables):
    """Fetch one page, halving the page size on server errors and waiting out rate limits."""
    for attempt in range(6):
        try:
            data = post(token, variables)
        except urllib.error.HTTPError as e:
            if e.code in (502, 503, 504) and variables["pageSize"] > 10:
                variables["pageSize"] //= 2
                continue
            if e.code in (403, 429):
                time.sleep(60 * (attempt + 1))
                continue
            raise
        except (urllib.error.URLError, TimeoutError, http.client.IncompleteRead, ConnectionError):
            time.sleep(5 * (attempt + 1))
            continue
        if "errors" in data and not data.get("data", {}).get("repository"):
            return data, None
        rl = data["data"]["rateLimit"]
        if rl["remaining"] < 50:
            reset = time.mktime(time.strptime(rl["resetAt"], "%Y-%m-%dT%H:%M:%SZ")) - time.timezone
            time.sleep(max(0, reset - time.time()) + 5)
        return data, data["data"]["repository"]
    raise RuntimeError(f"giving up on {variables['owner']}/{variables['name']}")


def main():
    repos_csv, out_dir = sys.argv[1], sys.argv[2]
    since = sys.argv[3] if len(sys.argv) > 3 else "2024-12-01"
    cap = int(sys.argv[4]) if len(sys.argv) > 4 else 1000
    token = os.environ["GITHUB_TOKEN"]
    os.makedirs(out_dir, exist_ok=True)

    with open(repos_csv, newline="", encoding="utf-8") as f:
        repos = [row["full_name"] for row in csv.DictReader(f)]

    started = time.time()
    with open(os.path.join(out_dir, "prs.jsonl"), "w", encoding="utf-8") as out, \
         open(os.path.join(out_dir, "cost_log.csv"), "w", newline="", encoding="utf-8") as logf:
        log = csv.writer(logf)
        log.writerow(["repo", "page", "page_size", "prs_in_page", "cost", "remaining", "elapsed_s"])
        for i, full in enumerate(repos, 1):
            owner, name = full.split("/", 1)
            variables = {"owner": owner, "name": name, "after": None, "pageSize": 50}
            kept, page = 0, 0
            while True:
                page += 1
                data, repo = fetch_page(token, variables)
                if repo is None:
                    print(f"[{i}/{len(repos)}] {full}: error {data.get('errors')}", flush=True)
                    break
                rl = data["data"]["rateLimit"]
                nodes = repo["pullRequests"]["nodes"]
                log.writerow([full, page, variables["pageSize"], len(nodes), rl["cost"], rl["remaining"],
                              round(time.time() - started, 1)])
                logf.flush()
                stop = False
                for pr in nodes:
                    if pr["createdAt"] < since:
                        stop = True
                        break
                    pr["repo"] = repo["nameWithOwner"]
                    out.write(json.dumps(pr, ensure_ascii=False) + "\n")
                    kept += 1
                    if kept >= cap:
                        stop = True
                        break
                info = repo["pullRequests"]["pageInfo"]
                if stop or not info["hasNextPage"]:
                    break
                variables["after"] = info["endCursor"]
            print(f"[{i}/{len(repos)}] {full}: {kept} PRs, remaining={rl['remaining'] if repo else '?'}", flush=True)


if __name__ == "__main__":
    main()
