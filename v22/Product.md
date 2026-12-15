# Product analytics | French recruitment trajectories

**Scope.** Julien Romero, [JTH v1, Zenodo 21390581](https://zenodo.org/records/21390581), [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). The noncommercial study aggregates dated pseudonymous records. It measures recruiter-recorded progress. No sign-in, impression, click or product session is available. The separate [retail study](Forecast.md) measures actual repeat purchasing.

## Funnel and cohort design

The input contains 42,288 traces, 26,101 observed candidates, 4,116 vacancies and 78,195 dated stage events. The loader checks the archive checksum, grain and monotonic order of non-null dates. Multiple traces for a pair remain distinct in this process study. All traces enter at their first recorded stage. Spontaneous application is optional. Starting at shortlist, the strict path requires each previous milestone. Direct counts tolerate missing events. Optional second through fourth interviews are not required.

| Stage | Direct count | Strict path | Strict progression from prior |
|---|---:|---:|---:|
| Process | 42,288 | 42,288 | — |
| Shortlist | 37,734 | 37,734 | 89.23% |
| Qualification | 24,235 | 23,006 | 60.97% |
| Forwarding | 7,118 | 6,060 | 26.34% |
| First interview | 2,813 | 2,501 | 41.27% |
| Offer | 899 | 521 | 20.83% |
| Acceptance | 857 | 505 | 96.93% |

The largest absolute reduction was 16,946 traces between qualification and forwarding. Of 857 accepted offers, 290 lacked a first interview date. Audit handoff documentation, stage definitions and missingness before attributing losses to applicant behavior. No loss count represents confirmed rejections. Completion windows differ and late cohorts can be censored.

The elapsed time to first interview was a median eight days and a 90th percentile of 24 among 2,813 recorded first interviews. The clock starts at the earliest recorded milestone, including 75 processes first observed after the first three stages. There were 568 same-day interviews relative to the first observed event. Dates have anonymization noise. Avoid interpreting these as exact service times.

For 83 full monthly cohorts from April 2018 through February 2025, 2,625 of 41,285 processes recorded an interview within 30 days (6.36%). Use this fixed window for monitoring and show denominators alongside rates. For 24,674 candidates first seen before January 2025, 1,246 had another observed process starting on days 30–89. This describes recorded recruiting activity and cannot establish user retention.

## Candidate activity segmentation

Restrict to 3,381 candidates associated with at least two distinct vacancies in their first 90 days. This filters out single-vacancy histories that cannot show search breadth. Three standardized features capture log vacancy count, log(1 + span in days) and the share of process starts on days 30–89. A first pass using repeat-trace share produced clusters below the 5% size floor for every k. We replaced that sparse feature with activity timing and retained repeat-trace share only for profiling. Results are exploratory.

Examine the inertia elbow for k=1–7. Among k=2–7 with at least 5% in every group, k=4 maximized silhouette (0.640). The minimum group share was 10.65%. An alternate seed produced ARI 1.00 for k=4. Two PCA axes captured 92.68% of variance. Visualization rounds coordinates and hides bins under five. Fit used all scaled rows. Timing features overlap and the 30-day boundary helps define the separation. No external validation of distinct user types is implied.

| Group | Candidates | Mean distinct openings | Median activity span | Operational hypothesis |
|---|---:|---:|---:|---|
| 1 | 864 | 2.00 | 57 days | Check for stale status updates before reopening a case. |
| 2 | 1,742 | 2.00 | 8 days | Consolidate short-window messages from multiple recruiters. |
| 3 | 415 | 3.45 | 14 days | Review duplicate outreach across parallel roles. |
| 4 | 360 | 3.54 | 60 days | Trial a shared follow-up calendar for longer searches. |

Use these hypotheses for workflow design only. They do not measure applicant quality, causal effects or real cost savings.

## Independent causal check

Bertrand and Mullainathan (2004), [study](https://doi.org/10.3386/w9873), [OpenIntro documentation](https://www.openintro.org/data/index.php?data=resume). The analysis reads the [Rdatasets mirror](https://vincentarelbundock.github.io/Rdatasets/csv/openintro/resume.csv) of the [GPL-3 openintro package](https://cran.r-project.org/web/packages/openintro/index.html). Only aggregate contrasts are shared. The four analyzed fields matched the OpenIntro CSV.

This historical US correspondence experiment randomized name signals on fictional resumes within job ads. It measures differences in real callbacks for those signals. It cannot identify effects of any real person's race. The estimand is the resume-weighted average callback contrast between the study's White-associated and Black-associated name assignments, within ads. Every ad has one or two matched pairs of assignments. Use ad-clustered influence-function standard errors with finite-cluster adjustment. The 4,870 resumes across 1,323 ads produced 9.65% vs 6.45%, a +3.20-point contrast (95% interval +1.99 to +4.42, p < .001). City-conditional estimates were +3.88 points in Boston and +2.66 in Chicago. Their difference was +1.22 points (95% interval −1.28 to +3.71, p=.341). There is insufficient evidence of city heterogeneity.

Interpretation assumes random assignment within ads, no interference, comparable observation and independent ad clusters. Identical employers across ads and comparing multiple resumes may weaken those assumptions. The experiment covers two cities in 2001–02. It supports monitoring historical callback disparities, not automated hiring decisions or present-day Bay Area estimates. The separate Criteo study addresses ad targeting and has additional sampling restrictions.
