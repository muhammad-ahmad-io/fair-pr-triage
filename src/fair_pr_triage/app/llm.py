"""Plain-language explanations of a Fair PR Triage score: written by an LLM, grounded in the ML model's own output.

The ML model decides the score. The LLM only rewords it, and these guards keep it honest:

- **Facts only.** The prompt contains the scoring result (risk, thresholds, the model's reasons and the rule verdicts)
  and the what-if results. The PR's title, description and author name are never sent, so a PR author cannot inject
  instructions.
- **Number guard.** Every number in the generated text must appear in those facts. If one doesn't, the text is
  discarded and the template explanation is used instead.
- **Cache.** Answers are cached on disk per PR and score, so a demo is instant and still works if the API is down.
- **Fallback.** With no API key, on any API error, or when the guard trips, a deterministic template is returned.

Provider: Google Gemini (free tier), key in GEMINI_API_KEY; model in FPT_LLM_MODEL (default gemini-3.8-flash).
"""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import re
import urllib.request

DEFAULT_MODEL = "gemini-3.8-flash"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
API_REVISION = "2026-05-20"
CACHE_DIR = pathlib.Path(os.environ.get("FPT_CACHE_DIR", pathlib.Path.home() / ".cache" / "fair-pr-triage"))
NUMBER = re.compile(r"\d+(?:\.\d+)?")
ALWAYS_OK = {"0", "1", "2", "3", "30"}  # small counts, and the 30-day horizon the target is defined on

SYSTEM = """You explain the output of Fair PR Triage, a machine-learning model that estimates the chance that an open-source
pull request will NOT be merged within 30 days. You write for two readers: the maintainer, and the contributor.

Rules:
- Use only the facts in the JSON you are given. Do not add causes, numbers or details that are not there.
- Write percentages exactly as given in the facts (e.g. "79%"). Do not compute new numbers.
- The score is a prioritisation hint, not a judgement of the person or the code. Never say the PR is bad or spam.
- If the author is a first-time contributor, mention that a stricter newcomer-fair threshold applies.
- Contributor tips may only come from `helpful_changes`. If that list is empty, say that the main reasons are
  the project's state and the author's history, which the contributor cannot change quickly, and suggest
  being patient and responsive to review.
- Plain, friendly English. No markdown headings. Keep each field short."""

SCHEMA = {
    "type": "object",
    "properties": {
        "summary": {"type": "string", "description": "One or two sentences: the risk, the band and the main reasons."},
        "for_maintainer": {"type": "string", "description": "Two or three sentences on how to treat this PR in the queue."},
        "for_contributor": {"type": "array", "items": {"type": "string"}, "maxItems": 3,
                            "description": "Up to three short, kind, specific tips for the contributor."},
    },
    "required": ["summary", "for_maintainer", "for_contributor"],
}


def pct(x: float) -> str:
    return f"{round(x * 100)}%"


def facts(result: dict, whatif: list[dict] | None = None) -> dict:
    """The only information the LLM sees: the model's output, no free text from the PR."""
    return {
        "risk_not_merged_30d": pct(result["risk"]),
        "band": result["band"],
        "threshold_used": pct(result["threshold_used"]),
        "first_time_contributor": bool(result["first_time_in_repo"]),
        "newcomer_fair_threshold_applied": bool(result["newcomer_threshold_applied"]),
        "made_by_ai_agent": result["agent"] != "human",
        "model_reasons": [{"signal": r["feature"], "effect": r["direction"]} for r in result["reasons"]],
        "rule_filters": {
            "anti_slop_would_close": result["anti_slop"]["would_close"],
            "anti_slop_failed_checks": len(result["anti_slop"]["failed_checks"]),
            "pr_slop_gate_would_label": result["pr_slop_gate"]["would_label"],
        },
        "helpful_changes": [{"change": w["change"], "risk_after": pct(w["risk_after"])}
                            for w in (whatif or []) if w.get("helps")],
    }


def template(f: dict) -> dict:
    """Deterministic explanation used without a key, on errors, or when the number guard trips."""
    raises = [r["signal"] for r in f["model_reasons"] if r["effect"] == "raises risk"][:2]
    lowers = [r["signal"] for r in f["model_reasons"] if r["effect"] == "lowers risk"][:2]
    summary = (f"The model estimates a {f['risk_not_merged_30d']} chance that this PR will not be merged within 30 days "
               f"(band: {f['band']}).")
    if raises:
        summary += " It raises the risk because of: " + "; ".join(raises) + "."
    if lowers:
        summary += " It lowers it because of: " + "; ".join(lowers) + "."
    maint = (f"The PR is placed in the \"{f['band']}\" part of the queue; it is flagged for later review only at "
             f"{f['threshold_used']} or above.")
    if f["newcomer_fair_threshold_applied"]:
        maint += " This is a first-time contributor, so the stricter newcomer-fair threshold applies."
    if f["rule_filters"]["anti_slop_would_close"]:
        maint += " The anti-slop rules would have auto-closed it; Fair PR Triage never closes PRs."
    tips = [f"{c['change']} (the model's estimate drops to {c['risk_after']})." for c in f["helpful_changes"][:3]]
    if not tips:
        tips = ["The main reasons are the project's current state and your history here, which you can't change "
                "quickly. Stay responsive to review comments and be patient."]
    return {"summary": summary, "for_maintainer": maint, "for_contributor": tips}


def numbers_ok(text: dict, f: dict) -> bool:
    """True if every number in the generated text appears in the facts (or is a trivial count)."""
    allowed = set(NUMBER.findall(json.dumps(f))) | ALWAYS_OK
    found = NUMBER.findall(json.dumps(text))
    return all(n in allowed for n in found)


def _cache_path(f: dict, model: str) -> pathlib.Path:
    key = hashlib.sha256((model + json.dumps(f, sort_keys=True)).encode()).hexdigest()[:24]
    return CACHE_DIR / f"explain-{key}.json"


def _output_text(resp: dict) -> str:
    """The generated text of an Interaction: `output_text`, else the last text in the final model-output step."""
    if isinstance(resp.get("output_text"), str):
        return resp["output_text"]
    texts = []

    def walk(o):
        if isinstance(o, dict):
            if isinstance(o.get("text"), str):
                texts.append(o["text"])
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(resp.get("steps") or resp.get("outputs") or [])
    if not texts:
        raise ValueError("no text in the Gemini response")
    return texts[-1]


def _call_gemini(f: dict, model: str, key: str) -> dict:
    """One structured-output call to the Gemini Interactions REST API (standard library only)."""
    out = _gemini_json(SYSTEM, "Facts from the model, as JSON:\n" + json.dumps(f, indent=1), SCHEMA, model, key)
    tips = out.get("for_contributor") or []
    return {"summary": str(out["summary"]), "for_maintainer": str(out["for_maintainer"]),
            "for_contributor": [str(t) for t in tips][:3]}


def explain(result: dict, whatif: list[dict] | None = None) -> dict:
    """{"summary", "for_maintainer", "for_contributor", "source", "note"} for one scoring result."""
    f = facts(result, whatif)
    key = os.environ.get("GEMINI_API_KEY")
    model = os.environ.get("FPT_LLM_MODEL", DEFAULT_MODEL)
    if not key:
        return {**template(f), "source": "template", "note": "No GEMINI_API_KEY set; showing the built-in explanation."}
    path = _cache_path(f, model)
    if path.exists():
        return {**json.loads(path.read_text(encoding="utf-8")), "source": model, "note": "cached"}
    try:
        text = _call_gemini(f, model, key)
    except Exception as e:  # any API problem: the demo must keep working
        return {**template(f), "source": "template", "note": f"AI explanation unavailable ({type(e).__name__}); showing the built-in one."}
    if not numbers_ok(text, f):
        return {**template(f), "source": "template", "note": "The AI text contained a number the model did not produce, so it was discarded."}
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(text), encoding="utf-8")
    return {**text, "source": model, "note": ""}


# ---------------------------------------------------------------- "Ask the project": grounded Q&A over our own project notes

ASK_SYSTEM = """You answer questions about the Fair PR Triage machine-learning project using ONLY the project document you
are given (its notes and results). If the document does not contain the answer, say so plainly. Quote numbers
exactly as they appear in the document; never compute or invent numbers. Answer in at most 120 words, plain English,
and list the document sections you used."""

ASK_SCHEMA = {
    "type": "object",
    "properties": {"answer": {"type": "string"}, "sections": {"type": "array", "items": {"type": "string"}, "maxItems": 4}},
    "required": ["answer", "sections"],
}


def knowledge() -> list[tuple[str, str]]:
    """(section heading, text) pairs from the packaged project document."""
    from fair_pr_triage.app.scoring import PACKAGED
    text = (PACKAGED / "knowledge.md").read_text(encoding="utf-8")
    parts, head, buf = [], "Overview", []
    for line in text.splitlines():
        if line.startswith("#"):
            if buf:
                parts.append((head, "\n".join(buf).strip()))
            head, buf = line.lstrip("# ").strip(), []
        else:
            buf.append(line)
    if buf:
        parts.append((head, "\n".join(buf).strip()))
    return [p for p in parts if p[1]]


def search(question: str, k: int = 3) -> list[tuple[str, str]]:
    """Keyword retrieval (no API needed): the k sections sharing the most words with the question."""
    words = {w for w in re.findall(r"[a-z0-9]+", question.lower()) if len(w) > 2}
    scored = [(sum(w in t.lower() for w in words) + 2 * sum(w in h.lower() for w in words), h, t) for h, t in knowledge()]
    return [(h, t) for s, h, t in sorted(scored, reverse=True)[:k] if s > 0]


def _gemini_json(system: str, prompt: str, schema: dict, model: str, key: str) -> dict:
    body = {"model": model, "system_instruction": system, "input": prompt, "store": False,  # nothing kept on Google's side
            "response_format": {"type": "text", "mime_type": "application/json", "schema": schema}}
    req = urllib.request.Request(GEMINI_URL, data=json.dumps(body).encode(), method="POST",
                                 headers={"x-goog-api-key": key, "Content-Type": "application/json", "Api-Revision": API_REVISION})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(_output_text(json.loads(r.read())))


def ask(question: str) -> dict:
    """{"answer", "sections", "source", "note"}: grounded in knowledge.md; keyword search when the AI is unavailable."""
    question = question.strip()[:300]
    doc = "\n\n".join(f"## {h}\n{t}" for h, t in knowledge())
    hits = search(question)
    fallback = {"answer": "\n\n".join(t[:700] for _, t in hits) or "Nothing in the project notes matches that question.",
                "sections": [h for h, _ in hits], "source": "search"}
    key = os.environ.get("GEMINI_API_KEY")
    model = os.environ.get("FPT_LLM_MODEL", DEFAULT_MODEL)
    if not key or not question:
        return {**fallback, "note": "Showing the matching parts of the project notes (no AI key set)."}
    path = CACHE_DIR / f"ask-{hashlib.sha256((model + question.lower()).encode()).hexdigest()[:24]}.json"
    if path.exists():
        return {**json.loads(path.read_text(encoding="utf-8")), "source": model, "note": "cached"}
    try:
        out = _gemini_json(ASK_SYSTEM, f"PROJECT DOCUMENT:\n{doc}\n\nQUESTION (answer from the document only): {question}",
                           ASK_SCHEMA, model, key)
        out = {"answer": str(out["answer"]), "sections": [str(s) for s in out.get("sections", [])][:4]}
    except Exception as e:
        return {**fallback, "note": f"AI unavailable ({type(e).__name__}); showing the matching parts of the project notes."}
    if not set(NUMBER.findall(out["answer"])) <= set(NUMBER.findall(doc)) | ALWAYS_OK:
        return {**fallback, "note": "The AI answer contained a number that is not in the project notes, so it was discarded."}
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out), encoding="utf-8")
    return {**out, "source": model, "note": ""}
