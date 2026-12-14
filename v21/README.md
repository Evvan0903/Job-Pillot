# Recruitment Intelligence & Predictive Analytics | V2.1

**Decision.** Keep the existing ranking workflow. A separate retrospective experiment found weak transfer across vacancy cohorts. The rule baseline beat both fitted models on held-out AUC. Independent JobPilot relevance judgments remain pending.

[Verified metrics](benchmark21.json) · [Employer statistics](stats21.json) · [32 tests](tests.txt) · [Tableau input](Tableau21.csv) · [Original experiment and power analysis](../v2/ML.md)

## 1. Two distinct evidence sources

**JobPilot.** December 14, 2026 Greenhouse capture of 10,282 jobs across 52 boards. All 65 ungraded pairs were unique and complete across four built-in profiles, 58 job IDs and 19 employers. Aisha has 22, Marcus 21, Priya 11 and Kenji 11. For the three original strategies, the union of returned results requires only 45 grades. The original queue retains 20 random controls. Review the 45 blinded pairs at grades 0/1/2, then rerun v21.review to score only this judged pool. Pooled NDCG depends on that pool. Four scenarios do not support population inference. New backfill results need additional judgments.

**External benchmark.** Julien Romero, [JTH, Zenodo record 21390581](https://zenodo.org/records/21390581), [dataset documentation](https://github.com/Aunsiels/JTH), [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). Noncommercial research only. We aggregated pseudonymized French recruiter records, constructed pair features and report aggregate results. No raw JTH rows, fitted models or applicant outputs are published. No JTH records were linked to Greenhouse.

The question is whether a recorded candidate–vacancy process reached resume forwarding or a subsequent interview or offer event. A zero means no such date recorded. It can include incomplete observation. This measures recorded progression among existing interactions, not candidate interest, true job fit or hiring probability. It reflects historical selection, recruiter behavior and reporting. Do not use this experiment for individual employment decisions.

### Design and results

- Combined 42,288 traces into 41,308 unique pairs, with 7,163 positive pairs. Repeated traces count once using any recorded qualifying event. Unseen pairs are never assigned negatives.
- Twelve predictors use skill, expertise, category and contract tag sets. For each field compute vacancy coverage, Jaccard similarity and availability on both sides. Empty sets yield zero similarity. IDs, process stages, demographic fields, pay, location and LLM attributes are excluded. Static profiles lack point-in-time guarantees.
- Held out the latest fifth of distinct vacancies by creation date, starting July 13, 2023. Removed 3,732 earlier pairs whose candidates occur in test. Training used 26,095 pairs. Test used 11,481 pairs from 9,260 candidates and 825 jobs, including 1,527 positives. Zero shared job or candidate IDs. Dates have anonymization noise. This is a retrospective cohort split, not a forward deployment simulation.
- Five GroupKFold splits by vacancy, removing validation candidates from each training fold. Tuned four configurations per algorithm on ROC-AUC. Standardized logistic regression selected C=10. XGBoost selected depth 2 and 150 trees. Training out-of-fold F1 set classification thresholds for each selected model. The skill-coverage rule uses a fixed 0.5 cutoff. Prefer AUC for threshold-independent comparison. No test-based refitting.

| Strategy | Precision | Recall | F1 | ROC-AUC | NDCG@10* |
|---|---:|---:|---:|---:|---:|
| Skill coverage | .171 | .559 | .262 | .584 | .801 |
| Logistic regression | .118 | .625 | .198 | .391 | .787 |
| XGBoost | .113 | .504 | .184 | .415 | .778 |

*Macro mean over 314 held-out candidates with both outcomes among observed pairs. Median list length was two. Ties receive averaged credit. These short lists make scores optimistic for catalog retrieval. No JobPilot accuracy or model superiority claim follows.*

**Error analysis.** XGBoost made 6,058 false positives and 758 false negatives. Its F1 fell from .233 with skill data on both sides to .076 without it. For incomplete expertise tags, recorded progression changed from 22.05% in training to 2.44% in test. With complete tags those rates were 16.72% and 15.95%. This reversal is consistent with a change in recording practices or population composition. Its cause is unknown. Mean AUC change after five held-out permutations was +.0178 for expertise Jaccard (AUC lost when shuffled) and −.0351 for expertise availability (AUC gained when shuffled). Correlated predictors complicate interpretation. No causal attribution or statistical winner is claimed. Two executions reproduced the same scores.

## 2. Employer-level inference on JobPilot

Estimate the posting-weighted difference in SQL and Python mention rates within the captured Analytics/BI and Data Science titles. Include zero-match jobs. Among 326 postings, SQL appeared 185 times, Python 178 and both 144. The observed difference is **+2.15 percentage points**.

Resample 48 boards with replacement 10,000 times, keeping each board's two counts and denominator together. Recompute the ratio of totals on every draw. The percentile 95% interval is **−4.86 to +8.83 points**. A two-sided sign-flip test under within-board exchangeability of the two labels gave **p=.611** (10,000 draws, plus-one correction). At .05 there is insufficient evidence of a directional advantage. This does not establish equality.

SQL led at 16 boards, Python at nine and 23 tied. Equal board weighting yields +6.48 points, a different estimand. Omitting one board at a time leaves +0.34 to +3.76 points. This checks single-board influence, whereas resampling changes multiple weights simultaneously. The interval is conditional on treating the selected boards as independent, comparable clusters. Within-board dependence is retained. Shared industry shocks, manual board selection and title/skill rules limit generalization. The full snapshot is descriptive. No probability sample of US employers exists here.

## 3. Tableau handoff

Native workbook unavailable. Tableau Public Web Authoring required sign-in. [Tableau21.csv](Tableau21.csv) is an aggregate of the V2 jobs and skills exports with one row per panel and label. No personal information or raw job text is needed.

1. Open [Tableau Public](https://public.tableau.com/app/discover), choose Create → Web Authoring, sign in and upload only Tableau21.csv.
2. Put Label on Rows, SUM(Value) on Columns and Panel on Filters. Select Market, sort descending and show bar labels.
3. Duplicate four times. Select Skills, Geography, Seniority and Salary separately. Format Salary as USD. Use the caption “Median posted annual base range midpoint by employer, 942 qualifying jobs”. Skills shows the ten most frequent terms.
4. Create a dashboard and tile the five sheets. Confirm Market, Geography and Seniority each total 10,282. Never sum across panels. These aggregates do not support cross-panel slicing. Use the original two CSVs related on job_id for a granular workbook.

## Reproduce

Use Python 3.14 and the [V2 setup](../v2/README.md) with its December exports. The optional external study requires the cited noncommercial terms. On macOS provide an OpenMP runtime for XGBoost. The tested environment reused scikit-learn's bundled libomp through DYLD_LIBRARY_PATH. The downloader checks the pinned record and file checksums. Preserve the original out directory for snapshot-specific tests.

```sh
python -m pip install -r v21/requirements.txt
python -m v21.download
python -m v21.benchmark
python -m v21.statistics
python -m v21.tableau
python -m v21.review
python -m unittest -v v2.test_db v2.ml_tests v2.dashboard_test v21.test_sprint
JOBPILOT_ML_OUT=out/review45 python -m streamlit run v2/label.py --server.address 127.0.0.1 --server.port 8513
```

Scripts write to out/. The versioned aggregate files document this run only. No changes were made to the original 25 test assertions or online A/B design. The latter assumes a 10% control rate, 12% alternative, 5% two-sided alpha and 80% power, requiring 3,841 accounts per arm. No online experiment was run.
