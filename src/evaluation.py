from __future__ import annotations

import pandas as pd

from .ranking import rank_jobs
from .retrieval import retrieve_candidates
from .skill_extractor import UserProfile


PERSONAS = {
    "Aisha": UserProfile(
        resume_text="Data Analyst with 3 years using Python SQL pandas scikit-learn and basic PyTorch. Built dashboards in Excel and Tableau.",
        target_roles=["ML Engineer", "Applied Scientist", "Data Scientist"],
        preferred_locations=["Remote", "San Francisco", "Bay Area"],
        minimum_salary=140000,
        dealbreakers=["no Senior/Staff titles", "no defense/military", "no 5+ years ML experience"],
        years_experience=3,
        extracted_skills=["Python", "SQL", "scikit-learn", "PyTorch", "machine learning", "Tableau", "Excel"],
    ),
    "Marcus": UserProfile(
        resume_text="Recent MSBA graduate with analytics internships using Python R SQL Tableau PySpark and basic NLP.",
        target_roles=["Data Analyst", "BI Analyst", "Junior Data Scientist", "Analytics Engineer"],
        preferred_locations=["US", "Remote"],
        minimum_salary=80000,
        dealbreakers=["no 3+ years experience", "no unpaid or contract-only roles", "no contract"],
        preferred_industries=["tech", "healthcare"],
        years_experience=1,
        extracted_skills=["Python", "R", "SQL", "Tableau", "PySpark", "NLP"],
    ),
    "Priya": UserProfile(
        resume_text="Senior Software Engineer with 7 years in fintech building Java Python Kubernetes microservices Kafka Spark TensorFlow and AWS systems.",
        target_roles=["ML Platform Engineer", "MLOps Engineer", "Senior ML Engineer"],
        preferred_locations=["New York", "Remote"],
        minimum_salary=200000,
        dealbreakers=["no Junior titles", "no companies with fewer than 100 employees", "US only"],
        years_experience=7,
        extracted_skills=["Java", "Python", "Kubernetes", "Kafka", "Spark", "TensorFlow", "AWS", "Docker"],
    ),
    "Kenji": UserProfile(
        resume_text="MS Computer Science student on OPT with Python C++ deep learning PyTorch NLP computer vision and published research.",
        target_roles=["Research Scientist", "ML Engineer", "Applied Scientist", "AI Engineer"],
        preferred_locations=["US", "Remote"],
        minimum_salary=120000,
        dealbreakers=["no contract/temp roles", "no companies that do not sponsor", "no contract"],
        visa_requirement=True,
        years_experience=1,
        extracted_skills=["Python", "C++", "PyTorch", "NLP", "machine learning"],
    ),
}


def evaluate_persona(jobs: pd.DataFrame, persona_name: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    profile = PERSONAS[persona_name]
    candidates = retrieve_candidates(jobs, profile, top_k=min(100, len(jobs)))
    ranked = rank_jobs(candidates, profile, top_n=10)
    checks = []
    titles = " ".join(ranked["title"].fillna("").tolist()).lower() if not ranked.empty else ""
    companies = " ".join(ranked["company"].fillna("").tolist()).lower() if not ranked.empty else ""
    descriptions = " ".join(ranked["description"].fillna("").tolist()).lower() if not ranked.empty else ""

    if persona_name == "Aisha":
        checks = [
            ("No Senior/Staff roles", not any(x in titles for x in ["senior", "staff", "principal"])),
            ("No defense companies", "defense" not in companies + descriptions),
            ("ML-related results", any(x in titles + descriptions for x in ["ml", "machine learning", "scientist", "ai"])),
        ]
    elif persona_name == "Marcus":
        checks = [
            ("No 3+ year requirements", "3+ years" not in descriptions and "5+ years" not in descriptions),
            ("No contract-only roles", "contract" not in ranked["employment_type"].fillna("").str.lower().to_string()),
            ("Analytics-oriented results", any(x in titles for x in ["analyst", "analytics", "data scientist"])),
        ]
    elif persona_name == "Priya":
        checks = [
            ("No Junior roles", "junior" not in titles),
            ("No tiny startups", "TinySeed".lower() not in companies),
            ("Infrastructure skills present", any(x in descriptions for x in ["kafka", "spark", "kubernetes"])),
        ]
    elif persona_name == "Kenji":
        checks = [
            ("No contract/temp roles", not any(x in ranked["employment_type"].fillna("").str.lower().to_string() for x in ["contract", "temporary"])),
            ("Favors sponsors", ranked["company"].isin(["Stripe", "Airbnb", "DoorDash", "Databricks", "Scale AI", "Vector Labs", "SearchLabs", "RoboticsAI", "BrightBank", "FinGrid"]).mean() >= 0.5 if not ranked.empty else False),
            ("Research or ML roles", any(x in titles for x in ["research", "ml", "ai", "applied scientist"])),
        ]
    return ranked, pd.DataFrame(checks, columns=["check", "passed"])
