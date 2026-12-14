"""Offline retrieval and reranking. No model score is ever used as a label."""
import argparse
import hashlib
import json
import math
from dataclasses import asdict
from pathlib import Path
from statistics import NormalDist
from time import perf_counter

import numpy as np
import pandas as pd

from src.embeddings import EmbeddingIndex
from src.evaluation import PERSONAS
from src.ranking import _years_required, hard_filter_reason, score_job, rank_jobs
from src.skill_extractor import profile_to_text

MODELS = ("Rules", "TF-IDF", "Hybrid")
KEY = ["profile", "job_id"]


def power_n(p0=.10, p1=.12, alpha=.05, power=.80):
    """Two independent proportions, 1:1 allocation, normal approximation."""
    z = NormalDist().inv_cdf
    mid = (p0 + p1) / 2
    a = z(1 - alpha / 2) * math.sqrt(2 * mid * (1 - mid))
    b = z(power) * math.sqrt(p0 * (1 - p0) + p1 * (1 - p1))
    return math.ceil(((a+b) / (p1-p0)) ** 2)


def rerank(model, eligible, profile):
    if not len(eligible):
        return pd.DataFrame(columns=["job_id", "company", "score"])
    if model == "Hybrid":
        return rank_jobs(eligible, profile, top_n=10).rename(columns={"final_score":"score"})
    if model == "Rules":
        # Remove the similarity contribution from the original rules.
        scores = [score_job(r, profile)[0] for _, r in eligible.assign(similarity_score=0.).iterrows()]
    elif model == "TF-IDF":
        scores = eligible.similarity_score
    else:
        raise ValueError(model)
    return eligible.assign(score=scores).sort_values(
        ["score", "job_id"], ascending=[False, True]).head(10)


def run(jobs, dest):
    dest.mkdir(exist_ok=True, parents=True)
    if jobs.empty or jobs.job_id.isna().any() or jobs.job_id.duplicated().any():
        raise ValueError("Expected at least one posting and a unique non-null ID per posting")
    jobs = jobs.sort_values("job_id").reset_index(drop=True).copy()
    # Neither missing pay nor currencies inferred from prose should drive eligibility.
    jobs[["salary_min", "salary_max"]] = np.nan
    start = perf_counter()
    index = EmbeddingIndex(use_sentence_transformers=False).fit(jobs)
    fit_ms = 1000 * (perf_counter()-start)
    metrics, ranks, features, pool = [], [], [], []
    for name, p in PERSONAS.items():
        start = perf_counter()
        cand = index.search(profile_to_text(p), top_k=100)
        retrieval_ms = 1000 * (perf_counter()-start)
        reasons = cand.apply(lambda row: hard_filter_reason(row, p) or "", axis=1)
        eligible = cand[reasons.eq("")]
        for i, row in cand.iterrows():
            _, detail = score_job(row, p)
            years = _years_required(str(row.description))
            features.append(dict(profile=name, job_id=row.job_id, excluded=reasons[i],
                                 tfidf=row.similarity_score, skill_overlap=detail["skill_overlap"],
                                 title_fit=detail["title_relevance"], location_fit=detail["location_fit"],
                                 seniority_fit=detail["seniority_fit"],
                                 experience_gap=years-p.years_experience if years else None))
        ids = set()
        for model in MODELS:
            times = []
            for repeat in range(6):
                start = perf_counter()
                top = rerank(model, eligible, p)
                if repeat:
                    times.append(1000 * (perf_counter()-start))
            metrics.append(dict(profile=name, model=model, returned=len(top),
                                unique_companies=top.company.nunique(), eligible=len(eligible),
                                latency_ms=round(float(np.median(times)), 3),
                                retrieval_ms=round(retrieval_ms, 3)))
            for rank, r in enumerate(top.itertuples(), 1):
                ranks.append(dict(profile=name, model=model, rank=rank, job_id=r.job_id, score=r.score))
                ids.add(r.job_id)
        rest = jobs[~jobs.job_id.isin(ids)]
        ids.update(rest.sample(min(len(rest), 5), random_state=42).job_id)
        for jid in sorted(ids):
            pool.append(dict(profile=name, job_id=jid))
    pairs = pd.DataFrame(pool).merge(jobs[["job_id","title","company","location","description","apply_url"]],
                                    on="job_id", validate="many_to_one")
    pairs["candidate"] = pairs.profile.map({k: json.dumps(asdict(p), sort_keys=True)
                                            for k,p in PERSONAS.items()})
    pairs["pair_id"] = [hashlib.sha256(json.dumps(r, sort_keys=True).encode()).hexdigest()
                        for r in pairs.fillna("").to_dict("records")]
    pairs.sample(frac=1, random_state=12).to_csv(dest/"ml_pairs.csv",index=False)
    pd.DataFrame(features).to_csv(dest/"ml_features.csv", index=False)
    ranked = pd.DataFrame(ranks, columns=["model","profile","job_id","score","rank"])
    ranked.to_csv(dest/"ml_rankings.csv", index=False)
    pd.DataFrame(metrics).to_csv(dest/"ml.csv", index=False)
    result = dict(catalog=len(jobs), index_fit_ms=round(fit_ms, 2), pairs=len(pairs),
                  features=len(features), profiles=len(PERSONAS), sample_size_per_arm=power_n(),
                  unique_jobs=ranked.groupby("model").job_id.nunique().to_dict())
    (dest/"ml_summary.json").write_text(json.dumps(result, indent=2))
    print(result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="out/current.csv")
    parser.add_argument("--out", default="out")
    args = parser.parse_args()
    run(pd.read_csv(args.input), Path(args.out))
