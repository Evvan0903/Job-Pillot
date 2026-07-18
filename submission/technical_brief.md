# JobPilot Technical Brief

## 1. Problem and Objective

JobPilot is a Streamlit application for job matching, recruiting analytics, and resume optimization. The core problem is that job seekers face noisy search results, stale postings, duplicate jobs, unclear fit explanations, and time-consuming resume tailoring. JobPilot addresses this by combining live company-direct postings with a reproducible offline benchmark corpus, then ranking jobs against a resume or structured candidate profile.

The application is designed for the BAX423 final project option requiring a working user interface, ranked job recommendations, explanations, feedback controls, resume generation, batch analytics, and a technical discussion of architecture, techniques, test results, and limitations.

## 2. System Architecture

JobPilot follows this pipeline:

```text
Kaggle/offline benchmark data + Greenhouse live jobs
-> schema normalization
-> deduplication
-> resume/profile extraction
-> skill extraction
-> embedding or TF-IDF retrieval
-> hard filters
-> weighted ranking
-> explanation generation
-> feedback learning
-> tailored resume draft
-> CSV/Excel export
```

The app separates candidate pools into three modes. Fresh Jobs Mode uses only `data/greenhouse_jobs.csv`, which contains current Greenhouse postings and real apply URLs. Offline Benchmark Mode uses Kaggle/offline rows for reproducible analytics and persona testing. Hybrid Mode combines both sources, deduplicates the rows, and labels recommendations as either Greenhouse Live or Kaggle Offline.

## 3. Data Ingestion and Normalization

The live ingestion feature is implemented in the Streamlit tab named Live Company Jobs. Users can enter Greenhouse board tokens, board URLs, or best-effort company names, one per line. Examples include `stripe`, `https://boards.greenhouse.io/airbnb`, and `Scale AI`. The parser stores normalized company rows in `data/company_tokens.csv` with `company_display`, `board_token`, `input_type`, `original_input`, and `added_at`.

Greenhouse jobs are fetched from:

```text
https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs?content=true
```

Fetched jobs are normalized into this schema:

```text
job_id, source, company, company_token, title, location, department,
description, salary_min, salary_max, employment_type, seniority, skills,
apply_url, updated_at, ingested_at, job_hash, link_status
```

For Greenhouse rows, `source` is `greenhouse_live`. If the posting has a valid `absolute_url`, `link_status` is `live_apply_url`; otherwise it is `missing_url`. Offline rows are never given fake apply links. This directly fixes the risk of presenting benchmark data as current jobs.

Deduplication first uses an exact hash based on source, company token, title, location, and apply URL. A fuzzy duplicate pass is available for smaller datasets. In the current live dataset, 424 rows remained after exact and fuzzy deduplication, with 0 fuzzy drops.

## 4. BAX423 Techniques Used

JobPilot uses several course-relevant techniques:

- Live API micro-batch ingestion from Greenhouse public job boards.
- Schema normalization across live and offline datasets.
- Skill extraction from resume/profile text and job descriptions.
- Embedding-based retrieval when sentence-transformer models are enabled, with TF-IDF cosine similarity fallback for reliable local demos.
- Multi-stage ranking with hard filters and weighted soft scoring.
- Explainable recommendations through score components and plain-English ranking reasons.
- Adaptive learning from accept, reject, and skip feedback.
- Persona-based evaluation and batch analytics.

The ranking formula combines embedding similarity, skill overlap, title fit, salary fit, location fit, seniority fit, visa/sponsorship fit, learned feedback weights, source boost, and dealbreaker penalties.

## 5. User Interface and Deliverables

The working Streamlit app includes:

- Data tab for loading and previewing the selected candidate pool.
- Live Company Jobs tab for adding Greenhouse companies, fetching live jobs, showing fetch summaries, and viewing failed tokens.
- Upload CV / Profile tab for uploading a resume PDF or pasting resume text, extracting skills, setting target roles, salary, locations, and dealbreakers.
- Recommendations tab with card-based job results, source badges, match scores, matched and missing skills, why-ranked checklists, apply buttons, generate resume buttons, and feedback controls.
- Analytics tab with top skills, locations, companies, source distribution, seniority, role category, and salary distribution.
- Adaptive Learning tab with feedback logs, learned weights, and a 50-round Precision@10 simulation.
- Persona Tests tab for Aisha, Marcus, Priya, and Kenji benchmark profiles.
- Download tab for exporting top jobs as CSV or Excel.

## 6. Benchmark and Persona Results

The current Greenhouse live dataset contains 424 live jobs and 424 valid apply links. All loaded live jobs are labeled `greenhouse_live`.

Persona test results:

- Aisha: 3/3 checklist pass rate, 10 ranked rows returned.
- Marcus: 3/3 checklist pass rate, 10 ranked rows returned.
- Priya: 3/3 checklist pass rate, 10 ranked rows returned.
- Kenji: 3/3 checklist pass rate, 8 ranked rows returned.

Adaptive learning simulation:

- 50 simulated feedback rounds.
- Before Precision@10: 0.20.
- After Precision@10: 0.20.

The adaptive learning loop executes end to end and updates skill, title, and company weights. The flat Precision@10 result is a useful limitation: the live-only sample is relatively narrow, so the simple simulated preference rule did not improve the top-10 precision metric in this run.

## 7. Limitations and Future Work

Greenhouse board tokens can fail, return 404, or expose no jobs. JobPilot handles these cases without crashing and logs failed tokens in the UI. Salary parsing is conservative because many job descriptions omit structured salary fields. Sponsorship, seniority, and company-size inference are approximate because they depend on job description text. Generated resumes are deterministic drafts and should be reviewed before use.

Future work includes adding more job sources beyond Greenhouse, improving salary extraction, using a persistent vector index, training a richer learning-to-rank model from real feedback, adding user accounts, and deploying the app to Streamlit Cloud or Google Cloud Run.
