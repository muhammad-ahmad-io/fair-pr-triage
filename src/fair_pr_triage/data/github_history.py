"""Lightweight history pass: every PR (author, created, merged) in each repo back to a start date.

The main collector capped busy repos at their newest 1,000 PRs, which truncated author history.
This pass fetches only the fields needed to count an author's prior PRs exactly.

Usage (GITHUB_TOKEN set): python -m fair_pr_triage.data.github_history <repos.txt> <out.jsonl> [since=2024-12-01]
Repos already present in <out.jsonl> are skipped, so the run can be resumed.
"""
import http.client
import json
import os
import sys
import time
import urllib.error
import urllib.request

API = "https://api.github.com/graphql"
QUERY = """
query($owner: String!, $name: String!, $after: String) {
  rateLimit { remaining resetAt }
  repository(owner: $owner, name: $name) {
    pullRequests(first: 100, after: $after, orderBy: {field: CREATED_AT, direction: DESC}) {
      pageInfo { hasNextPage endCursor }
      nodes { databaseId createdAt mergedAt author { login __typename } }
    }
  }
}
"""


def post(token, variables):
    for attempt in range(8):
        try:
            req = urllib.request.Request(API, data=json.dumps({"query": QUERY, "variables": variables}).encode(),
                                         headers={"Authorization": f"bearer {token}", "Content-Type": "application/json",
                                                  "User-Agent": "fair-pr-triage-research"})
            with urllib.request.urlopen(req, timeout=90) as r:
                data = json.loads(r.read())
            rl = (data.get("data") or {}).get("rateLimit") or {}
            if rl and rl["remaining"] < 50:
                reset = time.mktime(time.strptime(rl["resetAt"], "%Y-%m-%dT%H:%M:%SZ")) - time.timezone
                time.sleep(max(0, reset - time.time()) + 5)
            return data
        except urllib.error.HTTPError as e:
            time.sleep(60 if e.code in (403, 429) else 5 * (attempt + 1))
        except (urllib.error.URLError, TimeoutError, http.client.IncompleteRead, ConnectionError):
            time.sleep(5 * (attempt + 1))
    raise RuntimeError("giving up")


def main():
    repos_txt, out_path = sys.argv[1], sys.argv[2]
    since = sys.argv[3] if len(sys.argv) > 3 else "2024-12-01"
    token = os.environ["GITHUB_TOKEN"]
    repos = [r.strip() for r in open(repos_txt, encoding="utf-8") if r.strip()]
    done = set()
    if os.path.exists(out_path):
        with open(out_path, encoding="utf-8") as f:
            for line in f:
                try:
                    done.add(json.loads(line)["repo"])
                except (json.JSONDecodeError, KeyError):
                    pass
    with open(out_path, "a", encoding="utf-8") as out:
        for i, full in enumerate(repos, 1):
            if full.lower() in done:
                continue
            owner, name = full.split("/", 1)
            variables, n, rows = {"owner": owner, "name": name, "after": None}, 0, []
            while True:
                data = post(token, variables)
                repo = (data.get("data") or {}).get("repository")
                if not repo:
                    print(f"[{i}/{len(repos)}] {full}: error {data.get('errors')}", flush=True)
                    break
                conn = repo["pullRequests"]
                stop = False
                for pr in conn["nodes"]:
                    if pr["createdAt"] < since:
                        stop = True
                        break
                    a = pr.get("author") or {}
                    rows.append({"repo": full.lower(), "pr_id": pr["databaseId"], "created_at": pr["createdAt"],
                                 "merged_at": pr["mergedAt"], "author": a.get("login"), "author_type": a.get("__typename")})
                    n += 1
                if stop or not conn["pageInfo"]["hasNextPage"]:
                    break
                variables["after"] = conn["pageInfo"]["endCursor"]
            # write a repo only once it is complete, so a resumed run never sees half a repo
            for row in rows:
                out.write(json.dumps(row) + "\n")
            out.flush()
            print(f"[{i}/{len(repos)}] {full}: {n} PRs since {since}", flush=True)


if __name__ == "__main__":
    main()
