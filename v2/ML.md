# JobPilot | Offline ranking and experiment protocol

## Reproduce locally

Run from the repository root after producing the PostgreSQL export. Use the same project environment and set PYTHONPATH to include the repository root for Streamlit.

```sh
python -m v2.ml
python -m unittest -v v2.ml_tests
PYTHONPATH=. python -m streamlit run v2/label.py --server.address localhost
# After independent human review of the entire pool
python -m v2.ml_eval
```

Each rerun replaces generated rankings and the annotation queue. Archive the snapshot and the out/ml* files together before refreshing a study. The review tool saves choices after each click to out/ml_human.csv for one local reviewer. Keep this file private. The test of the save button used an isolated fixture directory.

## December 14, 2026 operational benchmark

The 10,282 current postings were indexed once with the project's TF-IDF implementation. It limits the vocabulary to 5,000 unigrams and bigrams and retrieves 100 jobs per existing demonstration persona by cosine similarity. This is a snapshot retrieval task. Historical jobs and saved feedback are excluded. Masking pay fields deliberately avoids salary parser artifacts in ranking. Salary requirements remain visible for human review.

All scorers rerank the same eligible shortlist. Rules keeps the weighted scorer with similarity zeroed. TF-IDF sorts by cosine alone. Hybrid uses the original weighted ranker including its company penalty and explanations. Differences between Hybrid and Rules therefore include both similarity and diversification. The Rules arm still depends on TF-IDF at retrieval.

| Reranker | Filled slots | Distinct postings | Mean employers per list | Median warm rerank, ms |
|---|---:|---:|---:|---:|
| Rules | 32/40 | 30 | 4.50 | 2.28 |
| TF-IDF | 32/40 | 30 | 4.50 | 0.51 |
| Hybrid | 32/40 | 29 | 5.00 | 5.60 |

Recorded run only. Each persona has one warmup and five timed reranks. The table takes the median across the four persona medians. Retrieval, fitting and shared filtering are excluded. Hybrid also creates explanations. These measurements describe local processing costs and exposure. They cannot establish quality, online latency or a statistically significant winner.

**Where supply was lost.** The four shortlists contained 400 profile-job rows. After applying the first matching exclusion reason, 23 survived for Aisha, 18 for Marcus, six for Priya and six for Kenji. The employer-size allowlist removed 65 of Priya's 100 rows and the sponsorship rule removed 42 of Kenji's. Marcus lost 78 to experience parsing, which can pick up unrelated mentions of years. The employer lists are proxies with unknown accuracy. Verify these constraints against explicit posting evidence and test a larger retrieval depth before training a ranker. Changing the order alone cannot restore those eight missing slots.

## Outputs and independent judgments

| File in out/ | Grain and meaning |
|---|---|
| ml_features.csv | Retrieved pair, first exclusion reason, cosine, skill overlap, title fit, location fit, seniority fit and required years minus candidate years when detectable |
| ml.csv | Strategy and profile, counts, warm reranking and one shared query time repeated for each strategy |
| ml_rankings.csv | Strategy, profile, job ID, position and strategy-specific score. Scores are uncalibrated. |
| ml_summary.json | Indexing time, input size, unique exposures by model and design sample size |
| ml_pairs.csv | Shuffled review queue of 45 distinct profile-job pairs from the three top tens plus five random controls per persona, 65 total. Pair keys include job content and candidate attributes. |
| ml_human.csv | Locally submitted pair ID, grade and primary consideration. No automatic labels. |
| ml_pilot.csv | Per-profile ranking metrics after complete review |

Historical challenge logs such as CareerBuilder and XING involve other candidates and vacancies ([dataset review](https://www.frontiersin.org/journals/big-data/articles/10.3389/fdata.2023.1245198/full)). They do not establish relevance for these four personas. The original simulated feedback routine derives labels from the ranker itself. This evaluation never calls that routine.

Have a reviewer unfamiliar with the rankings use the local interface. Keep rankings, scores, first exclusion reasons and model identities hidden. Judge fit to explicit constraints, actual responsibilities and qualifications. Grade 2 for strong fit, 1 for uncertain or partial fit, 0 for clear mismatch. Record one primary consideration. Missing evidence alone does not establish a violation. A second reviewer can independently score a separate copy for disagreement analysis and adjudication before evaluation.

Positive means grade 2. Precision@10 always divides by ten. MRR@10 uses the first strong match, with zero for none. Pooled NDCG@10 uses exponential gains and logarithmic discount, with all judged pairs for that profile defining the ideal order. Profiles with no positive gain have undefined NDCG. Random controls may fall outside the original shortlist. Pooling limits generalization and provides no complete denominator for recall. Do not report true recall or accuracy from this pilot. Current independent labels collected: **0**.

## Supervised and statistical boundaries

The optional command `python -m v2.ml_supervised` blocks without complete labels and at least 20 distinct profiles with eligible judgments. This is a feasibility floor, not a power calculation. Expand PERSONAS with independently authored profiles before creating a new pool. The Logistic Regression code uses a roughly 60/20/20 profile split with a fixed seed. It purges exact job IDs, normalized descriptions, employer-title matches and identical candidate records from earlier partitions. Inspect near-duplicate profiles separately before fitting. Median imputation and scaling fit on train only. A fixed 0.5 threshold yields precision, recall, F1 and ROC-AUC on judged eligible pairs. Standardized coefficients and an error table support review. This evaluates classification conditional on the pooled sample. Future snapshots require a new chronological holdout and rebuilding the index with only then-available jobs.

Only synthetic plumbing tests ran for the classifier. No fitted production model, XGBoost comparison, independent quality estimate or online effect exists. Before making inferential claims, predeclare Hybrid minus TF-IDF pooled NDCG@10 and determine a profile count from pilot variance and minimum meaningful difference. Use one independent query per candidate. For fully paired, defined measurements, ml_eval.paired_inference takes a Series indexed by candidate ID and returns a mean paired effect, percentile 95% CI from 10,000 profile resamples and a two-sided 10,000-draw sign-flip test under exchangeability. Undefined NDCG requires reporting omitted pairs and sensitivity to zero imputation. Only synthetic arithmetic tests ran. Four hand-built scenarios do not establish an independent population sample.

## Online A/B test design only

**Question.** Does Hybrid change the chance that an eligible account clicks an official job link within seven days of first requesting recommendations, compared with TF-IDF?

- Assign eligible, consenting signed-in accounts 1:1 by a stable randomized account key before the first request. Keep assignments sticky. Exclude internal/test traffic before assignment. Hold inventory, retrieval, filters and interface constant.
- Primary outcome is the proportion of assigned accounts with at least one logged outbound job click in seven days. Include empty lists and failed requests in the denominator. Count each account once. Clicks do not establish applications.
- Monitor sample-ratio mismatch, missing logs, zero-result rate, p95 end-to-end latency, failed requests and negative feedback. Investigate instrumentation failures and stop for safety regressions independently of efficacy.
- H0 is equal click probability. Use a two-sided two-proportion test at 5% and report the absolute percentage-point difference with a 95% confidence interval. Planning assumptions are a 10% control rate, 12% alternative and 80% power. The independent two-proportion normal approximation in ml.power_n requires **3,841 accounts per arm, 7,682 total**. Re-estimate using a real pre-period before launch.
- Enroll for at least two weekly cycles and to the fixed target, then wait for every seven-day window to mature. No interim efficacy looks. No users were assigned and no conversion lift was measured.
