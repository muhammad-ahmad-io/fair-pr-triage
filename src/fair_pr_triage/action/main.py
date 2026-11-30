"""GitHub Action entry point: score the pull request that triggered the workflow and post one explanatory comment.

The action only reads PR metadata through the GitHub API. It never checks out, builds or runs the PR's code and never
closes a PR. By default the result goes to the workflow's job summary (seen by maintainers in the Actions tab), not to
the PR itself: a public "likely not merged" comment on a newcomer's first PR would discourage exactly the people this
tool protects. A PR comment (`comment` input) and a label (`label` input) are opt-in.

Environment (set by GitHub Actions / action.yml):
  GITHUB_TOKEN        token with pull-requests: write
  GITHUB_EVENT_PATH   path to the event payload (pull_request / pull_request_target)
  INPUT_COMMENT       "true" to also post/update a comment on the PR (default: job summary only)
  INPUT_LABEL         optional label to add when the PR lands in "review later" (empty = never label)
  INPUT_DRY_RUN       "true" to print the comment instead of posting it
Local dry run:
  python -m fair_pr_triage.action.main --url https://github.com/owner/repo/pull/123
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request

MARKER = "<!-- fair-pr-triage -->"
API = "https://api.github.com"


def render_comment(res: dict) -> str:
    """Markdown comment for one scored PR."""
    pct = round(res["risk"] * 100)
    icon = {"review later": "🟠", "normal": "⚪", "likely to land": "🟢"}[res["band"]]
    who = "first PR to this repository" if res["first_time_in_repo"] else "returning contributor"
    lines = [
        MARKER,
        f"### {icon} Fair PR Triage: **{res['band']}** ({pct}% estimated chance of not being merged within 30 days)",
        "",
        f"Author: **{res['author']}**, {who}. Source: {res['agent'].replace('_', ' ')}.",
    ]
    if res.get("newcomer_threshold_applied"):
        lines.append(f"A stricter, newcomer-fair threshold ({res['threshold_used']:.0%}) applies, so first contributions "
                     "are not pushed back just for being first.")
    lines += ["", "<details><summary>Why this score</summary>", "", "| Signal | Effect |", "|---|---|"]
    lines += [f"| {r['feature']} | {'⬆️ raises' if r['effect'] > 0 else '⬇️ lowers'} risk |" for r in res["reasons"]]
    lines += ["", "</details>", "",
              "<sub>This score is a hint for ordering the review queue, not a judgement of the contributor or the code. "
              "It uses only information visible when the PR was opened. "
              "[How it works](https://github.com/muhammad-ahmad-io/fair-pr-triage#how-it-works)</sub>"]
    return "\n".join(lines)


def _api(method: str, path: str, token: str, body: dict | None = None):
    req = urllib.request.Request(f"{API}{path}", method=method, data=json.dumps(body).encode() if body else None,
                                 headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                                          "User-Agent": "fair-pr-triage-action"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read() or b"null")


def upsert_comment(repo: str, number: int, text: str, token: str) -> str:
    """Update our previous comment if there is one (no spam on every push), otherwise create it."""
    comments = _api("GET", f"/repos/{repo}/issues/{number}/comments?per_page=100", token) or []
    mine = next((c for c in comments if MARKER in (c.get("body") or "")), None)
    if mine:
        _api("PATCH", f"/repos/{repo}/issues/comments/{mine['id']}", token, {"body": text})
        return "updated"
    _api("POST", f"/repos/{repo}/issues/{number}/comments", token, {"body": text})
    return "created"


def main(argv: list[str]) -> int:
    from fair_pr_triage.app.scoring import score_url  # heavy imports only when actually scoring

    token = os.environ.get("INPUT_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not token:
        print("No GitHub token: set GITHUB_TOKEN.", file=sys.stderr)
        return 1
    if "--url" in argv:
        url, dry = argv[argv.index("--url") + 1], True
    else:
        event = json.load(open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8"))
        pr = event.get("pull_request")
        if not pr:
            print("Not a pull_request event; nothing to do.")
            return 0
        url = pr["html_url"]
        dry = os.environ.get("INPUT_DRY_RUN", "false").lower() == "true"

    res = score_url(url, token)
    text = render_comment(res)
    print(f"{url}: risk={res['risk']:.3f} band={res['band']} newcomer_threshold={res['newcomer_threshold_applied']}")
    if dry:
        print(text)
        return 0

    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:  # maintainers see this in the Actions tab
        with open(summary, "a", encoding="utf-8") as f:
            f.write(text.replace(MARKER, "").lstrip() + "\n")
        print("job summary written")
    repo = "/".join(url.split("github.com/")[1].split("/")[:2])
    number = int(url.rstrip("/").split("/")[-1])
    if os.environ.get("INPUT_COMMENT", "false").lower() == "true":
        print("comment", upsert_comment(repo, number, text, token))
    label = os.environ.get("INPUT_LABEL", "").strip()
    if label and res["band"] == "review later":
        _api("POST", f"/repos/{repo}/issues/{number}/labels", token, {"labels": [label]})
        print("label added:", label)
    # The action never closes a pull request, by design.
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
