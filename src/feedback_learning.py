from __future__ import annotations

from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

from .ranking import rank_jobs, score_job
from .retrieval import retrieve_candidates
from .skill_extractor import UserProfile
from .utils import FEEDBACK_PATH, split_pipe


def load_feedback(path: Path = FEEDBACK_PATH) -> pd.DataFrame:
    if path.exists():
        return pd.read_csv(path)
    return pd.DataFrame(columns=["job_id", "feedback", "company", "title", "skills", "timestamp"])


def save_feedback(row: dict, path: Path = FEEDBACK_PATH) -> None:
    existing = load_feedback(path)
    pd.concat([existing, pd.DataFrame([row])], ignore_index=True).to_csv(path, index=False)


def build_feedback_weights(feedback_df: pd.DataFrame) -> dict[str, float]:
    weights = defaultdict(float)
    impact = {"accept": 0.035, "reject": -0.04, "skip": -0.012}
    for _, row in feedback_df.iterrows():
        delta = impact.get(row.get("feedback"), 0)
        weights[f"company:{row.get('company')}"] += delta
        for skill in split_pipe(row.get("skills")):
            weights[f"skill:{skill}"] += delta
        for word in str(row.get("title", "")).lower().split():
            if len(word) > 2:
                weights[f"title:{word}"] += delta / 2
    return dict(weights)


def relevance_label(row: pd.Series, profile: UserProfile) -> int:
    score, details = score_job(row, profile)
    if details["skill_overlap"] >= 0.4 and details["title_relevance"] >= 0.45 and score > 0.45:
        return 1
    return 0


def precision_at_10(ranked: pd.DataFrame, profile: UserProfile) -> float:
    if ranked.empty:
        return 0.0
    labels = [relevance_label(row, profile) for _, row in ranked.head(10).iterrows()]
    return float(np.mean(labels)) if labels else 0.0


def simulate_feedback_rounds(jobs: pd.DataFrame, profile: UserProfile, rounds: int = 50) -> dict:
    candidates = retrieve_candidates(jobs, profile, top_k=min(100, len(jobs)))
    baseline = rank_jobs(candidates, profile, top_n=20)
    before = precision_at_10(baseline, profile)
    simulated = []
    weights = {}
    for i in range(rounds):
        ranked = rank_jobs(candidates, profile, top_n=10, feedback_weights=weights)
        if ranked.empty:
            break
        row = ranked.iloc[i % len(ranked)]
        rel = relevance_label(row, profile)
        fb = "accept" if rel else ("reject" if i % 3 else "skip")
        simulated.append({"feedback": fb, "company": row["company"], "title": row["title"], "skills": row["skills"]})
        weights = build_feedback_weights(pd.DataFrame(simulated))

    after_ranked = rank_jobs(candidates, profile, top_n=20, feedback_weights=weights)
    after = precision_at_10(after_ranked, profile)
    return {"before_precision_at_10": before, "after_precision_at_10": after, "rounds": len(simulated), "weights": weights}
