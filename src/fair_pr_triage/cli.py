"""Command line: `fair-pr-triage score <PR link>`, `fair-pr-triage queue <owner/repo>`, `fair-pr-triage serve`."""
from __future__ import annotations

import argparse
import json
import sys

import fair_pr_triage as fpt


def _pct(x: float) -> str:
    return f"{x * 100:.0f}%"


def print_score(res: dict, out=None) -> None:
    w = (out or sys.stdout).write
    w(f"{res['title']}\n{res['url']}\n")
    w(f"Risk of not merging in 30 days: {_pct(res['risk'])}  ->  {res['band']}\n")
    who = "first-time contributor (newcomer threshold applied)" if res["newcomer_threshold_applied"] else "returning contributor or agent"
    w(f"Author: {res['author']} ({who})\n\nWhy:\n")
    for r in res["reasons"]:
        w(f"  {'+' if r['effect'] > 0 else '-'} {r['feature']} ({r['direction']})\n")
    a, p = res["anti_slop"], res["pr_slop_gate"]
    w(f"\nRule filters: anti-slop would {'close' if a['would_close'] else 'not close'} it; "
      f"PR Slop Gate would {'label' if p['would_label'] else 'not label'} it.\n")


def print_queue(q: dict, out=None) -> None:
    w = (out or sys.stdout).write
    items = sorted(q["items"], key=lambda i: i["risk"])
    w(f"{q['repo']}: {len(items)} open pull requests from outside contributors "
      f"({len(q.get('skipped', []))} from maintainers or bots skipped)\n\n")
    for i in items:
        tag = "  [newcomer]" if i["newcomer"] else ""
        w(f"{_pct(i['risk']):>4}  {i['band']:<15} #{i['number']:<6} {i['title'][:60]}{tag}\n")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="fair-pr-triage", description="Rank GitHub pull requests by risk, fairly to newcomers.")
    ap.add_argument("--version", action="version", version=f"fair-pr-triage {fpt.__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("score", help="score one pull request from its link")
    s.add_argument("url")
    s.add_argument("--json", action="store_true", help="print the full result as JSON")
    q = sub.add_parser("queue", help="rank a repository's open pull requests")
    q.add_argument("repo", help='"owner/repo" or the repository link')
    q.add_argument("--limit", type=int, default=15)
    q.add_argument("--json", action="store_true")
    sub.add_parser("info", help="show the packaged model and its thresholds")
    v = sub.add_parser("serve", help="run the web app (needs: pip install fair-pr-triage[demo])")
    v.add_argument("--port", type=int, default=8000)
    v.add_argument("--host", default="127.0.0.1")
    args = ap.parse_args(argv)

    try:
        if args.cmd == "score":
            res = fpt.score_pr(args.url)
            print(json.dumps(res, indent=2, default=str)) if args.json else print_score(res)
        elif args.cmd == "queue":
            res = fpt.rank_queue(args.repo, limit=args.limit)
            print(json.dumps(res, indent=2, default=str)) if args.json else print_queue(res)
        elif args.cmd == "info":
            print(json.dumps(fpt.model_info(), indent=2))
        elif args.cmd == "serve":
            try:
                import uvicorn
            except ImportError:
                print('The web app needs extra packages: pip install "fair-pr-triage[demo]"', file=sys.stderr)
                return 2
            uvicorn.run("fair_pr_triage.app.server:app", host=args.host, port=args.port)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
