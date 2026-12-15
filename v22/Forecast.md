# Forecasting demand and measuring repeat purchases

These are independent external analyses. Two Greenhouse captures cannot support a monthly time series, and recruitment-stage records do not establish product visits.

## U.S. labor demand | Verified

**Decision.** For a national one-month outlook, retain seasonal naïve as a transparent reference. Consider SARIMA for planning with an error allowance. In the held-out year it reduced mean absolute error by 14.73% versus using the same month one year earlier. Twelve monthly errors are insufficient to establish a persistent advantage.

**Source and scope.** The [U.S. Bureau of Labor Statistics JOLTS public API](https://api.bls.gov/publicAPI/v2/timeseries/data/JTU000000000000000JOL?startyear=2024&endyear=2026) provided 154 consecutive monthly observations from January 2014 through October 2026. [BLS release table 8](https://www.bls.gov/news.release/jolts.t08.htm) and the [FRED series published by the St. Louis Fed](https://fred.stlouisfed.org/series/JTUJOL) describe the national, total nonfarm, unadjusted level of vacancies on the last business day, in thousands. October's preliminary 8,176 means 8.176 million openings. The series measures a stock of vacancies in a broad labor market. It cannot estimate Bay Area data-science listings or JobPilot traffic.

**Method.** Fit each model using observations strictly preceding its target. Start with 130 months and expand by one month after each observation. Compare a prior-month baseline, prior-year same-month baseline, ARIMA(0,1,1), and SARIMA(0,1,1)×(0,1,1)₁₂. Choose the smallest validation MAE from November 2024 through October 2025. Score the fixed specifications on November 2025 through October 2026 without retuning. Retrospective robust STL decomposition (period 12) is for visualization only and never enters any forecast.

| Model | Validation MAE | Validation RMSE | Test MAE | Test RMSE |
|---|---:|---:|---:|---:|
| Previous month | 495.50 | 544.75 | 731.67 | 824.43 |
| Same month last year | 665.08 | 764.28 | 370.08 | 424.57 |
| ARIMA | 401.15 | 440.71 | 597.60 | 707.98 |
| SARIMA | 220.54 | 266.13 | 315.56 | 383.27 |

All errors are thousands of openings. The November 2026 SARIMA estimate is 7.214 million after fitting all available months. It is an unpublished-month estimate as of December 14, 2026, with no observed error yet. The backtest uses one December data vintage including revised historical levels. Real-time results could differ through publication lags, data revisions or regime changes. A fresh API request may return revised values. Preserve both cached JSON files for exact replication.

## Separate product analytics case | Verified

**Source.** Daqing Chen (2015), [Online Retail, UCI Machine Learning Repository](https://doi.org/10.24432/C5BW33), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The script filters and aggregates purchases from a UK retailer. No transaction IDs or individual histories are included in the charts.

**Metric.** Define a cohort by first observed paid purchase month. Keep lines with a customer ID, positive quantity, positive price and no cancellation prefix. Count each customer once per month. Later returns are not netted against prior orders. A customer's activity at offset k requires another observed purchase that calendar month, regardless of intermediate gaps. December 2011 is incomplete and excluded. Right-censored cohort cells are absent. The denominator pools customers only from cohorts observable through k. An absent purchase in a fully observed month counts as zero.

| Measure | Result |
|---|---:|
| Raw invoice lines | 541,909 |
| Qualifying lines, December 2010 through November 2011 | 380,580 |
| Distinct qualifying invoices | 17,754 |
| Identified purchasers / first-observed monthly cohorts | 4,297 / 12 |
| Month-one repeat purchase | 940 / 3,974 (23.65%) |
| Month-one rate excluding the first observed cohort | 616 / 3,089 (19.94%) |
| Month-three repeat purchase | 893 / 3,317 (26.92%) |

The first month can contain established customers whose earlier history is invisible. Longer offsets also include fewer cohorts and different seasonal periods. The higher month-three percentage cannot establish a retention improvement. Use the rate without the first cohort as a sensitivity check when planning first-repeat campaigns. A randomized reminder test could measure incrementality, subject to customer consent. These outcomes are specific to the retailer and say nothing about JobPilot engagement.

## Reproduce

From the repository root with the project environment plus statsmodels 0.15.0, patsy, Plotly and openpyxl installed, run:

```sh
python -m v22.forecast
python -m v22.retention
python -m unittest -v v22.forecast_test
```

Under out/v22/, forecast.csv contains all 24 time-ordered forecasts. forecast_metrics.csv, forecast.json and forecast_components.csv supply scores and STL data. retention.csv and retention.json supply cohort counts and rates. Open forecast.html and retention.html offline for the charts. Five automated checks cover temporal isolation, decomposition reconciliation, scoring, cancellation logic, missing purchases and cohort denominators.
