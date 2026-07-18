from __future__ import annotations

import re
from typing import Optional

import pandas as pd

from .utils import SCHEMA, SKILL_DICTIONARY, clean_text, coerce_schema, is_valid_url, make_job_hash, normalize_pipe_list, now_iso


SENIORITY_PATTERNS = [
    ("principal", r"\bprincipal\b"),
    ("staff", r"\bstaff\b"),
    ("senior", r"\bsenior|sr\.\b|\bsr\b"),
    ("manager", r"\bmanager|lead\b"),
    ("junior", r"\bjunior|jr\.\b|\bjr\b"),
    ("entry", r"\bentry|new grad|graduate|intern\b"),
    ("associate", r"\bassociate\b"),
]

EMPLOYMENT_PATTERNS = [
    ("internship", r"\bintern(ship)?\b"),
    ("contract", r"\bcontract(or)?\b"),
    ("temporary", r"\btemporary|temp\b"),
    ("full-time", r"\bfull[- ]?time\b"),
]


def extract_skills(text: str) -> list[str]:
    haystack = clean_text(text).lower()
    found = []
    for skill in SKILL_DICTIONARY:
        pattern = re.escape(skill.lower()).replace(r"\ ", r"\s+")
        if re.search(rf"(?<![a-z0-9+#]){pattern}(?![a-z0-9+#])", haystack):
            found.append(skill)
    return found


def extract_seniority(title: str, description: str) -> str:
    text = f"{title} {description}".lower()
    for label, pattern in SENIORITY_PATTERNS:
        if re.search(pattern, text):
            return label
    years = max([int(x) for x in re.findall(r"(\d+)\+?\s+years?", text)] or [0])
    if years >= 6:
        return "senior"
    if years >= 3:
        return "mid"
    return "unknown"


def extract_employment_type(title: str, description: str) -> str:
    text = f"{title} {description}".lower()
    for label, pattern in EMPLOYMENT_PATTERNS:
        if re.search(pattern, text):
            return label
    return "unknown"


def parse_salary(value: object) -> tuple[Optional[float], Optional[float]]:
    text = clean_text(value)
    if not text:
        return None, None
    nums = []
    salary_patterns = [
        r"\$\s*(\d{2,3})(?:,\d{3})?\s*[kK]\b",
        r"\$\s*(\d{2,3}),(\d{3})",
        r"\b(\d{2,3})\s*[kK]\s*(?:-|to|–)\s*(\d{2,3})\s*[kK]\b",
    ]
    for raw in re.findall(salary_patterns[0], text):
        nums.append(float(raw) * 1000)
    for major, minor in re.findall(salary_patterns[1], text):
        nums.append(float(f"{major}{minor}"))
    for low, high in re.findall(salary_patterns[2], text):
        nums.extend([float(low) * 1000, float(high) * 1000])
    nums = [n for n in nums if 30000 <= n <= 600000]
    if not nums:
        return None, None
    return min(nums), max(nums)


def clean_jobs(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    for col in ["company", "title", "location", "department", "description", "apply_url"]:
        if col not in df.columns:
            df[col] = ""
        df[col] = df[col].map(clean_text)

    if "job_id" not in df.columns:
        df["job_id"] = [f"job-{i:05d}" for i in range(len(df))]
    if "source" not in df.columns:
        df["source"] = "offline"
    if "company_token" not in df.columns:
        df["company_token"] = ""
    if "updated_at" not in df.columns:
        df["updated_at"] = ""
    if "ingested_at" not in df.columns:
        df["ingested_at"] = now_iso()

    if "salary_min" not in df.columns:
        df["salary_min"] = None
    if "salary_max" not in df.columns:
        df["salary_max"] = None

    for idx, row in df.iterrows():
        desc = clean_text(row.get("description"))
        title = clean_text(row.get("title"))
        if pd.isna(row.get("salary_min")) and pd.isna(row.get("salary_max")):
            smin, smax = parse_salary(desc)
            df.at[idx, "salary_min"] = smin
            df.at[idx, "salary_max"] = smax
        df.at[idx, "seniority"] = row.get("seniority") if clean_text(row.get("seniority")) else extract_seniority(title, desc)
        df.at[idx, "employment_type"] = row.get("employment_type") if clean_text(row.get("employment_type")) else extract_employment_type(title, desc)
        existing_skills = clean_text(row.get("skills"))
        df.at[idx, "skills"] = normalize_pipe_list(existing_skills or extract_skills(f"{title} {desc}"))
        df.at[idx, "link_status"] = clean_text(row.get("link_status")) or ("valid" if is_valid_url(row.get("apply_url")) else "offline_only")
        df.at[idx, "job_hash"] = make_job_hash(
            row.get("company", ""),
            title,
            row.get("location", ""),
            row.get("apply_url", ""),
            row.get("source", ""),
            row.get("company_token", ""),
        )

    return coerce_schema(df)
