from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
JOBS_CLEAN_PATH = DATA_DIR / "jobs_clean.csv"
GREENHOUSE_JOBS_PATH = DATA_DIR / "greenhouse_jobs.csv"
KAGGLE_JOBS_PATH = DATA_DIR / "kaggle_jobs.csv"
FEEDBACK_PATH = DATA_DIR / "feedback.csv"

SCHEMA = [
    "job_id",
    "source",
    "company",
    "company_token",
    "title",
    "location",
    "department",
    "description",
    "salary_min",
    "salary_max",
    "employment_type",
    "seniority",
    "skills",
    "apply_url",
    "link_status",
    "updated_at",
    "ingested_at",
    "job_hash",
]

SKILL_DICTIONARY = [
    "Python",
    "SQL",
    "R",
    "Tableau",
    "Power BI",
    "Excel",
    "PySpark",
    "Spark",
    "Kafka",
    "AWS",
    "GCP",
    "Azure",
    "scikit-learn",
    "PyTorch",
    "TensorFlow",
    "NLP",
    "LLM",
    "machine learning",
    "data pipeline",
    "ETL",
    "dbt",
    "Looker",
    "Kubernetes",
    "Docker",
    "Java",
    "C++",
    "statistics",
    "A/B testing",
    "forecasting",
]

KNOWN_SPONSORS = {
    "Stripe",
    "Airbnb",
    "DoorDash",
    "Databricks",
    "Scale AI",
    "Vector Labs",
    "SearchLabs",
    "RoboticsAI",
    "BrightBank",
    "FinGrid",
}

LARGE_COMPANIES = KNOWN_SPONSORS | {
    "CloudWorks",
    "MegaRetail",
    "OpenCloud",
    "HealthBridge",
    "Acme Health",
    "Northstar Bio",
}


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def ensure_dirs() -> None:
    DATA_DIR.mkdir(exist_ok=True)
    RAW_DIR.mkdir(exist_ok=True)


def clean_text(value: object) -> str:
    text = "" if pd.isna(value) else str(value)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def normalize_pipe_list(values: Iterable[str] | str | None) -> str:
    if values is None:
        return ""
    if isinstance(values, str):
        parts = re.split(r"[|,;]", values)
    else:
        parts = list(values)
    cleaned = []
    for item in parts:
        item = clean_text(item)
        if item and item.lower() not in {x.lower() for x in cleaned}:
            cleaned.append(item)
    return "|".join(cleaned)


def split_pipe(value: object) -> list[str]:
    if pd.isna(value) or not str(value).strip():
        return []
    return [part.strip() for part in str(value).split("|") if part.strip()]


def make_job_hash(company: str, title: str, location: str, apply_url: str, source: str = "", company_token: str = "") -> str:
    key = "|".join(
        [
            clean_text(source).lower(),
            clean_text(company_token).lower(),
            clean_text(company).lower(),
            clean_text(title).lower(),
            clean_text(location).lower(),
            clean_text(apply_url).lower(),
        ]
    )
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]


def is_valid_url(url: object) -> bool:
    if pd.isna(url):
        return False
    return isinstance(url, str) and url.strip().startswith(("http://", "https://"))


def coerce_schema(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=SCHEMA)
    for col in SCHEMA:
        if col not in df.columns:
            df[col] = None
    df["source"] = df["source"].replace({"greenhouse": "greenhouse_live"})
    df["company_token"] = df["company_token"].fillna("").astype(str)
    df["link_status"] = df.apply(
        lambda row: row["link_status"]
        if clean_text(row.get("link_status"))
        else ("live_apply_url" if str(row.get("source")).lower() == "greenhouse_live" and is_valid_url(row.get("apply_url")) else "offline_only"),
        axis=1,
    )
    return df[SCHEMA].copy()


def save_jobs(df: pd.DataFrame, path: Path = JOBS_CLEAN_PATH) -> None:
    ensure_dirs()
    coerce_schema(df).to_csv(path, index=False)


def load_jobs(path: Path = JOBS_CLEAN_PATH) -> pd.DataFrame:
    if path.exists():
        return coerce_schema(pd.read_csv(path))
    sample = DATA_DIR / "jobs_offline_sample.csv"
    return coerce_schema(pd.read_csv(sample))
