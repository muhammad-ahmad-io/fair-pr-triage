"""Build the modelling dataset from the collected GitHub PRs + AIDev agent labels.

Population: outside PRs (authorAssociation CONTRIBUTOR or NONE), human (non-bot) authors,
created at least FOLLOW_UP_DAYS before the collection cutoff, so every PR has the same observation window.
OWNER/MEMBER/COLLABORATOR PRs are dropped.

Target: y_not_merged_30d = 1 unless the PR was merged within 30 days of opening (fixed horizon; this
avoids right-censoring, where recent PRs that will be rejected are still open at collection time).

Every feature is computable at PR creation time. Nothing from after creation is used.
authorAssociation is NOT a feature (it reflects current status, see PILOT_REPORT.md).

Author history (prior PRs, repo load) is computed from <history_dir>/*.jsonl: every PR in each repo back to
HISTORY_START, collected by github_history.py. The main collection capped busy repos at 1,000 PRs, which
truncated history; the parity check (05-src/app/parity_check.py) caught this.

Usage: python -m fair_pr_triage.data.build_dataset <raw_github_dir> <raw_aidev_dir> <out_dir> <history_dir>
"""
import glob
import os
import sys

import duckdb

raw_gh, raw_aidev, out = (a.rstrip("/") for a in sys.argv[1:4])
history = sys.argv[4]
HISTORY_START = "2024-12-01"
CUTOFF = "2026-11-16"  # collection date
FOLLOW_UP_DAYS = 30
os.makedirs(out, exist_ok=True)
files = sorted(glob.glob(f"{raw_gh}/*/prs.jsonl"))
print("input files:", *files, sep="\n  ")

con = duckdb.connect()
con.execute(f"""
    CREATE TABLE gh AS
    SELECT * FROM read_json_auto({files!r}, format='newline_delimited', maximum_object_size=67108864,
                                 union_by_name=true, filename=true)
""")
con.execute(f"""
    CREATE TABLE aidev AS
    SELECT lower(regexp_extract(html_url, 'github.com/([^/]+/[^/]+)/pull', 1)) AS repo, number, agent
    FROM '{raw_aidev}/pull_request.parquet'
""")
con.execute(f"CREATE TABLE repo_meta AS SELECT lower(full_name) AS repo, stars, forks, language, license FROM '{raw_aidev}/repository.parquet'")

con.execute("""
    CREATE TABLE flat AS
    SELECT lower(repo) AS repo, number, databaseId AS pr_id, title, body,
           CAST(createdAt AS TIMESTAMPTZ) AS created_at,
           CAST(closedAt AS TIMESTAMPTZ) AS closed_at,
           CAST(mergedAt AS TIMESTAMPTZ) AS merged_at,
           state, isDraft AS is_draft, authorAssociation AS assoc, headRefName AS head_ref, baseRefName AS base_ref,
           additions, deletions, changedFiles AS changed_files,
           author.__typename AS author_type, author.login AS author,
           CAST(author.createdAt AS TIMESTAMPTZ) AS author_created_at,
           author.followers.totalCount AS author_followers,
           closingIssuesReferences.totalCount AS n_linked_issues,
           commits.totalCount AS n_commits,
           commits.nodes[1].commit.statusCheckRollup.state AS ci_state,
           list_transform(labels.nodes, lambda x: x.name) AS labels,
           files.nodes AS file_nodes
    FROM gh
    QUALIFY row_number() OVER (PARTITION BY databaseId ORDER BY filename) = 1
""")

# Complete PR history per repo (main collection + history pass), one row per PR.
con.execute(f"""
    CREATE TABLE hist AS
    SELECT * FROM (
        SELECT repo, pr_id, author, created_at, merged_at FROM flat
        UNION ALL
        SELECT repo, pr_id, author, CAST(created_at AS TIMESTAMPTZ), CAST(merged_at AS TIMESTAMPTZ)
        FROM read_json_auto({sorted(glob.glob(os.path.join(history, '*.jsonl')))!r}, format='newline_delimited', union_by_name=true)
    ) QUALIFY row_number() OVER (PARTITION BY pr_id ORDER BY created_at) = 1
""")
# History features, strictly before each PR's creation time.
con.execute(f"""
    CREATE TABLE histfeat AS
    SELECT pr_id,
           COUNT(*) OVER (PARTITION BY repo, author ORDER BY created_at
                          ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS author_prior_prs_repo,
           COUNT(*) OVER (PARTITION BY author ORDER BY created_at
                          ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS author_prior_prs_any,
           SUM(CASE WHEN merged_at IS NOT NULL THEN 1 ELSE 0 END)
               OVER (PARTITION BY repo, author ORDER BY created_at
                     ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS author_prior_merged_repo_approx,
           COUNT(*) OVER (PARTITION BY repo ORDER BY created_at
                          RANGE BETWEEN INTERVAL 7 DAY PRECEDING AND INTERVAL 1 SECOND PRECEDING) AS repo_prs_prev_7d,
           date_diff('day', TIMESTAMPTZ '{HISTORY_START}', created_at) AS repo_history_days
    FROM hist
""")
print("history rows:", con.execute("SELECT COUNT(*) FROM hist").fetchone()[0])

con.execute(f"""
    CREATE TABLE ds AS
    WITH base AS (
        SELECT f.*, a.agent AS aidev_agent,
               CASE
                 WHEN a.agent IS NOT NULL THEN a.agent
                 WHEN head_ref LIKE 'codex/%' THEN 'OpenAI_Codex'
                 WHEN head_ref LIKE 'copilot/%' THEN 'Copilot'
                 WHEN head_ref LIKE 'cursor/%' THEN 'Cursor'
                 WHEN body ILIKE '%Generated with Claude Code%' OR body ILIKE '%Co-Authored-By: Claude%' THEN 'Claude_Code'
                 WHEN body ILIKE '%Co-authored-by: Copilot%' THEN 'Copilot'
                 WHEN body ILIKE '%Co-authored-by: Cursor%' THEN 'Cursor'
               END AS agent,
               m.stars AS repo_stars, m.forks AS repo_forks, m.language AS repo_language,
               h.author_prior_prs_repo, h.author_prior_prs_any, h.author_prior_merged_repo_approx,
               h.repo_prs_prev_7d, h.repo_history_days
        FROM flat f
        LEFT JOIN aidev a ON f.repo = a.repo AND f.number = a.number
        LEFT JOIN repo_meta m ON f.repo = m.repo
        LEFT JOIN histfeat h ON f.pr_id = h.pr_id
    )
    SELECT repo, number, pr_id, created_at, author, agent, aidev_agent,
           agent IS NOT NULL AS is_agent,
           (author_prior_prs_repo = 0) AS first_time_in_repo,
           author_prior_prs_repo, author_prior_prs_any, author_prior_merged_repo_approx, repo_prs_prev_7d,
           -- outcome
           CASE WHEN merged_at IS NOT NULL AND merged_at <= created_at + INTERVAL 30 DAY THEN 0 ELSE 1 END AS y_not_merged_30d,
           CASE WHEN merged_at IS NOT NULL THEN 0 WHEN state = 'CLOSED' THEN 1 END AS y_closed_unmerged,
           state,
           date_diff('hour', created_at, closed_at) AS hours_to_close,
           -- size
           additions, deletions, changed_files, n_commits, is_draft,
           -- text
           length(title) AS title_len,
           length(coalesce(body, '')) AS body_len,
           body IS NULL OR length(trim(body)) = 0 AS body_empty,
           length(coalesce(body, '')) - length(replace(coalesce(body, ''), E'\n', '')) AS body_lines,
           regexp_matches(coalesce(body, ''), '```') AS body_has_code,
           regexp_matches(coalesce(body, ''), '(?i)(fix(es|ed)?|close[sd]?|resolve[sd]?)\\s+#\\d+') AS body_links_issue,
           regexp_matches(coalesce(body, ''), '(?i)- \\[[ x]\\]') AS body_has_checklist,
           regexp_matches(coalesce(body, ''), '(?i)(https?://)') AS body_has_url,
           regexp_matches(coalesce(title, ''), '^(feat|fix|docs|chore|refactor|test|ci|build|perf|style)(\\(.+\\))?!?:') AS title_conventional,
           regexp_matches(coalesce(title, ''), '(?i)\\b(wip|draft|do not merge)\\b') AS title_wip,
           regexp_matches(coalesce(title, ''), '(?i)\\b(typo|readme|docs?)\\b') AS title_docs_typo,
           n_linked_issues,
           -- files
           coalesce(len(list_filter(file_nodes, lambda x: regexp_matches(x.path, '(?i)(^|/)(tests?|__tests__|spec)(/|$)|\\.(test|spec)\\.|_test\\.'))), 0) AS test_files,
           coalesce(len(list_filter(file_nodes, lambda x: regexp_matches(x.path, '(?i)\\.(md|rst|txt)$'))), 0) AS doc_files,
           coalesce(len(list_filter(file_nodes, lambda x: regexp_matches(x.path, '(?i)(package-lock\\.json|yarn\\.lock|pnpm-lock\\.yaml|poetry\\.lock|Cargo\\.lock|go\\.sum)$'))), 0) AS lockfiles,
           -- author
           date_diff('day', author_created_at, created_at) AS author_account_age_days,
           author_followers,
           -- repo
           repo_stars, repo_forks, repo_language,
           -- timing
           hour(created_at AT TIME ZONE 'UTC') AS created_hour_utc,
           dayofweek(created_at AT TIME ZONE 'UTC') AS created_dow,
           -- CI at open (may be NULL = no checks)
           coalesce(ci_state, 'NONE') AS ci_state,
           assoc, repo_history_days,
           -- raw fields kept for the rule-based baselines and the demo (not model features)
           title, body, head_ref,
           len(regexp_extract_all(coalesce(title, '') || ' ' || coalesce(body, ''),
               '[\\x{{1F300}}-\\x{{1FAFF}}\\x{{2600}}-\\x{{27BF}}]')) AS n_emoji,
           len(regexp_extract_all(coalesce(body, ''), '`[^`\\n]+`|\\b[\\w/.-]+\\.(py|js|ts|tsx|go|rs|java|rb|cpp|c|h|md|json|ya?ml)\\b|\\b\\w+\\(\\)')) AS n_code_refs,
           coalesce(len(list_filter(file_nodes, lambda x: regexp_matches(x.path, '(?i)^(README\\.md|SECURITY\\.md|LICENSE(\\.\\w+)?|CODE_OF_CONDUCT\\.md)$'))), 0) > 0 AS touches_blocked_path,
           regexp_matches(author, '^\\d+$') OR regexp_matches(author, '\\d\\d') OR regexp_matches(lower(author), '(^|[-_])ai([-_]|$)') AS username_spammy
    FROM base
    WHERE author_type = 'User'
      AND assoc IN ('CONTRIBUTOR', 'NONE')
      AND created_at <= CAST('{CUTOFF}' AS TIMESTAMPTZ) - INTERVAL {FOLLOW_UP_DAYS} DAY
      AND NOT (author ILIKE '%bot%' OR author ILIKE '%-ci' OR author ILIKE '%-cicd')
""")

con.execute(f"COPY ds TO '{out}/fair_pr_triage_v1.parquet' (FORMAT PARQUET)")
con.execute(f"COPY (SELECT repo, number, pr_id, created_at, author, agent, y_not_merged_30d FROM ds) TO '{out}/fair_pr_triage_v1_index.csv' (HEADER)")

print(con.execute("""
    SELECT COUNT(*) AS rows, COUNT(DISTINCT repo) AS repos, COUNT(DISTINCT author) AS authors,
           ROUND(100.0 * AVG(y_not_merged_30d), 1) AS pct_positive,
           ROUND(100.0 * AVG(CASE WHEN is_agent THEN 1 ELSE 0 END), 1) AS pct_agent,
           ROUND(100.0 * AVG(CASE WHEN first_time_in_repo THEN 1 ELSE 0 END), 1) AS pct_first_time_in_repo,
           MIN(created_at) AS first, MAX(created_at) AS last
    FROM ds""").df().to_string(index=False))
print(con.execute("""
    SELECT COALESCE(agent, 'human') AS source, COUNT(*) AS n, ROUND(100.0 * AVG(y_not_merged_30d), 1) AS pct_positive
    FROM ds GROUP BY source ORDER BY n DESC""").df().to_string(index=False))
print(con.execute("""
    SELECT first_time_in_repo, is_agent, COUNT(*) AS n, ROUND(100.0 * AVG(y_not_merged_30d), 1) AS pct_positive
    FROM ds GROUP BY 1, 2 ORDER BY 1, 2""").df().to_string(index=False))
print("features:", len(con.execute("SELECT * FROM ds LIMIT 0").description))
