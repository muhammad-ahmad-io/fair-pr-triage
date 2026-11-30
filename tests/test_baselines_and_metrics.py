import numpy as np
import pandas as pd

from fair_pr_triage.evaluation.metrics import budget_metrics, fairness_audit
from fair_pr_triage.features.pipeline import FEATURES, LEAKY_OR_META, TARGET
from fair_pr_triage.models.baselines import anti_slop_failures, anti_slop_lite, pr_slop_gate_lite


def _rule_row(**kw):
    base = dict(head_ref="feature", changed_files=2, additions=10, deletions=1, body="Fixes #1, small change.",
                title="fix: typo", n_emoji=0, n_code_refs=0, touches_blocked_path=False, username_spammy=False,
                author_account_age_days=900, lockfiles=0)
    base.update(kw)
    return pd.DataFrame([base])


def test_anti_slop_counts_failures_and_closes_at_four():
    clean = _rule_row()
    assert anti_slop_failures(clean).sum(axis=1).iloc[0] == 0
    bad = _rule_row(head_ref="main", body="", username_spammy=True, author_account_age_days=3)
    fails, close = anti_slop_lite(bad)
    assert fails[0] == 4 and close[0]


def test_pr_slop_gate_flags_ai_boilerplate():
    score, label = pr_slop_gate_lite(_rule_row(title="Update", body="As an AI language model, here's the updated code."))
    assert score[0] >= 0.5 and label[0]
    score, label = pr_slop_gate_lite(_rule_row())
    assert score[0] < 0.5 and not label[0]


def test_no_leaky_columns_are_model_features():
    assert TARGET not in FEATURES
    assert not set(FEATURES) & set(LEAKY_OR_META)
    assert "assoc" not in FEATURES  # GitHub's authorAssociation reflects today's status and leaks the outcome


def test_budget_metrics_perfect_ranking():
    y = np.array([1, 1, 0, 0, 0, 0, 0, 0, 0, 0])
    m = budget_metrics(y, np.linspace(1, 0, 10), budgets=(0.2,))
    assert m["recall_at_20pct"] == 1.0 and m["precision_at_20pct"] == 1.0


def test_fairness_audit_detects_newcomer_disparity():
    df = pd.DataFrame({"first_time_in_repo": [True] * 4 + [False] * 4, "is_agent": [False] * 8, "repo_history_days": [200] * 8})
    y = np.zeros(8, dtype=int)                      # all PRs were good (merged)
    flagged = np.array([1, 1, 0, 0, 0, 0, 0, 1], dtype=bool)
    out = fairness_audit(df, y, flagged)
    assert out["fpr_first_time_humans"] == 0.5 and out["fpr_everyone_else"] == 0.25
    assert out["fpr_ratio_ft_vs_rest"] == 2.0
