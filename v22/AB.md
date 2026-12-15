# External experiment | Ad eligibility and conversion

**Source.** Eustache Diemert, Artem Betlei, Christophe Renaudin and Massih-Reza Amini, *A Large Scale Benchmark for Uplift Modeling*, AdKDD 2018. [Criteo AI Lab description, erratum and terms](https://ailab.criteo.com/criteo-uplift-prediction-dataset/) and [Criteo's corrected v2.1 release](https://huggingface.co/datasets/criteo/criteo-uplift/blob/main/criteo-research-uplift-v2.1.csv.gz). The data and any adaptations are licensed [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) without warranties. This noncommercial analysis aggregates the released records, constructs contrasts and fits two models. No raw records or weights are published. This experiment was run externally and has no JobPilot or Curastem traffic.

## Design and interpretation

- Unit is a user record in pooled randomized ad incrementality experiments. Treatment means assignment to possible targeting. Controls are withheld. Use conversion as the primary binary outcome. Neither observed ad exposure nor visit is a pretreatment predictor.
- Estimate the intention-to-treat ATE as the difference between assigned-arm conversion rates. Under the sharp design conditions, interpretation requires exchangeable assignment, overlap, consistent treatment and outcome definitions, no interference, and independent users. Criteo nonuniformly subsampled for privacy and does not provide population sampling weights. The original effect is not identifiable from this release. Interpret all effects as benchmark contrasts conditional on selection preserving exchangeability. Campaign-level dependencies cannot be estimated.
- Test equal conversion probabilities against a two-sided alternative at 5% with the pooled two-proportion z statistic. Report an unpooled normal interval. Compare realized arm counts with a nominal 85:15 split by Pearson chi-square. The published ratio is rounded and the check is a diagnostic rather than an original assignment audit. Standardized mean differences compare each projected feature using the square root of mean arm variances.
- Estimate prospective power for a +0.02 percentage-point alternative and the positive minimum detectable effect for 80% power using the observed control rate as planning input and the observed allocation. This normal approximation uses separate null and alternative variances. It does not justify a claim of historical design power.
- For an exploratory CATE model, uniformly subsample about 20% across the entire file with a seeded Bernoulli draw and shuffle it before splitting in half. Train separate histogram gradient boosting classifiers by assignment, using f0–f11 only. The T-learner subtracts predicted control from predicted treatment conversion probability. No hyperparameter search. The features are anonymous and assumed pretreatment. Never use projections to infer identities.
- Sort held-out records by predicted uplift, breaking ties by seeded shuffle. Compare actual assigned arms within five equal-sized score groups. Quintile 1 has highest predicted uplift. Compare first minus last group ITT via disjoint-group standard errors. This is an exploratory heterogeneity diagnostic conditional on this trained scoring rule. Pointwise intervals have no familywise adjustment. Avoid segment-level policy claims without independent replication.

## Reproduce

From the repository root with the V2 Python environment, run the following for noncommercial research. Reuse the local gzip when present. Its SHA-256 is checked before parsing. A full run reads every row for the primary comparison.

```sh
mkdir -p out/v22
curl -fLsS https://huggingface.co/datasets/criteo/criteo-uplift/resolve/main/criteo-research-uplift-v2.1.csv.gz -o out/v22/ab_criteo.csv.gz
python -m v22.ab
python -m unittest -v v22.ab_test
```

Rates in out/v22/ab_summary.json and out/v22/ab_uplift.csv are fractions. Effects ending in _pp are percentage points.

## Results and recommendation

| Released arm | Users | Conversions | Conversion rate |
|---|---:|---:|---:|
| Withheld | 2,096,937 | 4,063 | 0.19376% |
| Assigned targeting | 11,882,655 | 36,711 | 0.30895% |

Across 13,979,592 rows the benchmark ITT difference was **+0.11519 percentage points** (95% CI +0.10845 to +0.12192 points, z = 28.52, two-sided p < .001). Relative change in the release was +59.45%. The nominal SRM diagnostic gave p = .9989. The largest absolute standardized difference was .0488 on f3. Overall arm counts alone do not establish balance after subsampling. The 80%-power MDE was 0.00937 points and power at +0.02 points was 99.997%.

The T-learner used 1,397,743 training and 1,397,742 held-out rows. Subgroup intervals use Newcombe's method with Wilson bounds. Small counts in the middle groups motivate reporting Fisher's exact test per row in the CSV. The exploratory top-minus-bottom contrast was **+0.2420 points** (95% normal interval +0.1376 to +0.3464, p < .001). The predicted and observed effects disagree even in sign for the bottom group. Relatively few events in the middle groups make their estimates imprecise.

| Predicted uplift quintile | Predicted effect (pp) | Observed assignment difference (pp) |
|---|---:|---:|
| 1, highest | +0.6763 | +0.3815 |
| 2 | +0.0259 | +0.0130 |
| 3 | +0.0070 | +0.0050 |
| 4 | +0.0060 | +0.0065 |
| 5, lowest | −0.2424 | +0.1396 |

**Decision.** The top group warrants a new randomized targeting test with a fixed no-targeting holdout, explicit pre-exposure features and margin net of advertising costs. Avoid suppressing the lowest-ranked group based on these scores. The pattern is non-monotonic, the data are privacy-sampled and costs are absent. No original campaign lift, return on ad spend or change in JobPilot conversion is established.
