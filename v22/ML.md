# External JTH study | Recorded progression within 90 days

**Decision.** No fitted classifier earned a deployment recommendation. The strongest observed average precision (AP) was 0.188 for the calibrated skill rule versus an observed positive rate of 0.183. XGBoost caught 297 of 309 recorded progressions but flagged 1,315 other cases. Do not use the scores for hiring or candidate screening.

## Independent evaluation boundary

This noncommercial analysis uses Julien Romero's pseudonymized French [JTH records](https://zenodo.org/records/21390581) under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). Only aggregates leave the local workspace. No JobPilot user outcomes are involved.

V2.1 had already used both its model development and test samples. The new study reserved a subset of the **3,732 pairs previously excluded from both** because their candidates also appeared on later vacancies. We inspected anchor-date counts before locking the [design](ml_protocol.json). The holdout consists of 1,688 previously unmodeled pairs, 1,061 distinct candidates and 471 vacancies. Some identities had appeared elsewhere in V2.1. No candidate or vacancy ID crosses V2.2 partitions. No old V2.1 test pair enters training or evaluation here.

An anchor is the earliest recorded application, shortlist or qualification across traces for a pair. Positive means the first recorded resume forwarding, interview or offer was 0–90 days after that anchor. Exclude missing anchors and records with earlier outcomes. Unobserved advancement counts as zero. Event dates are noisy, profiles are static and fields may reflect later updates. The returning-candidate holdout depends on future activity. It tests transfer to a selected cohort, not prospective deployment. Changed outcomes and population prohibit a before/after comparison to V2.1.

| Partition | Anchor dates | Pairs | Positive rate |
|---|---|---:|---:|
| Fit | Jan 2018–Mar 2021 | 6,906 | 26.21% |
| Calibrate | Jul–Sep 2021 | 999 | 22.02% |
| Set threshold | Jan–Mar 2022 | 2,085 | 13.19% |
| Holdout | Jul 2022–Dec 2023 | 1,688 | 18.31% |

Earlier partitions exclude candidates and jobs in later partitions. Each gap allows the complete 90-day outcome window. Three rolling validation folds use only fit-period data with the same identity purge and time gap.

## Method and results

The classifiers drop availability indicators implicated in V2.1 shift. Use missing values for unavailable overlap, with training-fold median imputation and scaling. Compare two skill features against eight coverage and Jaccard features over skills, expertise, category and contract. No IDs or demographic fields are predictors. The baseline uses raw skill coverage, zero if absent, with calibration.

Test 24 configurations over three rolling folds. Vary feature subset, inverse class weighting, regularization or tree depth. Select by mean AP, breaking ties by ROC-AUC. All three chose eight features. Logistic used C=1 and balanced weights. RF and XGBoost selected depth 2, 100 trees and unweighted loss. Fit sigmoid maps on calibration rows only. The rule accepted an increasing sigmoid. All fitted classifiers had nonpositive calibration slopes, so the locked protocol preserved original scores to avoid reversing ranks. Choose each F1 threshold in a separate window, then write ml_lock.json before scoring holdout.

| Model | ROC-AUC | AP | Precision | Recall | F1 | Brier ↓ | TN / FP / FN / TP |
|---|---:|---:|---:|---:|---:|---:|---|
| Skill coverage | .514 | .188 | .191 | .699 | .300 | .151 | 466 / 913 / 93 / 216 |
| Logistic | .460 | .174 | .165 | .631 | .262 | .245 | 393 / 986 / 114 / 195 |
| Random forest | .464 | .173 | .176 | .838 | .292 | .157 | 170 / 1209 / 50 / 259 |
| XGBoost | .476 | .176 | .184 | .961 | .309 | .156 | 64 / 1315 / 12 / 297 |

The primary PR-area score (pr_auc) is step-integrated AP. A separate trapezoidal PR area is provided in ml_metrics.csv. Linear interpolation across ties gives an optimistic .381 for the rule. A trivial always-positive classifier would have F1 .309, effectively matching XGBoost. Metrics are descriptive per observed pair. Repeated people and vacancies prevent treating these as independent trials.

**Calibration and shift.** Missing skill overlap fell from 10.70% at fit to 3.50% on holdout. The skill rule's Brier score fell from .492 raw to .151 calibrated, yet its mean prediction of 21.65% still exceeded 18.31% observed. Logistic averaged 42.57%. XGBoost averaged 32.19% for 59 pairs missing skills, versus 11.86% observed. Monitor data collection and event completeness before tuning further.

**Interpretation.** XGBoost native TreeSHAP produced mean absolute raw-margin contributions of .1085 for expertise Jaccard, .0562 for contract Jaccard and .0484 for skill Jaccard. The maximum additivity residual was below 0.000001. These explain fitted scores, not causal importance or stable predictive value.

## Reproduce

Use [V2.1 dependencies and source download](../v21/README.md). Run from the repository root.

```sh
python -m v22.ml_benchmark
python -m unittest -v v22.ml_tests
```

See out/v22/ml_search.csv, ml_lock.json, ml_metrics.csv, ml_results.json, ml_shap.csv, ml_errors.csv and ml_calibration.csv. The latter groups predictions into nonempty tenth-width probability bins. During verification, a float32 JSON export fix exposed parallel RF summation variability of 3e−17 at a tied cutoff. RF F1 varied from .281 to .292. Setting RF to one worker produced byte-identical results JSON in two consecutive runs. The grid, ranking criterion, cutoff selection rule and outcome definition stayed fixed. No holdout tuning was performed. This holdout is now consumed.
