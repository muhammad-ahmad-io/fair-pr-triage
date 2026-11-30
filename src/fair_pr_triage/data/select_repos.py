"""Select a stratified pilot sample of AIDev-pop repos that receive agent PRs from non-owner humans.

Usage: python -m fair_pr_triage.data.select_repos <raw_aidev_dir> <out_csv> [n_repos] [seed]
"""
import sys
import duckdb

raw, out = sys.argv[1].rstrip("/"), sys.argv[2]
n = int(sys.argv[3]) if len(sys.argv) > 3 else 50
seed = sys.argv[4] if len(sys.argv) > 4 else "fair-pr-triage-pilot-v1"

con = duckdb.connect()
con.execute(f"""
    CREATE TABLE cand AS
    WITH prx AS (
        SELECT pr.*, repo.full_name, repo.stars, repo.is_forked,
               lower(pr.user) = lower(split_part(repo.full_name, '/', 1)) AS author_is_owner,
               (pr.user LIKE '%[bot]' OR pr.user IN ('Copilot')) AS author_is_bot
        FROM '{raw}/pull_request.parquet' pr JOIN '{raw}/repository.parquet' repo ON pr.repo_id = repo.id
    )
    SELECT full_name, any_value(stars) AS stars, COUNT(*) AS aidev_prs,
           SUM(CASE WHEN NOT author_is_owner AND NOT author_is_bot THEN 1 ELSE 0 END) AS nonowner_human_agent_prs,
           COUNT(DISTINCT CASE WHEN NOT author_is_owner AND NOT author_is_bot THEN user END) AS distinct_nonowner_humans
    FROM prx WHERE NOT is_forked
    GROUP BY full_name
    HAVING distinct_nonowner_humans >= 2
""")
con.execute(f"""
    COPY (
      SELECT * EXCLUDE (bucket, rk) FROM (
        SELECT *, CASE WHEN stars < 500 THEN 'a_100-499' WHEN stars < 2000 THEN 'b_500-1999'
                       WHEN stars < 10000 THEN 'c_2k-9.9k' ELSE 'd_10k+' END AS bucket,
               ROW_NUMBER() OVER (PARTITION BY CASE WHEN stars < 500 THEN 1 WHEN stars < 2000 THEN 2
                                                    WHEN stars < 10000 THEN 3 ELSE 4 END ORDER BY hash(full_name || '{seed}')) AS rk
        FROM cand)
      WHERE rk <= {n // 4} ORDER BY stars
    ) TO '{out}' (HEADER, DELIMITER ',')
""")
print("candidate repos:", con.execute("SELECT COUNT(*) FROM cand").fetchone()[0])
print(con.execute(f"SELECT COUNT(*) AS repos, SUM(aidev_prs) AS aidev_prs, MIN(stars) AS min_stars, MAX(stars) AS max_stars FROM read_csv_auto('{out}')").df().to_string(index=False))
