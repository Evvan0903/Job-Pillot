# JobPilot V2 | Market analytics and ranking evaluation

**Decision.** Which skills merit a combined portfolio example, and how should a recommender handle short result lists? In the December 14, 2026 Greenhouse snapshot, 57 of 115 Bay Area analytics and data science postings mentioned both Python and SQL. Filling empty slots from deeper retrieval preserved all 32 original results across four scenarios. Human judgments are still needed to assess usefulness.

[SQL](analysis.sql) · [Outputs](evidence) · [Ranking and experiment design](ML.md) · [Dashboard guide](BI.md) · [Tests](evidence/tests.txt)

## Before and after

| Dimension | June archive / Phase 0 | December 14 run | Status |
|---|---|---|---|
| Postings and employers | 424 / 10 | 10,282 / 52, of which 58 IDs also appeared in June | Verified |
| Relational tables | 0 | 6 on PostgreSQL 19 plus a market view | Verified |
| Skill coverage | 227/424 | 6,510/10,282 with a dictionary match | Verified |
| Duplicate stress test | 848 rows retained | 424 distinct postings retained from 848 rows | Verified |
| Repeat import | No database | 10,282 unchanged, 0 inserts or updates | Verified |
| Automated tests / SQL analyses | 0 / 0 | 25 passed / 13 executed | Verified |
| Ranking | Weighted pipeline with a circular simulation | Three same-pool rerankers, six features, four demo profiles and a depth comparison | Verified |
| Accuracy and inference | Proxy only | 65 blind review pairs pending. Logistic regression and paired tests exercised on synthetic fixtures only | Partial |
| BI | Basic app charts | Six Plotly charts, Streamlit filters, two Tableau-ready files | Verified |
| Native Tableau / XGBoost / online test | None established | No workbook, boosted model or live experiment | Missing |

These are separate samples with changed extraction and board coverage. Differences do not measure market growth or extraction accuracy.

## Architecture

```mermaid
flowchart LR
 A[Public Greenhouse boards] --> B[Timestamped raw files]
 B --> C[Pandas normalization and validation]
 D[Historical CSV] --> E[(PostgreSQL)]
 C --> E
 E --> F[Latest capture view]
 F --> G[SQL and EDA]
 F --> H[TF-IDF retrieval and reranking]
 H --> I[Blinded review queue]
 H --> J[Streamlit and Plotly]
 G --> J
 G --> K[Tableau extracts]
```

## ERD and data dictionary

```mermaid
erDiagram
 companies ||--o{ jobs : lists
 jobs ||--o{ job_skills : mentions
 skills ||--o{ job_skills : describes
 ingestion_runs ||--o{ observations : records
 jobs ||--o{ observations : appears_in
```

| Table | Grain, keys and interpretation |
|---|---|
| companies | One Greenhouse board token, recorded display name. A board is a proxy for an employer. |
| jobs | One board-qualified upstream ID. job_id is the canonical Greenhouse string. The pair board/upstream_id is unique. title, location, category, geo and bay_area describe the latest accepted content. apply_url is the source link. observed_at is the capture timestamp for the stored version. source_updated comes from the board. details preserves the normalized record including description. |
| skills | One canonical dictionary term per observed skill. |
| job_skills | One job_id and skill pair, both foreign keys. Count distinct jobs after a join. |
| ingestion_runs | One committed import with snapshot kind, timestamp and balanced counts for input, invalid, duplicate, new, changed and unchanged rows. |
| observations | Unique run and job membership. Historical membership survives updates. Full past text lives in the saved files. |

See [DDL](schema.sql) for indexes, data types and constraints. The market view scopes analysis to the latest committed current batch. The combined 10,648-ID catalog also includes 366 June-only records. The original matching UI retains its separate saved CSV workflow.

## ETL and assumptions

The collector reads complete public board responses, avoiding the original 50-row cap. Of 68 attempted tokens, 52 returned postings and 16 returned HTTP 404. Board URLs, timestamps and failures remain in the local manifest. All 10,282 captured rows had distinct source IDs and link strings. No application link was individually tested. A failed board does not delete historical records but will be missing from that capture. Do not treat an absence as a closure.

The import canonicalizes company token and numeric source ID into the existing Greenhouse ID format. The primary key survives edits to titles, URLs and hash recipes. The application also uses these IDs before legacy fuzzy deduplication. The database stages rows via COPY, detects content changes, upserts jobs and refreshes their skill relationships in a transaction. The digest excludes the collection timestamp and legacy hash. Historical rows cannot replace newer content. The current view reflects the latest processed capture, so import snapshots in chronological order.

## SQL findings and decisions

- [Skill demand](evidence/03_demand.csv) uses 326 Analytics/BI or Data Science titles across 48 boards. SQL appeared in 185 and Python in 178. Both appeared in 144. In the Bay Area subset Python led 75 to 71, with 57 overlapping. Show both skills together and segment by geography.
- [Sensitivity](evidence/13_sensitivity.csv) excluded one employer board at a time. The overall SQL minus Python gap remained positive in all 48 runs, ranging from 0.34 to 3.76 percentage points. This is a sensitivity range, not a confidence interval.
- [Title signals](evidence/04_seniority.csv) tagged 87 of 138 Data Science roles senior or above under a short keyword rule. Only 14 explicitly signaled early career. Keep ambiguous titles reviewable. Dashboard title categories are finer than this SQL grouping. The original ranker also looks in descriptions.
- [Compensation](evidence/07_pay.csv) accepts a single explicit annual USD base range with two dollar signs and clear period and type cues. pay_low/high are advertised endpoints, pay_period is annual, pay_type is base and pay_currency is USD. Missing and ambiguous values stay null. No FX or hourly conversions. Only 942 rows qualified and 543 came from one board. Avoid a market-wide salary estimate.
- [Eligibility](evidence/09_coverage.csv) showed just six eligible jobs apiece for Priya and Kenji after top-100 retrieval. Ranker changes alone cannot fill ten slots. [Depth comparison](evidence/depth.csv) holds the catalog, profiles, scoring and filters fixed. Full top-300 reranking filled 40/40 but retained only 16/32 old results. Appending eligible jobs from positions 101–300 filled 40/40 and retained 32/32. Treat this as an offline fallback candidate. Lower mean cosine on the two expanded lists merits human review before rollout.
- Role, region and skill tags are heuristics. A Bay Area mention includes multi-location jobs. Unmatched US locations may fall under Other. No estimate represents all Bay Area openings or job-seeker behavior.

## Reproduce

Run at the repository root. Tested with Python 3.14, Pandas 3.0.3, NumPy 2.4.6, scikit-learn 1.8, Streamlit 1.58, Plotly 6.7 and psycopg 3.3.10. Use a dedicated PostgreSQL database and supply JOBPILOT_DSN via your environment. The default local socket is for the bundled macOS setup below. No database credentials are tracked.

```sh
python -m pip install -r v2/requirements.txt
# Optional local database on Apple Silicon when no external DSN is set
npm install --prefix .pgbin --ignore-scripts @embedded-postgres/darwin-arm64@19.0.0-beta.20
sh v2/localdb.sh
# Collect a new snapshot, process, load, evaluate and test
sh v2/run.sh
# Or pass an existing local capture directory as the first argument
PYTHONPATH=. python -m streamlit run v2/dashboard.py --server.address localhost --server.port 8512
```

The runner sequences collect, prepare, db, ml, depth, eda and verify. Each Python step also runs independently with python -m v2.MODULE. Run sh v2/verify.sh against a populated database and generated files. Stop this project's local instance with sh v2/localdb.sh stop. A new API capture changes results. The checked-in evidence contains aggregates only. Raw feeds, annotations and local database files remain outside Git. Archive out/ before a refresh. The dashboard, local reviewer and original app have separate entry points. Never use private resumes in a shared demo.
