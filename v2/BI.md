# JobPilot market dashboard

Run from the repository root after exporting the current PostgreSQL snapshot and running the matching benchmark. Use the same Python environment as the core app.

```sh
python -m v2.eda
python -m unittest v2.dashboard_test -v
python -m streamlit run v2/dashboard.py --server.address localhost --server.port 8512
```

Open **out/dashboard.html** directly for a portable full-sample report. All six Plotly figures and the Plotly runtime are embedded. Use Streamlit for interactive filtering by role, geography and board. An empty selection includes all values. The three filters intersect. The ranking panel always references the complete benchmark, as filtering a ranked list would change the comparison. Regenerate the benchmark and report after changing snapshots.

## Decisions supported

- Select Analytics/BI and Data Science, then Bay Area. Compare the leading skill count with all postings in that slice, including rows without detected skills. Inspect large boards separately before choosing interview preparation priorities.
- Check employer concentration, missing skill mentions and unclassified compensation before comparing segments. Geography and seniority are heuristics. The dashboard uses title_seniority (title only). The older seniority field also inspects descriptions, where references to colleagues may cause misclassification. One location bucket wins for multi-location postings. No detected skill can reflect dictionary limitations.
- Review median annual USD base-range midpoints only for the ten largest eligible board samples with at least five eligible postings. This display threshold is not a statistical test. Other currencies, unknown base type or period, missing bounds, reversed bounds and zero or negative amounts do not enter the calculation. Even eligible advertised ranges can differ from negotiated pay.
- Inspect slots returned, warm reranking latency and employer variety on four benchmark personas. Employer counts in the market summary use Greenhouse board tokens. The ranking benchmark counts company strings within each list. Neither coverage nor timing measures relevance.

## Tableau import

The generated extracts are ready for Tableau. A native Tableau workbook has not been built or tested.

| File | Grain | Purpose |
|---|---|---|
| out/tableau_jobs.csv | One row per job_id | Role, employer, region, seniority, collection date and comparable pay |
| out/tableau_skills.csv | One row per distinct job_id and skill | Dictionary mentions in title or description |
| out/ml.csv | One row per profile and ranker | Separate data source for ranking diagnostics |

Create a logical one-to-many relationship using job_id with the jobs table on the one side. Set job_id and company_token to text. Do not physically flatten skill rows into the pay data. Use COUNTD(job_id) for postings, COUNTD(company_token) for employer boards and MEDIAN(annual_base_mid_usd) for comparable advertised midpoints. The denominator for demand is all filtered postings, including postings without a skill row. Leave missing pay null. Keep model diagnostics separate from market filters.

## December 14, 2026 snapshot

Across 10,282 postings from 52 boards, Python led the dictionary with 2,296 mentions (22.3%). Filtering to Analytics/BI and Data Science changed the ranking. SQL led with 185 of 326 postings (56.7%), followed by Python at 178 (54.6%). Among 115 Bay Area postings in those two categories, Python appeared in 75 and SQL in 71. Build a portfolio example that combines SQL aggregation and Python validation. These counts include overlapping mentions and do not identify required proficiency.

Only 942 postings had comparable pay. Five boards provided all qualifying ranges and Anthropic contributed 543. Avoid generalizing this sample to Bay Area compensation. Compare roles and geographies within an employer before using the results in salary discussions.
