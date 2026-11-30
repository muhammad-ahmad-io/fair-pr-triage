"""Context features: the project's and the author's track record, known strictly before each PR was opened.

Every feature uses only events with timestamps earlier than the PR's creation time:
  Repository (outside, non-bot PRs; resolution = merge or close):
    repo_prior_merge_rate_90d        smoothed share of PRs resolved in the previous 90 days that were merged
    repo_prior_resolved_90d          number of such PRs
    repo_newcomer_merge_rate_90d     same, restricted to PRs that were their author's first PR to the repo
    repo_median_merge_hours_30d      median time-to-merge of PRs merged in the previous 30 days
    repo_merges_prev_7d              PRs merged in the previous 7 days (maintainer throughput)
    repo_hours_since_last_merge      hours since the repository's most recent merge
    repo_open_outside_backlog        outside PRs opened in the previous 90 days and still unresolved
    size_vs_repo_merged_median       (additions + deletions) / median size of PRs merged in the previous 90 days
  Author, in this repository:
    author_prior_merged_repo         earlier PRs merged before this PR was opened (complete history)
    author_prior_resolved_repo       earlier PRs resolved before this PR was opened
    author_prior_merge_rate_repo     smoothed merged / resolved
    author_prior_rejected_repo       earlier PRs closed without merge before this PR was opened
    author_last_outcome_repo         outcome of the author's most recently resolved earlier PR (1 merged, 0 rejected, -1 none)
    author_open_prs_repo             the author's earlier PRs still unresolved when this PR was opened
    days_since_author_last_pr_repo   days since the author's previous PR to this repo (-1 if none)
  Text extras (for the text model): touched file paths and the branch name.

Writes dataset v2 = dataset v1 + these features + `paths` (touched files).

Usage: python -m fair_pr_triage.data.context_features <raw_github_dir> <history_dir> <dataset_v1.parquet> <dataset_v2.parquet>
"""
import glob
import os
import sys

import duckdb

raw_gh, hist_dir, data, out = sys.argv[1:5]
gh_files = sorted(glob.glob(os.path.join(raw_gh, "*", "prs.jsonl")))
hist_files = sorted(glob.glob(os.path.join(hist_dir, "*.jsonl")))
con = duckdb.connect()
con.execute(f"""
    CREATE TABLE rich AS
    SELECT lower(repo) AS repo, databaseId AS pr_id, author.login AS author, author.__typename AS author_type,
           authorAssociation AS assoc, CAST(createdAt AS TIMESTAMPTZ) AS created_at,
           CAST(closedAt AS TIMESTAMPTZ) AS closed_at, CAST(mergedAt AS TIMESTAMPTZ) AS merged_at,
           coalesce(additions, 0) + coalesce(deletions, 0) AS size, headRefName AS head_ref,
           array_to_string(list_transform(files.nodes, lambda x: x.path), ' ') AS paths
    FROM read_json_auto({gh_files!r}, format='newline_delimited', maximum_object_size=67108864, union_by_name=true)
    QUALIFY row_number() OVER (PARTITION BY databaseId) = 1
""")
con.execute(f"""
    CREATE TABLE hist AS
    SELECT repo, pr_id, author, CAST(created_at AS TIMESTAMPTZ) AS created_at, CAST(merged_at AS TIMESTAMPTZ) AS merged_at
    FROM read_json_auto({hist_files!r}, format='newline_delimited', union_by_name=true)
    QUALIFY row_number() OVER (PARTITION BY pr_id) = 1
""")
# first PR of each author in each repo (complete history) -> newcomer flag for historical PRs
con.execute("CREATE TABLE firsts AS SELECT repo, author, MIN(created_at) AS first_at FROM hist GROUP BY repo, author")
con.execute(f"CREATE TABLE ds AS SELECT pr_id, repo, author, created_at, additions + deletions AS size FROM '{data}'")
con.execute("""
    CREATE TABLE outside AS
    SELECT r.*, (r.created_at = f.first_at) AS was_first
    FROM rich r LEFT JOIN firsts f USING (repo, author)
    WHERE r.assoc IN ('CONTRIBUTOR', 'NONE') AND r.author_type = 'User' AND NOT (r.author ILIKE '%bot%')
""")
g = con.execute("SELECT AVG(CASE WHEN merged_at IS NOT NULL THEN 1.0 ELSE 0 END) FROM outside WHERE closed_at IS NOT NULL").fetchone()[0]
gf = con.execute("SELECT AVG(CASE WHEN merged_at IS NOT NULL THEN 1.0 ELSE 0 END) FROM outside WHERE closed_at IS NOT NULL AND was_first").fetchone()[0]
K = 10
con.execute(f"""
    CREATE TABLE feats AS
    SELECT d.pr_id,
      (SELECT COUNT(*) FROM outside o WHERE o.repo = d.repo AND o.closed_at < d.created_at AND o.closed_at >= d.created_at - INTERVAL 90 DAY) AS repo_prior_resolved_90d,
      ((SELECT COUNT(*) FROM outside o WHERE o.repo = d.repo AND o.merged_at < d.created_at AND o.closed_at >= d.created_at - INTERVAL 90 DAY) + {K} * {g})
        / ((SELECT COUNT(*) FROM outside o WHERE o.repo = d.repo AND o.closed_at < d.created_at AND o.closed_at >= d.created_at - INTERVAL 90 DAY) + {K}) AS repo_prior_merge_rate_90d,
      ((SELECT COUNT(*) FROM outside o WHERE o.repo = d.repo AND o.was_first AND o.merged_at < d.created_at AND o.closed_at >= d.created_at - INTERVAL 90 DAY) + {K} * {gf})
        / ((SELECT COUNT(*) FROM outside o WHERE o.repo = d.repo AND o.was_first AND o.closed_at < d.created_at AND o.closed_at >= d.created_at - INTERVAL 90 DAY) + {K}) AS repo_newcomer_merge_rate_90d,
      (SELECT MEDIAN(date_diff('minute', r.created_at, r.merged_at)) / 60.0 FROM rich r
         WHERE r.repo = d.repo AND r.merged_at < d.created_at AND r.merged_at >= d.created_at - INTERVAL 30 DAY) AS repo_median_merge_hours_30d,
      (SELECT COUNT(*) FROM rich r WHERE r.repo = d.repo AND r.merged_at < d.created_at AND r.merged_at >= d.created_at - INTERVAL 7 DAY) AS repo_merges_prev_7d,
      (SELECT date_diff('minute', MAX(r.merged_at), d.created_at) / 60.0 FROM rich r WHERE r.repo = d.repo AND r.merged_at < d.created_at) AS repo_hours_since_last_merge,
      (SELECT COUNT(*) FROM outside o WHERE o.repo = d.repo AND o.created_at < d.created_at AND o.created_at >= d.created_at - INTERVAL 90 DAY
                                         AND (o.closed_at IS NULL OR o.closed_at >= d.created_at)) AS repo_open_outside_backlog,
      d.size / GREATEST(1, (SELECT MEDIAN(r.size) FROM rich r WHERE r.repo = d.repo AND r.merged_at < d.created_at
                                                     AND r.merged_at >= d.created_at - INTERVAL 90 DAY)) AS size_vs_repo_merged_median,
      (SELECT COUNT(*) FROM hist h WHERE h.repo = d.repo AND h.author = d.author AND h.created_at < d.created_at AND h.merged_at < d.created_at) AS author_prior_merged_repo,
      (SELECT COUNT(*) FROM outside o WHERE o.repo = d.repo AND o.author = d.author AND o.closed_at < d.created_at) AS author_prior_resolved_repo,
      (SELECT COUNT(*) FROM outside o WHERE o.repo = d.repo AND o.author = d.author AND o.closed_at < d.created_at AND o.merged_at IS NULL) AS author_prior_rejected_repo,
      coalesce((SELECT CASE WHEN COUNT(*) = 0 THEN NULL WHEN arg_max(o.merged_at IS NOT NULL, o.closed_at) THEN 1 ELSE 0 END FROM outside o
                WHERE o.repo = d.repo AND o.author = d.author AND o.closed_at < d.created_at), -1) AS author_last_outcome_repo,
      (SELECT COUNT(*) FROM outside o WHERE o.repo = d.repo AND o.author = d.author AND o.created_at < d.created_at
                                         AND (o.closed_at IS NULL OR o.closed_at >= d.created_at)) AS author_open_prs_repo,
      coalesce((SELECT date_diff('hour', MAX(h.created_at), d.created_at) / 24.0 FROM hist h
                WHERE h.repo = d.repo AND h.author = d.author AND h.created_at < d.created_at), -1) AS days_since_author_last_pr_repo
    FROM ds d
""")
con.execute(f"""
    COPY (SELECT v.*, f.* EXCLUDE (pr_id),
                 (f.author_prior_merged_repo + 2 * {g}) / (GREATEST(f.author_prior_resolved_repo, f.author_prior_merged_repo) + 2) AS author_prior_merge_rate_repo,
                 r.paths
          FROM '{data}' v JOIN feats f USING (pr_id) LEFT JOIN rich r USING (pr_id)
          ORDER BY v.created_at) TO '{out}' (FORMAT PARQUET)
""")
print(con.execute(f"SELECT COUNT(*) rows, AVG(repo_newcomer_merge_rate_90d) newcomer_rate, AVG(author_last_outcome_repo) last_outcome FROM '{out}'").df().to_string(index=False))
