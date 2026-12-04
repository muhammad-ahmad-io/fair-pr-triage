import json

import pytest

import fair_pr_triage as fpt
from fair_pr_triage import cli
from fair_pr_triage.app import scoring
from fair_pr_triage.app.live_features import build_row


def test_missing_token_is_a_clear_error(monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    with pytest.raises(ValueError, match="GitHub token"):
        fpt.score_pr("https://github.com/a/b/pull/1")
    assert cli.main(["score", "https://github.com/a/b/pull/1"]) == 2


def test_score_pr_and_cli(monkeypatch, capsys, repo_obj, context):
    monkeypatch.setattr(scoring, "fetch_features", lambda url, token=None: build_row(repo_obj, 0, 7, context))
    res = fpt.score_pr("https://github.com/Example/Widget/pull/42", token="x")
    assert 0 <= res["risk"] <= 1 and res["band"] in {"likely to land", "normal", "review later"} and res["reasons"]

    monkeypatch.setenv("GITHUB_TOKEN", "x")
    assert cli.main(["score", "https://github.com/Example/Widget/pull/42"]) == 0
    out = capsys.readouterr().out
    assert "Risk of not merging in 30 days" in out and "Why:" in out
    assert cli.main(["score", "https://github.com/Example/Widget/pull/42", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["band"] == res["band"]


def test_info_and_version(capsys):
    info = fpt.model_info()
    assert info["model"] and set(info["thresholds"]) == {"threshold_low", "threshold_high_rest", "threshold_high_newcomer"}
    assert cli.main(["info"]) == 0
    assert json.loads(capsys.readouterr().out)["model"] == info["model"]
    assert fpt.__version__ == "0.3.1"
