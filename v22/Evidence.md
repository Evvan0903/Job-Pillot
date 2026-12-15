# Evidence registry and JD keyword matrix

Commands run from the project root. Prefix module names in the Run column with `python -m` unless a shell command is shown. “Yes” permits only the scoped result, subject to personal contribution. The [aggregate evidence](evidence) and [test output](evidence/tests.txt) are versioned. This matrix maps project evidence to job families and makes no labor-market prevalence estimate.

| Skill | Implementation | Data | Run | Actual evidence | Status | Limitation | Resume |
|---|---|---|---|---|---|---|---|
| ETL, Postgres, idempotency | ../v2/db.py | Greenhouse | unittest v2.test_db | 10,282 unchanged on replay | Verified | Snapshot only | Yes |
| SQL joins, windows, CTE | ../v2/analysis.sql | Greenhouse | v2.analyze | 13 analyses in V2 | Verified | Saved cohort | Yes |
| Funnel, conversion, drop-off | warehouse/models/mart_funnel.sql | JTH | v22.product | 23,006 → 6,060 strict paths | Verified | Incomplete reporting | Yes |
| Time to interview | product.py | JTH | v22.product | Median 8 days across 2,813 | Verified | Jittered dates | Yes |
| Cohort analysis | warehouse/models/mart_cohort.sql | JTH | v22.product | 83 months, 2,625 within 30 days | Verified | Recorded processes | Yes |
| Retention | retention.py | UCI retail | v22.retention | 940/3,974 month-one buyers | Verified | External repurchase only | Yes |
| Scaling, K-means, elbow, silhouette | product.py | JTH | v22.product | 3,381 candidates, k=4, 0.640 | Verified | Exploratory multi-vacancy subset | Yes |
| PCA and segment profiles | product.py | JTH | v22.product | 92.68% variance in two axes | Verified | Overlapping timing measures | Yes |
| Missingness, class weighting, feature selection | ml_data.py, ml_benchmark.py | JTH | v22.ml_benchmark | Two feature sets, 24 configurations | Verified | Static profiles | Yes |
| Temporal CV and tuning | ml_protocol.json, ml_benchmark.py | JTH | v22.ml_benchmark | Three folds, 90-day gaps | Verified | Returning candidate selection | Yes |
| Logistic regression, RF, XGBoost | ml_benchmark.py | JTH | v22.ml_benchmark | AP .174, .173, .176 | Verified | Below skill rule .188 | Yes |
| Calibration, threshold selection | ml_benchmark.py | JTH | v22.ml_benchmark | 999 calibration, 2,085 threshold pairs | Verified | Only baseline retained sigmoid | Yes |
| ROC, AP, F1, confusion matrix | ml_benchmark.py | JTH | v22.ml_benchmark | 1,688 held out, 309 positives | Verified | No direct V2.1 comparison | Yes |
| TreeSHAP, error analysis | ml_benchmark.py | JTH | v22.ml_benchmark | Expertise Jaccard 0.1085 mean absolute margin | Verified | Attribution only | Yes |
| A/B, z-test, CI | ab.py | Criteo | v22.ab | +0.1152 pp, z=28.52 | Verified | Privacy-sampled contrast | Yes |
| SRM, power, MDE | ab.py | Criteo | v22.ab | Nominal SRM p=.999, MDE .00937 pp | Verified | Assumed 85:15 and planning inputs | Yes |
| Uplift, T-learner | ab.py | Criteo | v22.ab | 1,397,742 holdout, nonmonotone | Verified | No campaign ROI | Yes |
| Population advertising ATE | AB.md | Criteo | v22.ab | Released sample only | Partial | Selection weights unavailable | No |
| ATE, CATE, heterogeneous effects | callback.py | OpenIntro | v22.callback | +3.20 pp, city interaction p=.341 | Verified | Historical assigned-name signals | Yes |
| STL, trend, seasonality | forecast.py | BLS JOLTS | v22.forecast | 154 months | Verified | Revised national series | Yes |
| ARIMA, SARIMA, rolling validation | forecast.py | BLS JOLTS | v22.forecast | 12 test months, SARIMA MAE 315.56k | Verified | One vintage | Yes |
| dbt staging, intermediate and marts | warehouse/models | JTH | sh v22/warehouse/run.sh | 9 models, 3 marts | Verified | Local PostgreSQL | Yes |
| Fact and dimensions, incremental SQL | warehouse/models/fct_process.sql | JTH | sh v22/warehouse/run.sh | 42,288 then zero inserts | Verified | Immutable inputs | Yes |
| Lineage, data tests, docs | warehouse/run.sh | JTH | sh v22/warehouse/run.sh | 19 tests twice, catalog generated | Verified | Local docs | Yes |
| BI, interactive filters, Plotly | views.py, ../v2/dashboard.py | Six datasets | unittest v22.test_integration | Seven additional views, 14 charts | Verified | Local only | Yes |
| Tableau aggregate preparation | handoff.py | Greenhouse, JTH | v22.handoff | Nine panels | Verified | CSV only | Data prep only |
| Native Tableau workbook/actions | Handoff.md | Aggregates | Sign-in needed | No workbook | Blocked | No authoring session | No |
| BigQuery SQL | bigquery.sql | Greenhouse | Cloud console required | Local input reconciled | Implemented but Unverified | No cloud execution | No |
| Cloud warehouse and BI connection | Handoff.md | Greenhouse | Sign-in needed | No deployment | Blocked | No authorized sandbox | No |
| JobPilot live retention, online lift | ../v2/ML.md | No event stream | None | Design only | Missing | No online experiment | No |
| Regression and integration tests | test_integration.py and suites | All | See README | 52 passed | Verified | Pinned snapshots | Yes |

## Role mapping

| Family | Strongest verified evidence | Boundary for interviews |
|---|---|---|
| Data Analyst | PostgreSQL, Pandas, advanced SQL, data quality, dashboard, segmentation | No claim of user growth |
| Data Scientist | Rolling validation, RF, XGBoost, TreeSHAP, calibration, SARIMA | No production scoring or supervised lift |
| Product Data Scientist | Funnel, cohort, retail retention, randomized comparisons, power, heterogeneous effects | External outcomes identified separately |
| BI Analyst | Star schema, dbt models, tests, lineage, interactive Streamlit views | No Tableau authoring or cloud deployment claim |
| FinTech Analytics | Reconciliation, transaction cohorts, controls, risk of drift, uncertainty | No proprietary payments, fraud, lending or revenue outcomes |
