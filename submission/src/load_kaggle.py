from __future__ import annotations

from pathlib import Path

import pandas as pd

from .clean_jobs import clean_jobs
from .utils import DATA_DIR, KAGGLE_JOBS_PATH, is_valid_url


URL_COLUMNS = ["job_link", "job_url", "apply_link", "application_url", "url", "posting_url", "job_posting_url", "Job URL"]


def load_kaggle_or_fallback(path: str | Path | None = None) -> pd.DataFrame:
    source_path = Path(path) if path else KAGGLE_JOBS_PATH
    if source_path.exists():
        raw = pd.read_csv(source_path)
        mapping = {
            "Company": "company",
            "company_name": "company",
            "Title": "title",
            "job_title": "title",
            "Location": "location",
            "Job Description": "description",
            "description": "description",
            "Salary Estimate": "salary_text",
            "salary": "salary_text",
        }
        raw = raw.rename(columns={k: v for k, v in mapping.items() if k in raw.columns})
        for url_col in URL_COLUMNS:
            if url_col in raw.columns:
                raw["apply_url"] = raw[url_col]
                break
        if "apply_url" not in raw.columns:
            raw["apply_url"] = None
        raw["link_status"] = raw["apply_url"].map(lambda url: "valid" if is_valid_url(url) else "offline_only")
        raw["source"] = "kaggle"
        return clean_jobs(raw)

    sample = DATA_DIR / "jobs_offline_sample.csv"
    raw = pd.read_csv(sample)
    raw["source"] = "kaggle"
    raw["apply_url"] = None
    raw["link_status"] = "offline_only"
    return clean_jobs(raw)
