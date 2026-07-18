# JobPilot Submission Checklist

## Required Deliverables

- Working application: `app.py`
- Source code modules: `src/`
- Requirements file: `requirements.txt`
- README and run instructions: `README.md`
- Technical brief: `technical_brief.md`
- Benchmark/persona evidence: `benchmark_results.md`
- Prompt/process notes: `prompts.md`
- Deployment guide: `DEPLOYMENT.md`
- Public URL placeholder: `PUBLIC_URL.txt`
- Small local data files: `data/company_tokens.csv`, `data/greenhouse_jobs.csv`, `data/jobs_clean.csv`, `data/jobs_offline_sample.csv`, `data/feedback.csv`

## Rubric Coverage

- Ranked job recommendations: implemented in the Recommendations tab.
- Match explanations: implemented through recommendation card score details and why-ranked checklist.
- Feedback controls: implemented with accept, reject, and skip buttons.
- Generate Resume button: implemented per recommendation card.
- Batch analytics: implemented in Analytics tab with top skills, companies, locations, salary distribution, source mix, role categories, and seniority.
- Live jobs demo: implemented through Greenhouse live ingestion and Fresh Jobs Mode.
- Technical brief: included as `technical_brief.md`.
- Test and persona results: included as `benchmark_results.md`.
- Limitations: included in `technical_brief.md` and README.
- Public URL requirement: deployment-ready files are included, but the final public URL must be created from the user's GitHub/Streamlit account and pasted into `PUBLIC_URL.txt` before grading.

## Not Included In Final Zip

- `.venv/` local virtual environment
- `__pycache__/` cache folders
- `.DS_Store`
- Large original raw dump `techmap-jobs-dump-2021-09.json`
- Old `archive.zip`
- Raw Greenhouse JSON cache under `data/raw/`
