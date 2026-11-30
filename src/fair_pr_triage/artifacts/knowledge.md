# Fair PR Triage: project notes (source for the "Ask the project" page)

# Overview

- Fair PR Triage scores a new pull request from an outside contributor with the risk that it is still not merged 30 days after it was opened.
- Maintainers use the score to order the review queue. It is a hint, never a decision: the tool never closes or labels a PR on its own.
- First-time contributors get their own, stricter threshold so that good first PRs are not pushed back more often than anyone else's.
- Headline numbers on held-out data: best PR-AUC 0.792 (calibrated linear SVM), best accuracy 82.5% (ensemble), against 0.332 and 66.8% for a trivial baseline. Two popular rule-based filters score at chance.

# Why the project exists

- Since 2025, coding agents (Devin, Codex, Claude Code, Jules, Cursor, Copilot) can open PRs with little human effort, and maintainers report being flooded.
- Agent PRs are not worse on average; the cost is reviewer attention spent on PRs that never get merged.
- Existing help is either hand-written rules (GitHub Actions such as anti-slop and PR Slop Gate, some of which auto-close PRs) or research models that were never checked against those rules or for fairness.
- The signals that predict rejection best (young account, no history in the repo) also describe every newcomer. A careless triage tool would send all newcomers to the back of the queue, and people often stop contributing after a first PR goes nowhere.

# Project questions

- Q1: Using only what is visible when a PR is opened, can we beat both chance and the rule-based filters at spotting outside PRs that stay unmerged for 30 days? Answer: yes. PR-AUC about 0.79 against 0.33 for a random order; accuracy about 82% against 67% for always guessing "merged".
- Q2: Which model works best when maintainers can only review part of the queue first? Answer: the calibrated linear SVM (0.792), followed closely by the ensemble at 0.787, LR + text at 0.784 and the MLP at 0.781.
- Q3: What drives the predictions, is the model unfair to first-timers, and can that be fixed? Answer: the author's merged PRs in the repo matter most. Good first PRs are still pushed back five to eight times as often as others, but a separate newcomer threshold brings that down to 1–2% with almost no loss of recall.

# Dataset

- 11,628 PRs from outside human contributors, 49 public GitHub repositories, 2,887 authors, opened 1 December 2024 to 16 October 2026. 932 of them (8.0%) were written with an AI coding agent.
- Sources: AIDev v5 on Hugging Face (CC-BY-4.0, 7.69 million agent PRs up to 31 March 2026), used to pick repositories and mark agent PRs; and the GitHub GraphQL API, used to download every PR in those repositories. Download date: 16 November 2026.
- Repository choice: from 25,402 AIDev repositories with over 100 stars, 4,759 were kept (not forks, agent PRs from at least two people besides the owner). A seeded hash picked repositories across four popularity bands; 50 were collected and 49 had PRs left after filtering.
- A second, lighter download fetched author, creation date and merge date for all 88,112 PRs in the 50 repositories, so author history is not cut off in busy projects.
- "Outside contributor" means GitHub lists the author as CONTRIBUTOR or NONE. Owners, members, collaborators and bots are excluded.
- Target y_not_merged_30d = 1 when the PR was not merged within 30 days. Positive rate 36.9% overall, 38.6% in training and 33.2% in the test period.

# Why a 30-day target

- The first label tried was "closed without merge". Rejected PRs take far longer to close than merged ones take to merge (median 10.5 hours against 0.9 hours).
- So on download day many recent future rejections were still open: the newest 30% showed only 10% positives against 29% in older data. That right-censoring would flatter the test set.
- Only PRs opened at least 30 days before the download are kept, and every PR gets the same 30-day window.

# Preprocessing

- Duplicates removed by GitHub id.
- Missing values: stars, forks and language are missing for about 12% of rows (renamed repositories); two track-record features for under 2%. Numbers get the training median, categories the label "unknown".
- Size features are heavily skewed (median PR adds 124 lines, the largest 670,793). Extreme PRs are kept; log(1 + x) plus standardisation is applied for logistic regression, the SVM and the MLP.
- Categories are one-hot encoded; levels with fewer than 50 training rows are grouped.
- No resampling; balanced class weights instead.
- Everything sits inside a scikit-learn Pipeline and ColumnTransformer, fitted on training folds only.

# Data leakage we found and removed

- GitHub's authorAssociation field describes the author today, not at PR time. In pilot data none of 511 repeat authors ever changed value between PRs, and "first-time contributor" never appeared. It is used only to select outside PRs, never as a model input.
- A count of the author's PRs across all sampled repositories was dropped because it depended on which repositories happened to be sampled.
- Right-censoring of recent PRs (see the 30-day target).
- A live-versus-stored feature check also caught truncated author history, a timezone mistake, and a bug that gave authors with no earlier decided PR the "last PR rejected" value. All were fixed.

# Features

- 48 features in total, all computed only from what existed before the PR was opened.
- Version 1 had 33: size (7: lines added and deleted, files, commits, test files, documentation files, lockfiles), description (12: title and body length, line count, empty body, code block, checklist, link, "fixes #n", conventional title, WIP title, docs/typo title, linked issues), author (4: earlier PRs to this repo, first PR here, account age, followers), agent (2: agent-written, which agent), repository and timing (8: stars, forks, language, PRs in the last 7 days, hour, weekday, CI result of the first commit, draft).
- Version 2 adds 15 track-record features. Repository (8): smoothed merge rate of outside PRs decided in the last 90 days, the same for first-timers, number decided, merges in the last 7 days, hours since the last merge, 30-day median time to merge, outside PRs still waiting, size compared with the project's typical merged PR. Author in this repo (7): counts of their past PRs here that were merged, decided and rejected; whether their latest decided PR was merged; how many of their PRs are open right now; days since their previous PR; their smoothed merge rate.
- For PRs newer than the AIDev snapshot, agent authorship is detected with the same markers AIDev relies on: branches starting codex/, copilot/ or cursor/, and agent co-author trailers.
- The "Logistic Regression + text" model adds TF-IDF words and word pairs from the title, body, file paths and branch name.
- Live check: 36 of the 48 features match exactly when recomputed from GitHub. Stars, forks and followers drift over time; most others differ only by rounding; a few repo counts differ because the live tool looks back 180 days.

# Train and test split

- Chronological: oldest 70% (8,139 PRs) for training, newest 30% (3,489 PRs, opened 16 August to 16 October 2026) for testing.
- Random splitting was rejected because the non-merge rate climbed from 17% at the end of 2024 to 46% in Q2 2026; a random split would leak the future.
- Tuning uses 5-fold GroupKFold with repositories as groups, so a model cannot memorise one project's habits.
- Thresholds, including the newcomer threshold, are picked on out-of-fold training predictions. The test set was never used to choose anything.

# Models compared

- Dummy classifier predicting the base rate (baseline).
- Logistic regression, elastic-net penalty, SAGA solver.
- Logistic regression + text (TF-IDF).
- Gaussian Naive Bayes.
- A decision tree (pruned by cost complexity).
- A random forest of 300 trees.
- XGBoost with 400 boosting rounds.
- Linear SVM calibrated to give probabilities.
- An MLP with 1–2 hidden layers, L2 weight decay and early stopping.
- Ensemble: average of logistic regression + text and XGBoost.
- Rule copies: anti-slop rebuilt from 10 of its roughly 34 checks (it closes a PR after 4 failed checks) and PR Slop Gate rebuilt from 4 of its 9 signals (it labels a PR at a score of 0.5). We could only rebuild checks our dataset can compute, so these are approximations of the real Actions.
- Newcomer-blind XGBoost: the tuned XGBoost retrained without the 12 author-history and newcomer features.
- Tuning: random search tried 12 candidate settings for each model (only 6 for the slow text model); each candidate was judged by grouped-CV PR-AUC and the winner was refitted on the full training set.

# Metrics

- Main metric: PR-AUC (average precision), because the class we look for is the minority (36.9%). A random order scores the positive rate, about 0.33 on test.
- ROC-AUC for comparison with other studies.
- Precision, recall, specificity and F1 at a threshold chosen on training data. A false positive is a good PR pushed back (unfair to the contributor); a false negative is a wasted PR reviewed early (costs the maintainer time).
- Accuracy at a threshold tuned for accuracy on training data. Easy to read but weak alone: always guessing "merged" already gets 66.8%.
- Brier score and reliability diagrams for calibration.
- Recall@20% and precision@20%: move the 20% most suspicious PRs to the back of the queue; recall@20% is the share of all unmerged PRs caught in that group, precision@20% is the share of the group that really went unmerged.
- Fairness: false-positive rate among merged PRs, separately for first-time human contributors and everyone else, and the ratio between the two, at the same 20% budget.

# Results table

| Model | PR-AUC | ROC-AUC | Accuracy | Precision | Recall | F1 | Brier | Recall@20% | Precision@20% |
|---|---|---|---|---|---|---|---|---|---|
| Linear SVM (calibrated) | 0.792 | 0.864 | 0.820 | 0.728 | 0.712 | 0.720 | 0.133 | 0.505 | 0.838 |
| Ensemble (LR + text, XGBoost) | 0.787 | 0.863 | 0.825 | 0.725 | 0.744 | 0.734 | 0.134 | 0.504 | 0.837 |
| Logistic Regression + text | 0.784 | 0.868 | 0.818 | 0.752 | 0.675 | 0.712 | 0.136 | 0.494 | 0.819 |
| MLP | 0.781 | 0.853 | 0.812 | 0.694 | 0.722 | 0.708 | 0.138 | 0.503 | 0.834 |
| XGBoost | 0.774 | 0.842 | 0.798 | 0.660 | 0.782 | 0.715 | 0.139 | 0.488 | 0.809 |
| Logistic Regression | 0.759 | 0.862 | 0.810 | 0.702 | 0.720 | 0.711 | 0.142 | 0.472 | 0.784 |
| XGBoost (newcomer-blind) | 0.746 | 0.815 | 0.794 | 0.584 | 0.730 | 0.649 | 0.161 | 0.484 | 0.802 |
| Random Forest | 0.744 | 0.839 | 0.816 | 0.686 | 0.730 | 0.707 | 0.144 | 0.474 | 0.787 |
| Decision Tree | 0.669 | 0.799 | 0.744 | 0.644 | 0.566 | 0.603 | 0.171 | 0.417 | 0.692 |
| Gaussian Naive Bayes | 0.631 | 0.798 | 0.780 | 0.554 | 0.798 | 0.654 | 0.208 | 0.425 | 0.705 |
| Rule: anti-slop (lite) | 0.376 | 0.560 | 0.676 | 0.710 | 0.042 | 0.080 | – | 0.255 | 0.423 |
| Dummy (prior) | 0.332 | 0.500 | 0.668 | – | 0.000 | – | 0.225 | 0.234 | 0.388 |
| Rule: PR Slop Gate (lite) | 0.330 | 0.474 | 0.668 | – | 0.000 | – | – | 0.190 | 0.315 |

- All numbers are on the 3,489-PR test set. Accuracy uses an accuracy-tuned threshold; precision, recall and F1 use an F1-tuned threshold. The rule rows use each tool's own rule, which fires on only 2% of PRs (anti-slop) or none (PR Slop Gate).

# Reading the results

- Every learned model beats the 66.8% "always merged" accuracy; the best reach about 0.79 PR-AUC, well over twice random.
- SVM: best PR-AUC (0.792) and Brier (0.133). Ensemble: best accuracy (82.5%) and F1 (0.734).
- Adding the 15 track-record features moved the top PR-AUC up from 0.729 (v1) to 0.792, and top accuracy up from 77.4% to 82.5%.
- Why not 85% accuracy: it was not reachable without using the test set to make choices, and we did not do that. About 82% is the honest number.
- The rule copies (0.376 and 0.330) rank PRs about as well as a coin. Long descriptions, emoji, spam-like names and AI-sounding phrases do not separate merged from unmerged PRs in this data.
- Cross-validation now agrees with test: XGBoost 0.756 in CV and 0.774 on test (with the 33 v1 features it dropped from 0.708 to 0.643).
- At its F1 threshold the SVM catches 71.2% of unmerged PRs at 72.8% precision and leaves 86.8% of merged PRs alone: 333 unmerged PRs missed, 308 merged PRs pushed back. On its PR curve it holds precision of 0.80 or more while finding 62% of unmerged PRs.
- Calibration: Brier 0.133–0.138 for the top models. The SVM is a little cautious on its most suspicious PRs (predicted 0.87, observed 0.93); LR + text and the MLP slightly overstate (0.82 vs 0.74, 0.79 vs 0.75), partly because the test period has fewer non-merges than training.

# What maintainers gain

- Parking the 20% highest-risk PRs at the back of the queue catches roughly half of every PR that ended up unmerged after 30 days, and 82–84% of the parked PRs were indeed unmerged.
- At a 40% budget the share caught is 77–79%.
- A random order would catch 20% and 40%, so the model finds about two and a half times more wasted PRs than chance at 20%.

# Which features matter

- Permutation importance (SVM) and SHAP (XGBoost) agree.
- Top feature: the number of the author's earlier PRs to this repo that were merged. Shuffling it costs the SVM 0.29 PR-AUC.
- Also near the top: the author's merge rate here and the outcome of their last PR; then draft status (0.14).
- Next come the project's current state: stars, waiting outside PRs, hours since the last merge, recent merge rate, and the PR's size against what the project usually merges.
- The PR's content adds little. Who sends it and where matters far more than what it says.

# Fairness to first-time contributors

- A first-time human contributor: a non-agent PR whose author had no earlier PR in that repo since 1 December 2024, opened at least 90 days after that date so "new" really means new.
- Fairness idea: equality of opportunity (Hardt, Price and Srebro). A good PR should have the same small chance of being pushed back whoever wrote it.

| Tool | FPR first-time humans | FPR everyone else | Ratio | PR-AUC |
|---|---|---|---|---|
| Linear SVM | 0.204 | 0.032 | 6.4× | 0.792 |
| Logistic Regression + text | 0.235 | 0.035 | 6.8× | 0.784 |
| MLP | 0.177 | 0.036 | 4.9× | 0.781 |
| XGBoost | 0.265 | 0.035 | 7.7× | 0.774 |
| Logistic Regression | 0.252 | 0.045 | 5.6× | 0.759 |
| XGBoost (newcomer-blind) | 0.164 | 0.048 | 3.4× | 0.746 |
| Rule: anti-slop (lite) | 0.358 | 0.359 | 1.0× | 0.376 |
| Rule: PR Slop Gate (lite) | 0.146 | 0.259 | 0.6× | 0.330 |

- At a 20% budget, learned models push back 18–27% of good first PRs against 3–5% for others: five to eight times as often. The test set has 226 merged first contributions.
- With the v1 features it was much worse: the SVM pushed back 53.1% against 1.9% (28 times).
- Why the track record helps: how newcomers fare depends heavily on the project. In the third of projects that are hardest on newcomers, 81% of their PRs stay unmerged; in the friendliest third, 50%. Knowing the project's record stops the model from reading "first PR here" as a rejection signal.
- The rules only look fair because their ranking is close to random. The newcomer-blind model is fairer (3.4×) but less useful.

# The newcomer threshold fix

- First-time human contributors get their own threshold, picked on training predictions so their false-positive rate matches everyone else's.

| Model | Policy | FPR first-time | FPR others | Recall | Flag rate | Precision |
|---|---|---|---|---|---|---|
| Linear SVM | single threshold | 0.128 | 0.020 | 0.420 | 0.160 | 0.873 |
| Linear SVM | group-aware, same budget | 0.022 | 0.042 | 0.412 | 0.163 | 0.837 |
| LR + text | single threshold | 0.119 | 0.020 | 0.386 | 0.148 | 0.865 |
| LR + text | group-aware, same budget | 0.013 | 0.037 | 0.389 | 0.152 | 0.848 |
| XGBoost | single threshold | 0.168 | 0.023 | 0.408 | 0.160 | 0.844 |
| XGBoost | group-aware, same budget | 0.022 | 0.065 | 0.438 | 0.186 | 0.782 |

- Same review budget: good first PRs pushed back drop from 12–17% to 1–2%. Recall barely moves (SVM 0.420 to 0.412) and rises for XGBoost.
- The cost: some false positives shift to established contributors, from about 2% to 4–7%.

# The deployed model

- The tool ships plain logistic regression with the newcomer threshold, not the SVM.
- Why: it ties for the best single-model cross-validation score (0.777) and its explanations are exact (each feature's contribution adds up to the score). The price is a lower test PR-AUC (0.759).
- On test, the newcomer threshold cuts first-timers' false-positive rate from 42.9% to 6.2%, level with everyone else's 6.5%, flagging 19.2% of PRs at 77.6% precision.
- Thresholds: 0.67 for everyone else, 0.88 for first-time contributors.
- Example: a merged first contribution to juliasymbolics/symbolicutils.jl (#1122) scores 0.79. A single 0.67 threshold would push it back; the 0.88 newcomer threshold keeps it in the normal queue. Reasons shown: the diff is 45× the size of what this project usually merges, and the author has nothing merged here yet. The anti-slop copy would have closed it.

# Environment

- Software: Python 3.13.5, pandas 3.1, DuckDB 2.0, scikit-learn 1.9.1, XGBoost, SHAP.
- Hardware: an ordinary Windows 11 laptop (CPU only, 16 GB of memory). A full training run of all models finishes in roughly 20 minutes.

# Limitations

- 50 repositories, all over 100 stars: small projects and other platforms may behave differently.
- "Not merged in 30 days" also covers PRs that were superseded or went stale, not only weak ones; about half of rejected agent PRs show no clear reason.
- Author history starts on 1 December 2024, so earlier contributors can look new.
- The live tool looks back only 180 days of project history.
- The rule baselines copy only the checks our data supports.
- Newcomer thresholds need recalibrating from time to time.
- The score orders a queue; it does not decide anything, and the tool never closes PRs.

# Future work

- More and smaller repositories with longer history.
- Models that read the code change itself.
- Automatic recalibration.
- Fairness built into training rather than only into thresholds.
- A study with maintainers measuring review time saved.
