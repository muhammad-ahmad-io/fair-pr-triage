import pytest

from fair_pr_triage.app.context_live import GLOBAL_MERGE_RATE, NEWCOMER_MERGE_RATE, context_from_history
from fair_pr_triage.features.pipeline import CONTEXT

# Expected values are worked out by hand from the `history` fixture in conftest.py:
# repo, outside PRs resolved in the last 90 days: a(merged), b(rejected), c(merged), a(merged); d is still open;
# "maint" is a MEMBER, so it counts for merge activity but not as an outside PR.
# author "newdev": rejected 98 days ago, merged 29 days ago, one PR still open (opened 3 days ago).


def test_context_has_every_feature(context):
    assert set(CONTEXT) == set(context)


def test_repository_track_record(context):
    assert context["repo_prior_resolved_90d"] == 4
    assert context["repo_prior_merge_rate_90d"] == pytest.approx((3 + 10 * GLOBAL_MERGE_RATE) / 14)
    # first PRs of their authors: a(60d, merged), b(50d, rejected), c(40d, merged)
    assert context["repo_newcomer_merge_rate_90d"] == pytest.approx((2 + 10 * NEWCOMER_MERGE_RATE) / 13)
    assert context["repo_median_merge_hours_30d"] == pytest.approx(24.0)
    assert context["repo_merges_prev_7d"] == 1
    assert context["repo_hours_since_last_merge"] == pytest.approx(96.0)
    assert context["repo_open_outside_backlog"] == 1
    assert context["size_vs_repo_merged_median"] == pytest.approx(45 / 50)


def test_author_track_record(context):
    assert context["author_prior_merged_repo"] == 1
    assert context["author_prior_resolved_repo"] == 2
    assert context["author_prior_rejected_repo"] == 1
    assert context["author_last_outcome_repo"] == 1
    assert context["author_open_prs_repo"] == 1
    assert context["days_since_author_last_pr_repo"] == pytest.approx(3.0)
    assert context["author_prior_merge_rate_repo"] == pytest.approx((1 + 2 * GLOBAL_MERGE_RATE) / 4)


def test_nothing_from_the_future_is_used(history):
    from datetime import timedelta
    from conftest import T0, _pr
    repo, author = history
    base = context_from_history(T0, "newdev", 45, repo, author)
    # events after t0 (a later merge, a later PR) must not change anything
    future = context_from_history(T0, "newdev", 45, repo + [_pr(-2, -3, True, "x")], author + [_pr(-1, -2, True, "newdev")])
    assert base == future


def test_brand_new_author_and_empty_repo():
    from conftest import T0
    c = context_from_history(T0, "first", 10, [], [])
    assert c["author_prior_merged_repo"] == 0 and c["author_last_outcome_repo"] == -1
    assert c["days_since_author_last_pr_repo"] == -1 and c["repo_median_merge_hours_30d"] is None
    assert c["repo_prior_merge_rate_90d"] == pytest.approx(GLOBAL_MERGE_RATE)
