import copy
from datetime import datetime, timedelta, timezone

import pytest

from fair_pr_triage.app.context_live import context_from_history

# A GraphQL `repository` object shaped like the one fetch_features() receives (no network needed).
_REPO = {
    "nameWithOwner": "Example/Widget",
    "stargazerCount": 1200,
    "forkCount": 80,
    "primaryLanguage": {"name": "Python"},
    "pullRequest": {
        "databaseId": 1, "number": 42,
        "title": "fix(parser): handle empty input",
        "body": "Fixes #12\n\n- [x] tests added\n\n```py\nparse('')\n```\nSee https://example.com",
        "createdAt": "2026-10-01T12:30:00Z", "closedAt": None, "mergedAt": None, "state": "OPEN",
        "isDraft": False, "authorAssociation": "NONE",
        "headRefName": "codex/fix-empty-input",
        "additions": 40, "deletions": 5, "changedFiles": 3,
        "author": {"__typename": "User", "login": "newdev", "createdAt": "2020-10-01T00:00:00Z",
                   "followers": {"totalCount": 3}},
        "closingIssuesReferences": {"totalCount": 1},
        "files": {"nodes": [{"path": "src/parser.py"}, {"path": "tests/test_parser.py"}, {"path": "README.md"}]},
        "commits": {"totalCount": 2, "nodes": [{"commit": {"statusCheckRollup": {"state": "SUCCESS"}}}]},
    },
}


@pytest.fixture
def repo_obj():
    return copy.deepcopy(_REPO)


T0 = datetime(2026, 10, 1, 12, 30, tzinfo=timezone.utc)


def _pr(days_ago_created, days_ago_closed=None, merged=False, author="someone", assoc="CONTRIBUTOR", size=50):
    c = T0 - timedelta(days=days_ago_created)
    cl = T0 - timedelta(days=days_ago_closed) if days_ago_closed is not None else None
    return {"created_at": c, "closed_at": cl, "merged_at": cl if merged else None, "assoc": assoc,
            "author": author, "author_type": "User", "size": size}


@pytest.fixture
def history():
    repo = [_pr(60, 58, True, "a"), _pr(50, 49, False, "b"), _pr(40, 39, True, "c"), _pr(20, 19, True, "a"),
            _pr(10, None, False, "d"), _pr(5, 4, True, "maint", assoc="MEMBER", size=200)]
    author = [_pr(100, 98, False, "newdev"), _pr(30, 29, True, "newdev"), _pr(3, None, False, "newdev")]
    return repo, author


@pytest.fixture
def context(history):
    repo, author = history
    return context_from_history(T0, "newdev", 45, repo, author)
