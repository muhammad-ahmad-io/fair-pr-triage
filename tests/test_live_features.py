import pytest

from fair_pr_triage.app.live_features import build_row, parse_pr_url
from fair_pr_triage.features.pipeline import FEATURES


def test_parse_pr_url():
    assert parse_pr_url("https://github.com/owner/repo/pull/123") == ("owner", "repo", 123)
    with pytest.raises(ValueError):
        parse_pr_url("https://github.com/owner/repo/issues/123")


def test_build_row_has_every_model_feature(repo_obj, context):
    row = build_row(repo_obj, prior_repo=0, prs_prev_7d=7, context=context)
    missing = [f for f in FEATURES if f not in row.columns]
    assert not missing


def test_build_row_values(repo_obj, context):
    r = build_row(repo_obj, prior_repo=0, prs_prev_7d=7, context=context).iloc[0]
    assert r["first_time_in_repo"] and r["author_prior_prs_repo"] == 0
    assert r["agent"] == "OpenAI_Codex" and r["is_agent"]          # detected from the codex/ branch prefix
    assert r["body_links_issue"] and r["body_has_checklist"] and r["body_has_code"] and r["body_has_url"]
    assert r["title_conventional"] and not r["title_wip"]
    assert r["test_files"] == 1 and r["doc_files"] == 1 and r["touches_blocked_path"]
    assert r["ci_state"] == "SUCCESS" and r["created_hour_utc"] == 12
    assert r["repo_stars"] == 1200 and r["repo_language"] == "Python"


def test_returning_author_is_not_first_time(repo_obj):
    assert not build_row(repo_obj, prior_repo=5, prs_prev_7d=0).iloc[0]["first_time_in_repo"]


def test_human_pr_without_agent_signature(repo_obj):
    repo_obj["pullRequest"]["headRefName"] = "fix-empty-input"
    r = build_row(repo_obj, prior_repo=1, prs_prev_7d=0).iloc[0]
    assert r["agent"] == "human" and not r["is_agent"]


def test_missing_ci_and_ghost_author(repo_obj):
    pr = repo_obj["pullRequest"]
    pr["author"], pr["commits"]["nodes"] = None, []
    r = build_row(repo_obj, prior_repo=0, prs_prev_7d=0).iloc[0]
    assert r["author"] == "ghost" and r["ci_state"] == "NONE"
