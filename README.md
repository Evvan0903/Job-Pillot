# JobPilot V2.2 | Recruitment Intelligence & Predictive Analytics

[Results and architecture](v22/README.md) · [Evidence registry](v22/Evidence.md) · [dbt](v22/warehouse) · [Model validation](v22/ML.md) · [A/B analysis](v22/AB.md) · [Forecasts](v22/Forecast.md)

This academic project combines a 10,282-posting market snapshot with independent research studies. The PostgreSQL and dbt workflow processed 42,288 French recruitment trajectories. A rolling US vacancies backtest reduced mean absolute error by 14.73% versus seasonal naive over 12 months. The test suite passed 52 Python checks and 19 dbt tests. Native Tableau and cloud warehouse verification require account access.

## V2.1 | Prior benchmark

[Final methods and results](v21/README.md) · [Model comparison](v21/benchmark21.json) · [Statistics](v21/stats21.json) · [Tableau handoff](v21/Tableau21.csv) · [Tests](v21/tests.txt)

The JobPilot market study covers 10,282 postings from 52 boards. Across 326 analytics and data science postings, the SQL–Python mention gap was +2.15 percentage points (employer bootstrap 95% interval −4.86 to +8.83). A separate French JTH research benchmark evaluated logistic regression and XGBoost on 11,481 held-out candidate–vacancy pairs. The simple baseline led on ROC-AUC. No independent JobPilot relevance accuracy or online lift has been measured.

## V2.0 | Data analytics and recommendation evaluation

[Technical report and setup](v2/README.md) · [SQL](v2/analysis.sql) · [Results](v2/evidence) · [Ranking evaluation](v2/ML.md) · [BI guide](v2/BI.md)

The December 2026 analysis covers 10,282 distinct postings from 52 employer boards. A PostgreSQL pipeline links jobs to skills and tracks ingestion runs. The offline comparison tests three rerankers and a fallback for underfilled lists. Independent relevance labels remain pending.

The original app below uses its own CSV files. Its saved June postings may have expired and the legacy feedback simulation measures rule agreement only.

## Original matching app


JobPilot is a Streamlit job-search copilot. A candidate can upload one PDF or DOCX resume, build a reusable profile, match against company-direct jobs, generate a job-specific resume and cover letter, download a complete application package, and track the application through offer or rejection.

## Candidate Workflow

The first tab, **Career Workspace**, is the primary product experience:

1. Upload a PDF/DOCX resume or paste resume text, then confirm target roles and locations.
2. Rank live company-direct jobs against the saved profile.
3. Select a matched job, or paste any complete job description found elsewhere.
4. Generate a truth-preserving tailored resume, cover letter, keyword-gap review, and downloadable ZIP.
5. Open the verified employer apply page and track the application status.

Generation never silently adds an unsupported employer, title, date, tool, certification, metric, or outcome. Missing job requirements are shown as gaps for the candidate to review.

## Data Modes

JobPilot now separates current jobs from benchmark data:

- **Fresh Jobs Mode**: uses Greenhouse Job Board API postings as the main candidate pool. These are company-direct, current postings with real clickable apply links.
- **Offline Benchmark Mode**: uses `data/kaggle_jobs.csv` when present, otherwise the bundled offline sample. These records are for benchmark, analytics, persona tests, and fallback. They may not have live apply links.
- **Hybrid Mode**: combines Greenhouse and Kaggle/offline rows, deduplicates them, and labels every recommendation as Greenhouse Live or Kaggle Offline.

The app never creates fake apply links. If a job has no valid `apply_url`, the card says it is an offline dataset record.

## Architecture

```text
Kaggle offline corpus + Greenhouse live postings
-> schema normalization
-> deduplication
-> PDF/DOCX resume and profile extraction
-> skill extraction
-> embedding or TF-IDF retrieval
-> hard filters
-> weighted ranking
-> feedback learning
-> truthful resume + cover letter application package
-> official apply-page handoff + local status tracker
-> ZIP/CSV/Excel download
```

Core BAX-423 techniques:

- Embedding-based candidate retrieval, with TF-IDF fallback for fast demos.
- Multi-stage ranking pipeline with hard filters, weighted scoring, diversity handling, and explanations.
- Adaptive learning from accept/reject/skip feedback.
- Streaming-style live ingestion through Greenhouse company-board micro-batches.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Run Locally

```bash
streamlit run app.py
```

By default, retrieval uses a fast local TF-IDF cosine index. This keeps the public Streamlit deployment lightweight and reliable. To use MiniLM sentence-transformers when network/model download is available, add `sentence-transformers>=2.7` to `requirements.txt`, then run:

```bash
JOBPILOT_USE_SENTENCE_TRANSFORMERS=1 streamlit run app.py
```

## Kaggle Offline Corpus

Place your Kaggle dataset here:

```text
data/kaggle_jobs.csv
```

The loader maps common URL columns such as `job_link`, `job_url`, `apply_link`, `application_url`, `url`, `posting_url`, and `job_posting_url`. If none exists, `apply_url` is blank and `link_status` is `offline_only`.

Use **Offline Benchmark Mode** for reproducible analytics, persona tests, benchmark ranking, and fallback demos.

## How to Fetch Live Greenhouse Jobs From the App

Greenhouse needs a board token, not just a company name. JobPilot lets you add companies directly inside the UI.

1. Open the **Live Company Jobs** tab.
2. Paste one Greenhouse board token, board URL, or company name per line.

Examples:

```text
stripe
databricks
https://boards.greenhouse.io/airbnb
Scale AI
```

3. Click **Add Companies**.
4. Click **Fetch Live Jobs**.
5. Switch the sidebar mode to **Fresh Jobs Mode**.
6. Go to **Upload CV / Profile**, upload or paste your resume, save the profile, and run matching.

Saved companies are stored in:

```text
data/company_tokens.csv
```

The app calls:

```text
https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs?content=true
```

Live job results are saved to:

```text
data/greenhouse_jobs.csv
```

If one company token fails or returns 404, the app logs it in the failed-token list and continues with the companies that worked.

## App Tabs

- **Career Workspace**: the four-step candidate flow for resume upload, job matching, application-package generation, and application tracking.
- **Data**: load Kaggle/offline benchmark data and preview the selected candidate pool.
- **Live Company Jobs**: add Greenhouse board tokens or URLs, fetch current company-direct postings, and view failed tokens.
- **Upload CV / Profile**: upload PDF or paste resume text, extract skills, choose target roles, salary, locations, and dealbreakers.
- **Recommendations**: run matching, view polished job cards, explanations, feedback controls, apply links, and resume generation.
- **Analytics**: top skills, companies, locations, seniority, source mix, role categories, and salary distribution.
- **Adaptive Learning**: feedback log, learned weights, and 50-round Precision@10 simulation.
- **Persona Tests**: Aisha, Marcus, Priya, and Kenji benchmark profiles with pass/fail checks.
- **Download**: export top jobs as CSV or Excel with `apply_url` and `link_status`.

## Deployment

The final project rubric requires a public URL at grading time. See `DEPLOYMENT.md` for the full checklist.

Recommended Streamlit Community Cloud deployment:

1. Push the contents of the `submission/` folder to a GitHub repository.
2. Create a Streamlit Community Cloud app from that repository.
3. Set the main file to `app.py`.
4. Deploy the app.
5. Paste the public URL into `PUBLIC_URL.txt`.
6. Keep the public URL accessible until grading is complete.

Google Cloud Run:

1. Add a Dockerfile that installs `requirements.txt`.
2. Expose Streamlit on `$PORT`.
3. Deploy with `gcloud run deploy`.

## Known Limitations

- Kaggle/offline jobs are not guaranteed to be current.
- Salary extraction is conservative and leaves unclear salaries blank.
- Visa sponsorship and company-size inference are approximate.
- “Search the whole web” is not a literal guarantee. The automatic live pool currently uses configured public Greenhouse company boards; candidates can paste a full JD from any other public source for tailoring.
- “One-click apply” means generate the complete application package, record it, and open the verified employer page. JobPilot does not bypass employer login, consent, screening questions, or CAPTCHA.
- Resume and cover-letter generation is deterministic and must be reviewed before submission.
- The application tracker is stored locally in `data/applications.csv`; it is not yet a multi-user database.
- Greenhouse board tokens can change or fail; failures are logged rather than crashing the app.
