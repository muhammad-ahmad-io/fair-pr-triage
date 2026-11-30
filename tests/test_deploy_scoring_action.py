import numpy as np

from fair_pr_triage.action.main import MARKER, render_comment
from fair_pr_triage.app.deploy import band, fair_thresholds
from fair_pr_triage.app.live_features import build_row
from fair_pr_triage.app.scoring import load, score_row


def test_fair_thresholds_equalise_false_positive_rates():
    rng = np.random.default_rng(0)
    n = 4000
    newcomer = rng.random(n) < 0.25
    y = (rng.random(n) < np.where(newcomer, 0.65, 0.3)).astype(int)
    # newcomers get systematically higher scores, like the real model
    scores = np.clip(0.35 * y + np.where(newcomer, 0.35, 0.1) + rng.normal(0, 0.12, n), 0, 1)
    cfg = fair_thresholds(scores, y, newcomer, budget=0.2)
    assert cfg["threshold_high_newcomer"] > cfg["threshold_high_rest"]
    single = scores >= np.quantile(scores, 0.8)
    fair = np.where(newcomer, scores >= cfg["threshold_high_newcomer"], scores >= cfg["threshold_high_rest"])
    fpr = lambda f, m: f[(y == 0) & m].mean()
    assert fpr(single, newcomer) > 3 * fpr(single, ~newcomer)        # the problem
    assert fpr(fair, newcomer) <= fpr(fair, ~newcomer) + 0.05         # fixed
    assert abs(fair.mean() - 0.2) < 0.02                               # same review budget


def test_band_uses_stricter_threshold_for_newcomers():
    cfg = {"threshold_high_rest": 0.6, "threshold_high_newcomer": 0.9, "threshold_low": 0.4}
    assert band(0.75, newcomer=False, cfg=cfg) == ("review later", 0.6)
    assert band(0.75, newcomer=True, cfg=cfg) == ("normal", 0.9)
    assert band(0.2, newcomer=True, cfg=cfg)[0] == "likely to land"


def test_packaged_model_scores_and_explains(repo_obj, context):
    cfg, _ = load()
    res = score_row(build_row(repo_obj, prior_repo=0, prs_prev_7d=7, context=context))
    assert 0.0 <= res["risk"] <= 1.0
    assert res["band"] in {"review later", "normal", "likely to land"}
    assert res["newcomer_threshold_applied"] is False          # an AI-agent PR is not a "first-time human"
    assert len(res["reasons"]) == 6 and all("feature" in r for r in res["reasons"])
    assert res["threshold_used"] == cfg["threshold_high_rest"]


def test_comment_is_explanatory_and_never_closes(repo_obj, context):
    res = score_row(build_row(repo_obj, prior_repo=0, prs_prev_7d=7, context=context))
    text = render_comment(res)
    assert text.startswith(MARKER) and "Why this score" in text
    assert "not a judgement of the contributor" in text
    assert "close" not in text.lower().replace("closes", "")
