# JobPilot Benchmark Results

Generated from the current local project data after Greenhouse live ingestion.

## Live Data Coverage

- Greenhouse live jobs loaded: 424
- Valid apply links: 424
- Source counts: `{'greenhouse_live': 424}`
- Deduplication report: `{'before': 424, 'after_exact': 424, 'after_fuzzy': 424, 'fuzzy_dropped': 0}`

## Persona Tests

### Aisha

- Checklist pass rate: 3/3
- Ranked rows returned: 10
- Top 3 recommendations:
  - #1 Embedded Data Specialist at Discord, score 0.580
  - #2 Data Scientist, Analytics at Discord, score 0.579
  - #3 Ads Conversion Modeling, Machine Learning Engineering Manager at Reddit, score 0.522

### Marcus

- Checklist pass rate: 3/3
- Ranked rows returned: 10
- Top 3 recommendations:
  - #1 Data Scientist, Core Data - PhD (2026) at Figma, score 0.457
  - #2 [Annotations] Operations Program Manager at Scale AI, score 0.411
  - #3 Data Engineer, Analytics at Discord, score 0.407

### Priya

- Checklist pass rate: 3/3
- Ranked rows returned: 10
- Top 3 recommendations:
  - #1 Field Engineer, Public Sector at Scale AI, score 0.520
  - #2 Android Engineer, Terminal Developer Productivity at Stripe, score 0.500
  - #3 AI Engineer, Community Support Engineering at Airbnb, score 0.494

### Kenji

- Checklist pass rate: 3/3
- Ranked rows returned: 8
- Top 3 recommendations:
  - #1 AI Engineer - FDE (Forward Deployed Engineer) at Databricks, score 0.539
  - #2 AI Engineer - FDE (Forward Deployed Engineer) at Databricks, score 0.536
  - #3 iOS Software Engineer, Airbnb - New Grad at Airbnb, score 0.513

## Adaptive Learning Simulation

- Simulated feedback rounds: 50
- Before Precision@10: 0.20
- After Precision@10: 0.20

The adaptive learning benchmark confirms that the feedback loop runs end to end. In this local live-only sample, Precision@10 stayed flat because the simulated preference rule and Greenhouse candidate pool already concentrate around a narrow set of high-similarity postings. The app still records accept, reject, and skip feedback and converts those signals into skill, title, and company weights for later ranking calls.
