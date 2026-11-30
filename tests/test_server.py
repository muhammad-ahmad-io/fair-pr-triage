"""Web API, without network: GitHub fetching is replaced by a feature row built from the test fixture."""
import pytest
from fastapi.testclient import TestClient

from fair_pr_triage.app import server
from fair_pr_triage.app.live_features import build_row


@pytest.fixture
def client(monkeypatch, repo_obj, context):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(server, "fetch_features", lambda url: build_row(repo_obj, prior_repo=0, prs_prev_7d=7, context=context))
    server._cache.clear()
    server._hits.clear()
    return TestClient(server.app)


def test_health(client):
    h = client.get("/api/health").json()
    assert h["model"] and h["ai"] is False and h["thresholds"]["threshold_high_newcomer"] >= h["thresholds"]["threshold_high_rest"]


def test_analyze_and_explain(client):
    url = "https://github.com/Example/Widget/pull/42"
    a = client.get("/api/analyze", params={"url": url}).json()
    assert 0 <= a["result"]["risk"] <= 1 and a["result"]["outside_contributor"]
    assert not a["result"]["newcomer_threshold_applied"]  # the fixture PR comes from a codex/ branch: an agent, not a newcomer
    assert isinstance(a["whatif"], list)
    e = client.get("/api/explain", params={"url": url}).json()
    assert e["source"] == "template" and f"{round(a['result']['risk'] * 100)}%" in e["summary"]


def test_insights_and_ask(client):
    ins = client.get("/api/insights").json()
    assert len(ins["test"]["score"]) == len(ins["test"]["y"]) == len(ins["test"]["newcomer"]) > 1000
    ans = client.post("/api/ask", json={"question": "Which dataset did you use?"}).json()
    assert ans["source"] == "search" and ans["sections"]
    assert client.post("/api/ask", json={"question": "  "}).status_code == 400


def test_bad_url_is_a_clear_400(client, monkeypatch):
    def bad(url):
        raise ValueError("Expected a URL like https://github.com/owner/repo/pull/123")
    monkeypatch.setattr(server, "fetch_features", bad)
    r = client.get("/api/analyze", params={"url": "not a url"})
    assert r.status_code == 400 and "Expected a URL" in r.json()["detail"]


def test_rate_limit(client):
    for _ in range(server.LIMITS["ai"]):
        assert client.post("/api/ask", json={"question": "fairness"}).status_code == 200
    assert client.post("/api/ask", json={"question": "fairness"}).status_code == 429
