import json

import fair_pr_triage.action.main as action
import fair_pr_triage.app.scoring as scoring
from fair_pr_triage.app.live_features import build_row


def _setup(tmp_path, monkeypatch, repo_obj, context=None, **env):
    event = tmp_path / "event.json"
    event.write_text(json.dumps({"pull_request": {"html_url": "https://github.com/Example/Widget/pull/42"}}))
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_TOKEN", "test-token")
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(event))
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(scoring, "fetch_features", lambda url, token=None: build_row(repo_obj, 0, 7, context))
    calls = []
    monkeypatch.setattr(action, "upsert_comment", lambda *a: calls.append(("comment", a)) or "created")
    monkeypatch.setattr(action, "_api", lambda *a, **k: calls.append(("api", a)))
    return summary, calls


def test_default_writes_job_summary_and_never_touches_the_pr(tmp_path, monkeypatch, repo_obj, context):
    summary, calls = _setup(tmp_path, monkeypatch, repo_obj, context)
    assert action.main([]) == 0
    assert "Fair PR Triage" in summary.read_text(encoding="utf-8")
    assert calls == []  # no comment, no label, no close


def test_comment_only_when_opted_in(tmp_path, monkeypatch, repo_obj, context):
    _, calls = _setup(tmp_path, monkeypatch, repo_obj, context, INPUT_COMMENT="true")
    assert action.main([]) == 0
    assert [c[0] for c in calls] == ["comment"]
