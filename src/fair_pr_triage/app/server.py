"""Fair PR Triage web app: a JSON API plus the React front end (web/, built into fair_pr_triage/web).

Run (GITHUB_TOKEN set; GEMINI_API_KEY optional):  uvicorn fair_pr_triage.app.server:app --port 8000

The ML model produces every score. The optional AI layer (fair_pr_triage.app.llm) only rewords the model's output
and answers questions from the project notes; it never changes a score.
"""
from __future__ import annotations

import json
import os
import pathlib
import time
import urllib.error
from collections import defaultdict, deque

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from fair_pr_triage.app import llm
from fair_pr_triage.app.live_features import fetch_features
from fair_pr_triage.app.queue import fetch_queue
from fair_pr_triage.app.scoring import PACKAGED, load, prepare, score_row
from fair_pr_triage.app.whatif import what_if

app = FastAPI(title="Fair PR Triage", version="0.2.0")
# A front end hosted elsewhere (e.g. Firebase Hosting) may call this API: list its origins, comma-separated.
if os.environ.get("FPT_CORS_ORIGINS"):
    app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in os.environ["FPT_CORS_ORIGINS"].split(",") if o.strip()],
                       allow_methods=["GET", "POST"], allow_headers=["Content-Type"])
WEB = pathlib.Path(__file__).resolve().parents[1] / "web"
TTL = 600  # seconds a fetched PR / queue stays cached, so the AI and what-if calls don't refetch from GitHub
LIMITS = {"analyze": 20, "queue": 4, "ai": 20}  # requests per minute per visitor (protects the free API quotas)

_cache: dict[str, tuple[float, object]] = {}
_hits: dict[tuple[str, str], deque] = defaultdict(deque)


def _cached(key: str, make):
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < TTL:
        return hit[1]
    value = make()
    _cache[key] = (time.time(), value)
    return value


def _limit(request: Request, kind: str):
    who = (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "?")).split(",")[0]
    q, now = _hits[(who, kind)], time.time()
    while q and now - q[0] > 60:
        q.popleft()
    if len(q) >= LIMITS[kind]:
        raise HTTPException(429, "Too many requests - please wait a minute.")
    q.append(now)


def _github(fn):
    """Run a GitHub-backed call and turn its failures into clear HTTP errors."""
    try:
        return fn()
    except ValueError as e:
        raise HTTPException(400, str(e))
    except KeyError as e:
        if e.args and e.args[0] == "GITHUB_TOKEN":
            raise HTTPException(503, "The server has no GITHUB_TOKEN configured.")
        raise HTTPException(502, f"Unexpected GitHub response ({e}).")
    except (TypeError, urllib.error.URLError, RuntimeError) as e:
        raise HTTPException(502, f"Could not read this from GitHub ({type(e).__name__}). Check the link and try again.")


def _analysis(url: str) -> dict:
    def make():
        row = fetch_features(url)
        result = score_row(row)
        return {"result": result, "whatif": what_if(prepare(row), result["risk"])}
    return _cached("pr:" + url.strip().rstrip("/"), make)


@app.get("/api/health")
def health():
    cfg, _ = load()
    ai = bool(os.environ.get("GEMINI_API_KEY"))
    return {"model": cfg["model_name"], "n_train": cfg["n_train"], "n_repos": cfg["n_repos"],
            "train_period": cfg["train_period"], "test_pr_auc": cfg.get("test_pr_auc"),
            "thresholds": {k: cfg[k] for k in ("threshold_high_rest", "threshold_high_newcomer", "threshold_low")},
            "ai": ai, "ai_model": os.environ.get("FPT_LLM_MODEL", llm.DEFAULT_MODEL) if ai else None,
            # optional brand media (e.g. made with Higgsfield) dropped into web/public/media before building
            "media": {"logo": (WEB / "media" / "logo.png").exists(), "hero_image": (WEB / "media" / "hero.webp").exists(),
                      "hero_video": (WEB / "media" / "hero.mp4").exists()}}


@app.get("/api/analyze")
def analyze(url: str, request: Request):
    _limit(request, "analyze")
    return _github(lambda: _analysis(url))


@app.get("/api/explain")
def explain(url: str, request: Request):
    _limit(request, "ai")
    a = _github(lambda: _analysis(url))
    return llm.explain(a["result"], a["whatif"])


@app.get("/api/queue")
def queue(repo: str, request: Request, limit: int = 15):
    _limit(request, "queue")
    return _github(lambda: _cached(f"queue:{repo.lower()}:{limit}", lambda: fetch_queue(repo, limit)))


@app.get("/api/insights")
def insights():
    return JSONResponse(json.loads((PACKAGED / "insights.json").read_text(encoding="utf-8")))


class Question(BaseModel):
    question: str


@app.post("/api/ask")
def ask(q: Question, request: Request):
    _limit(request, "ai")
    if not q.question.strip():
        raise HTTPException(400, "Please type a question.")
    return llm.ask(q.question)


@app.get("/api/score")  # kept for backwards compatibility (v0.1.0)
def api_score(url: str, request: Request):
    return analyze(url, request)["result"]


if (WEB / "assets").exists():
    app.mount("/assets", StaticFiles(directory=WEB / "assets"), name="assets")


@app.get("/{path:path}", include_in_schema=False)
def spa(path: str):
    """The React app for every non-API path (client-side routing)."""
    if path.startswith("api/"):
        raise HTTPException(404)
    f = WEB / path
    if path and f.is_file() and WEB in f.resolve().parents:
        return FileResponse(f)
    if (WEB / "index.html").exists():
        return FileResponse(WEB / "index.html")
    return HTMLResponse("<p>The web front end is not built. Run <code>npm run build</code> in <code>web/</code>.</p>")
