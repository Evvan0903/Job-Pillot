from __future__ import annotations

from collections import Counter

import pandas as pd

from .ranking import _role_category
from .utils import split_pipe


def top_skills(jobs: pd.DataFrame, n: int = 15) -> pd.DataFrame:
    counts = Counter()
    for value in jobs["skills"].fillna(""):
        counts.update(split_pipe(value))
    return pd.DataFrame(counts.most_common(n), columns=["skill", "count"])


def top_locations(jobs: pd.DataFrame, n: int = 15) -> pd.DataFrame:
    return jobs["location"].fillna("Unknown").value_counts().head(n).rename_axis("location").reset_index(name="count")


def salary_distribution(jobs: pd.DataFrame) -> pd.DataFrame:
    data = jobs[["salary_min", "salary_max"]].copy()
    data["salary_mid"] = pd.to_numeric(data["salary_min"], errors="coerce").fillna(0) / 2 + pd.to_numeric(data["salary_max"], errors="coerce").fillna(0) / 2
    return data[data["salary_mid"] > 0]


def company_counts(jobs: pd.DataFrame) -> pd.DataFrame:
    return jobs["company"].fillna("Unknown").value_counts().rename_axis("company").reset_index(name="count")


def seniority_counts(jobs: pd.DataFrame) -> pd.DataFrame:
    return jobs["seniority"].fillna("unknown").value_counts().rename_axis("seniority").reset_index(name="count")


def role_category_counts(jobs: pd.DataFrame) -> pd.DataFrame:
    cats = jobs["title"].fillna("").map(_role_category)
    return cats.value_counts().rename_axis("role_category").reset_index(name="count")
