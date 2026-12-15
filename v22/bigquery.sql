-- BigQuery Sandbox handoff only. Import market_cloud.csv into jp22.market_cells first.
CREATE OR REPLACE VIEW jp22.market_by_category AS
SELECT category, SUM(postings) AS postings, SUM(pay_count) AS comparable,
       SAFE_DIVIDE(SUM(pay_count), SUM(postings)) AS pay_coverage
FROM jp22.market_cells GROUP BY category;
SELECT category, postings, comparable, pay_coverage,
       DENSE_RANK() OVER(ORDER BY postings DESC) AS volume_rank
FROM jp22.market_by_category ORDER BY volume_rank;
SELECT COUNT(*) AS categories, SUM(postings) AS expected_10282,
       SUM(comparable) AS expected_942 FROM jp22.market_by_category;
