"""Save the demo examples from a running Fair PR Triage server as static JSON, for the Firebase (static) demo site.

Usage: python snapshot.py [server_url]   (default http://127.0.0.1:8000)
Writes deploy/firebase/data/*.json. Run it, then `npm run build:static` in web/ and `firebase deploy`.
"""
import json
import pathlib
import re
import sys
import urllib.parse
import urllib.request

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
OUT = pathlib.Path(__file__).parent / "data"
PRS = [
    "https://github.com/juliasymbolics/symbolicutils.jl/pull/1122",
    "https://github.com/openai/openai-agents-js/pull/1785",
    "https://github.com/openai/openai-agents-js/pull/1985",
]
REPOS = ["78/xiaozhi-esp32", "juliasymbolics/symbolicutils.jl", "openai/openai-agents-js"]
QUESTIONS = [
    "Why not 85% accuracy?",
    "How did you make the model fair to first-time contributors?",
    "Which dataset did you use and how big is it?",
    "How did you avoid data leakage?",
    "Why did you deploy logistic regression instead of the SVM?",
]


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def get(path: str, data: dict | None = None):
    req = urllib.request.Request(BASE + path, method="POST" if data else "GET",
                                 data=json.dumps(data).encode() if data else None,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=900) as r:
        return json.loads(r.read())


def save(name: str, obj) -> None:
    (OUT / name).write_text(json.dumps(obj), encoding="utf-8")
    print("saved", name, flush=True)


OUT.mkdir(parents=True, exist_ok=True)
save("health.json", get("/api/health"))
save("insights.json", get("/api/insights"))
for u in PRS:
    m = re.search(r"github\.com/([^/]+/[^/]+)/pull/(\d+)", u)
    key = slug(f"{m.group(1)}-{m.group(2)}")
    q = urllib.parse.quote(u, safe="")
    save(f"analyze-{key}.json", get(f"/api/analyze?url={q}"))
    save(f"explain-{key}.json", get(f"/api/explain?url={q}"))
asks = {}
for question in QUESTIONS:
    asks[question.strip().lower()] = get("/api/ask", {"question": question})
save("ask.json", asks)
for r in REPOS:
    try:
        save(f"queue-{slug(r)}.json", get(f"/api/queue?repo={urllib.parse.quote(r, safe='')}"))
    except Exception as e:  # a queue that fails is left out; the site then shows the "needs the live server" message
        print("queue failed", r, type(e).__name__, e, flush=True)
