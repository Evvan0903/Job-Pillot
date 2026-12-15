# JobPilot V2.2 | Recruitment Intelligence & Predictive Analytics

**Decision brief.** Preserve the transparent skill rule as a research reference. In a new retrospective study, none of the three trained models beat its average precision. Audit stage logging before interpreting recruiter drop-off. For national planning, SARIMA had the smallest validation and test MAE in this data vintage.

[Evidence and JD matrix](Evidence.md) · [Recruiting and callback analysis](Product.md) · [Temporal model study](ML.md) · [Criteo reanalysis](AB.md) · [Forecast and retail retention](Forecast.md) · [Account handoff](Handoff.md) · [Test log](evidence/tests.txt)

## Architecture and lineage

```mermaid
flowchart LR
 G[Greenhouse snapshot] --> P[(PostgreSQL jobpilot)]
 P --> M[13 SQL analyses and market views]
 J[JTH dates] --> R[(PostgreSQL jp22_input)]
 R --> S[dbt stg_traces]
 S --> I[int_path]
 I --> F[fct_process incremental]
 S --> D[dim_candidate and dim_vacancy]
 I --> T[dim_month]
 F --> A[Activity and funnel marts]
 D --> A
 F --> C[Monthly cohort mart]
 T --> C
 A --> K[K-means and PCA]
 J --> L[Isolated temporal ML benchmark]
 X[Criteo] --> U[Assigned-arm comparison and uplift]
 O[OpenIntro] --> V[Blocked callback contrasts]
 B[BLS JOLTS] --> W[Rolling forecasts]
 Q[UCI Online Retail] --> H[Purchase cohorts]
 M --> Z[Streamlit and Plotly]
 K --> Z
 C --> Z
 L --> Z
 U --> Z
 V --> Z
 W --> Z
 H --> Z
```

The six source populations are never joined. JTH alone supplies both French process and supervised studies. Greenhouse is the original market snapshot. External studies cannot establish JobPilot retention, campaign impact or recommendation accuracy. Original [PostgreSQL ERD and ingestion](../v2/README.md), [A/B design](../v2/ML.md) and [V2.1 benchmark](../v21/README.md) remain available.

## Verified results

| Study | Result | Practical interpretation |
|---|---|---|
| PostgreSQL and dbt | 42,288 traces, 78,195 events, 9 models, 19 checks on each build | Incremental replay inserted 0 rows. |
| JTH | 83 complete start months, 2,813 first interviews, median 8 days | Workflow gaps need review. |
| Activity | 4 clusters among 3,381 multi-vacancy candidates, silhouette .640 | Test coordination policies before drawing business conclusions. |
| Temporal prediction | 1,688 held-out pairs, skill AP .188, XGBoost .176 | Restrict to research. |
| Criteo | 13,979,592 sampled records, assigned conversion difference +.1152 percentage points | Original campaign effect cannot be recovered. |
| Callback audit | 4,870 randomized resumes, 1,323 ad clusters, +3.20-point historical signal contrast | City difference inconclusive. |
| Retail | 23.65% observed month-one repurchase | Separate customer case with right censoring. |
| BLS | 154 months, test MAE 315.56k vs 370.08k seasonal naive | 14.73% lower across 12 rolling predictions. |

### Warehouse contract

One immutable JTH trace per fact row, foreign-key relationships to candidate, vacancy and first-event calendar month dimensions. An anti-join loads previously unseen IDs, including late arrivals. A checksum and source reconciliation protect the pinned archive. Revised IDs would need a new input version or an explicit update strategy. Two builds each passed 28 nodes with zero errors. [Build results](evidence/dbt_results.csv) record each node. See [model definitions](warehouse/models/schema.yml). The optional BigQuery handoff and native Tableau workbook remain blocked by authentication. No paid services were activated.

### Reproduction

Use the [V2 local database](../v2/README.md), [V2.1 data and ML environment](../v21/README.md) and the frozen December exports under out/. For a fresh environment, install v22/requirements.txt with Python 3.14, provide an OpenMP runtime on macOS, and install dbt-core 1.12.8 and dbt-postgres 1.11.0 in a separate Python 3.12 environment with dbt on PATH. The supplied dbt profile uses the project-private socket. The original source and forecast vintages can change. Tests reconcile this specific capture.

```sh
mkdir -p out/v22
python -m v21.download
python -m v22.load
sh v22/warehouse/run.sh
python -m v22.product
python -m v22.ml_benchmark
# Download the pinned Criteo gzip as described in AB.md before running the next command.
python -m v22.ab
python -m v22.callback
python -m v22.retention
python -m v22.forecast
python -m v22.handoff
python -m v22.views
python -m unittest -v v2.test_db v2.ml_tests v2.dashboard_test v21.test_sprint v22.ml_tests v22.ab_test v22.forecast_test v22.test_integration
PYTHONPATH=. python -m streamlit run v2/dashboard.py --server.address 127.0.0.1 --server.port 8512
```

The original market view opens by default. Select an analysis to change studies. Open out/v22/Research.html for offline research charts and v22/warehouse/target/static_index.html for local dbt documentation. The repository includes aggregate results only. Follow the source-specific terms in the linked reports. Criteo-derived aggregates are shared under CC BY-NC-SA 4.0 and JTH aggregates are for noncommercial research with attribution. No proprietary employer or internship data were used.
