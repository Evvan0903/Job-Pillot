from __future__ import annotations

import re
from collections import defaultdict

import numpy as np
import pandas as pd

from .skill_extractor import UserProfile
from .utils import KNOWN_SPONSORS, LARGE_COMPANIES, clean_text, split_pipe


def _contains_any(text: str, options: list[str]) -> bool:
    low = text.lower()
    return any(opt.lower() in low for opt in options if opt)


def _years_required(text: str) -> int:
    years = [int(x) for x in re.findall(r"(\d+)\+?\s+years?", text.lower())]
    return max(years) if years else 0


def _role_category(title: str) -> str:
    low = title.lower()
    if any(x in low for x in ["machine learning", "ml ", "ai engineer", "applied scientist", "research scientist"]):
        return "ML/AI"
    if "engineer" in low and any(x in low for x in ["data", "platform", "mlops"]):
        return "Data/ML Engineering"
    if any(x in low for x in ["analyst", "bi "]):
        return "Analytics/BI"
    if "scientist" in low:
        return "Data Science"
    return "Other"


def hard_filter_reason(row: pd.Series, profile: UserProfile) -> str | None:
    text = f"{row.get('title','')} {row.get('description','')} {row.get('company','')}"
    title = clean_text(row.get("title")).lower()
    seniority = clean_text(row.get("seniority")).lower()
    employment = clean_text(row.get("employment_type")).lower()
    company = clean_text(row.get("company"))

    deal_text = " ".join(profile.dealbreakers).lower()
    if ("no senior" in deal_text or "no staff" in deal_text) and (seniority in {"senior", "staff", "principal"} or re.search(r"\b(senior|staff|principal)\b", title)):
        return "senior/staff title excluded"
    if "no junior" in deal_text and (seniority in {"junior", "entry"} or "junior" in title):
        return "junior title excluded"
    if ("no contract" in deal_text or "no temp" in deal_text or "contract" in deal_text) and employment in {"contract", "temporary"}:
        return "contract/temp employment excluded"
    if profile.minimum_salary and not pd.isna(row.get("salary_max")) and float(row.get("salary_max") or 0) < profile.minimum_salary:
        return "salary below minimum"
    if profile.strict_location and profile.preferred_locations and not _contains_any(clean_text(row.get("location")), profile.preferred_locations):
        return "location mismatch"
    if any(x in text.lower() for x in ["defense", "military", "clearance"]) and any("defense" in d.lower() or "military" in d.lower() for d in profile.dealbreakers + profile.excluded_industries):
        return "defense/military excluded"
    years_req = _years_required(text)
    if years_req and profile.years_experience + 0.5 < years_req:
        if f"no {years_req}+" in deal_text or years_req >= 3:
            return f"requires {years_req}+ years"
    if profile.visa_requirement and company not in KNOWN_SPONSORS:
        return "visa sponsorship risk"
    if "no companies with fewer than 100 employees" in deal_text and company not in LARGE_COMPANIES:
        return "small company excluded"
    return None


def score_job(row: pd.Series, profile: UserProfile, feedback_weights: dict | None = None) -> tuple[float, dict]:
    feedback_weights = feedback_weights or {}
    job_skills = set(split_pipe(row.get("skills")))
    user_skills = set(profile.extracted_skills)
    matched = sorted(job_skills & user_skills)
    missing = sorted(job_skills - user_skills)

    similarity = float(row.get("similarity_score", 0) or 0)
    skill_overlap = len(matched) / max(len(job_skills), 1)
    title_relevance = 1.0 if _contains_any(clean_text(row.get("title")), profile.target_roles) else 0.25
    if profile.target_roles:
        title_tokens = set(" ".join(profile.target_roles).lower().split())
        title_words = set(clean_text(row.get("title")).lower().split())
        title_relevance = max(title_relevance, len(title_tokens & title_words) / max(len(title_tokens), 1))
    salary_max = row.get("salary_max")
    salary_fit = 0.7 if pd.isna(salary_max) or not salary_max else min(max(float(salary_max) / max(profile.minimum_salary or 1, 1), 0), 1.2) / 1.2
    location_fit = 0.6 if not profile.preferred_locations else (1.0 if _contains_any(clean_text(row.get("location")), profile.preferred_locations + ["Remote"]) else 0.25)
    seniority = clean_text(row.get("seniority")).lower()
    seniority_fit = 0.8
    if profile.years_experience < 2 and seniority in {"entry", "junior", "associate"}:
        seniority_fit = 1.0
    elif profile.years_experience >= 5 and seniority in {"mid", "senior", "staff", "principal"}:
        seniority_fit = 1.0
    elif seniority in {"senior", "staff", "principal"} and profile.years_experience < 4:
        seniority_fit = 0.2
    visa_fit = 1.0 if not profile.visa_requirement or row.get("company") in KNOWN_SPONSORS else 0.2
    risk_penalty = 0.0 if hard_filter_reason(row, profile) is None else 0.35

    feedback_bonus = 0.0
    for skill in job_skills:
        feedback_bonus += feedback_weights.get(f"skill:{skill}", 0)
    feedback_bonus += feedback_weights.get(f"company:{row.get('company')}", 0)
    for word in clean_text(row.get("title")).lower().split():
        feedback_bonus += feedback_weights.get(f"title:{word}", 0)
    feedback_bonus = float(np.clip(feedback_bonus, -0.25, 0.25))

    final = (
        0.28 * similarity
        + 0.22 * skill_overlap
        + 0.16 * title_relevance
        + 0.10 * salary_fit
        + 0.09 * location_fit
        + 0.08 * seniority_fit
        + 0.05 * visa_fit
        + feedback_bonus
        - risk_penalty
    )
    details = {
        "matched_skills": matched,
        "missing_skills": missing[:8],
        "skill_overlap": skill_overlap,
        "title_relevance": title_relevance,
        "salary_fit": salary_fit,
        "location_fit": location_fit,
        "seniority_fit": seniority_fit,
        "visa_fit": visa_fit,
        "feedback_bonus": feedback_bonus,
        "risk_penalty": risk_penalty,
        "role_category": _role_category(clean_text(row.get("title"))),
    }
    return float(final), details


def explain_job(row: pd.Series, details: dict, rank: int) -> str:
    salary = "unknown salary"
    if not pd.isna(row.get("salary_min")) or not pd.isna(row.get("salary_max")):
        salary = f"USD {int(row.get('salary_min') or 0):,}-USD {int(row.get('salary_max') or 0):,}"
    deal = "passed hard filters" if details["risk_penalty"] == 0 else "has dealbreaker risk"
    return (
        f"Rank {rank}: matched {', '.join(details['matched_skills']) or 'no explicit skills'}; "
        f"missing {', '.join(details['missing_skills']) or 'none from controlled dictionary'}; "
        f"location {row.get('location')} scored {details['location_fit']:.2f}; "
        f"salary {salary}; seniority {row.get('seniority')} scored {details['seniority_fit']:.2f}; "
        f"{deal}. Score reflects embedding match, skill overlap, title fit, salary/location fit, and feedback."
    )


def rank_jobs(
    candidates: pd.DataFrame,
    profile: UserProfile,
    top_n: int = 20,
    feedback_weights: dict | None = None,
    source_boost: dict[str, float] | None = None,
) -> pd.DataFrame:
    source_boost = source_boost or {}
    rows = []
    for _, row in candidates.iterrows():
        reason = hard_filter_reason(row, profile)
        if reason:
            continue
        score, details = score_job(row, profile, feedback_weights)
        score += source_boost.get(str(row.get("source", "")).lower(), 0)
        enriched = row.to_dict()
        enriched.update(details)
        enriched["final_score"] = score
        enriched["dealbreaker_status"] = "passed"
        rows.append(enriched)

    ranked = pd.DataFrame(rows)
    if ranked.empty:
        return ranked
    ranked = ranked.sort_values("final_score", ascending=False).reset_index(drop=True)

    company_counts = defaultdict(int)
    diversified = []
    for _, row in ranked.iterrows():
        company = row.get("company")
        penalty = max(company_counts[company] - 1, 0) * 0.05
        row = row.copy()
        row["final_score"] = row["final_score"] - penalty
        diversified.append(row)
        company_counts[company] += 1

    out = pd.DataFrame(diversified).sort_values("final_score", ascending=False).head(top_n).reset_index(drop=True)
    out["rank"] = range(1, len(out) + 1)
    out["explanation"] = [explain_job(row, row.to_dict(), int(row["rank"])) for _, row in out.iterrows()]
    return out
