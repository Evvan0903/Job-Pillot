# JobPilot Technical Brief Outline

## Page 1: Problem, Objective, and Architecture

- Problem: job seekers face noisy search results, duplicate postings, unclear fit, stale job data, and time-consuming resume tailoring.
- Objective: build JobPilot, a Streamlit app that matches a resume/profile to jobs using live company-direct postings plus a reproducible offline benchmark corpus.
- Architecture:
  `Kaggle Offline Corpus + Greenhouse Live Source -> normalization -> deduplication -> profile extraction -> embeddings/retrieval -> hard filters -> weighted ranking -> feedback learning -> resume tailoring -> download`
- BAX-423 techniques: embedding retrieval, multi-stage ranking, adaptive feedback learning, and micro-batch/live API ingestion.

## Page 2: Data Pipeline, Ingestion, and Deduplication

- Kaggle Offline Corpus: large-scale historical/offline job data for embedding index experiments, skill distribution analytics, salary/location/role analytics, persona benchmark testing, ranking benchmark, and fallback mode.
- Greenhouse Live Source: public company-direct postings with current job titles, descriptions, locations, departments, `updated_at`, and real `absolute_url` apply links.
- Greenhouse Live Ingestion: users can add Greenhouse board tokens, board URLs, or best-effort company names from the Streamlit **Live Company Jobs** tab. The app saves tokens to `data/company_tokens.csv`, fetches current postings, and writes normalized results to `data/greenhouse_jobs.csv`.
- Greenhouse endpoint: `https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs?content=true`.
- Normalized schema includes `apply_url` and `link_status` so offline rows are never misrepresented as live links.
- Deduplication: exact hash over source/company token/title/location/apply URL plus fuzzy duplicate detection where dataset size allows it.
- Reliability: token failures are logged and skipped; missing salary or links do not crash the app.

## Page 3: Retrieval, Ranking, and Adaptive Learning

- Retrieval: profile text is compared against job text using MiniLM embeddings when enabled, or TF-IDF cosine fallback for fast local demos.
- Candidate pools:
  - Fresh Jobs Mode: Greenhouse live jobs.
  - Offline Benchmark Mode: Kaggle/offline jobs.
  - Hybrid Mode: combined and deduplicated source mix.
- Ranking formula:
  `final_score = embedding similarity + skill overlap + title fit + salary fit + location fit + seniority fit + visa fit + feedback bonus + live source boost - dealbreaker penalty`
- Hard filters handle contract, seniority, salary, location, defense/military, years required, sponsorship, and company-size constraints.
- Adaptive learning: accepted jobs increase similar skill/title/company weights; rejected jobs decrease them; skipped jobs receive a small penalty.
- Benchmark: 50 simulated feedback rounds report before/after Precision@10 and show a simple improvement chart.

## Page 4: Persona Tests, Benchmarks, Limitations, and Future Work

- Personas: Aisha, Marcus, Priya, and Kenji test career pivoting, new-grad search, niche experienced constraints, and visa-constrained search.
- Benchmarks:
  - retrieval/ranking results for persona Top-10 lists,
  - before/after adaptive learning Precision@10,
  - dedup row count before/after,
  - source coverage summary for Greenhouse vs Kaggle.
- Limitations: Kaggle rows may be stale, Greenhouse tokens can fail, salary extraction is conservative, sponsorship inference is approximate, and generated resumes require review.
- Future work: larger Kaggle backfill, persistent ANN index, richer learning-to-rank model, OAuth/user profiles, stronger salary parsing, and Cloud Run deployment automation.
