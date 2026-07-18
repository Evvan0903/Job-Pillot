# JobPilot AI Prompts

1. **UI redesign**: "Redesign the Streamlit app as a clean white SaaS product with pink accent colors, metric cards, recommendation cards, and polished spacing." Output was implemented as reusable CSS and helper functions.
2. **Greenhouse ingestion**: "Improve Greenhouse ingestion so each company token is fetched from the public board API, failures are logged, and real apply URLs are preserved." Output was adapted into concurrent, capped ingestion.
3. **Link validation**: "Audit job links and prevent fake links from appearing in recommendation cards or downloads." Output became `is_valid_url`, `apply_url`, and `link_status`.
4. **Mode separation**: "Separate Fresh Jobs Mode, Offline Benchmark Mode, and Hybrid Mode so live recommendations use Greenhouse and benchmarks use Kaggle/offline data." Output became the sidebar mode selector and candidate-pool routing.
5. **Ranking refactor**: "Refactor ranking so the selected candidate pool flows through retrieval, hard filters, weighted scoring, source labeling, and explanations." Output was patched into `run_matching` and `rank_jobs`.
6. **Resume workflow**: "Improve resume upload flow with extracted text preview, skill chips, profile summary, and an explicit Find Matching Jobs button." Output was added to the Profile tab.
7. **Recommendation card design**: "Create job cards showing title, company, source badge, score, fit components, matched/missing skills, explanation, apply button, resume generation, and feedback." Output was implemented in `src/ui_helpers.py`.
8. **Adaptive learning**: "Explain and display feedback learning with accept/reject/skip weights and a 50-round Precision@10 benchmark." Output was added to the Adaptive Learning tab.
9. **Persona testing**: "Make persona tests visually clean with Top-10 results, source mix, and pass/fail tables for Aisha, Marcus, Priya, and Kenji." Output was kept in the existing evaluation module and restyled in the app.
10. **Technical brief**: "Clarify the architecture with Kaggle as the offline corpus and Greenhouse as the live current source." Output was incorporated into `brief_outline.md`.
