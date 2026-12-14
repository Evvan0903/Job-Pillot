from __future__ import annotations

from difflib import SequenceMatcher

import pandas as pd

from .utils import make_job_hash


def deduplicate_jobs(df: pd.DataFrame, fuzzy_threshold: float = 0.94, fuzzy_limit: int = 600) -> tuple[pd.DataFrame, dict]:
    before = len(df)
    data = df.copy()
    data["job_hash"] = data.apply(
        lambda r: r.get("job_hash")
        or make_job_hash(
            r.get("company", ""),
            r.get("title", ""),
            r.get("location", ""),
            r.get("apply_url", ""),
            r.get("source", ""),
            r.get("company_token", ""),
        ),
        axis=1,
    )
    # Stable board-qualified IDs survive hash changes. Distinct IDs are separate openings.
    ids = data.get("job_id", pd.Series("", index=data.index)).fillna("").astype(str)
    stable = ids.str.fullmatch(r"greenhouse-.+-[0-9]+")
    identity = data["job_hash"].where(~stable, ids)
    data = data.loc[~identity.duplicated()].reset_index(drop=True)
    protected = set(ids[stable])

    if len(data) > fuzzy_limit:
        report = {"before": before, "after_exact": len(data), "after_fuzzy": len(data), "fuzzy_dropped": 0, "fuzzy_skipped": True}
        return data, report

    keep_indices = []
    seen_keys: list[str] = []
    fuzzy_dropped = 0
    for idx, row in data.iterrows():
        if row.get("job_id") in protected:
            keep_indices.append(idx)
            continue
        key = f"{row.get('company','')} {row.get('title','')} {row.get('location','')}".lower()
        if any(SequenceMatcher(None, key, old).ratio() >= fuzzy_threshold for old in seen_keys):
            fuzzy_dropped += 1
            continue
        seen_keys.append(key)
        keep_indices.append(idx)

    deduped = data.loc[keep_indices].reset_index(drop=True)
    report = {"before": before, "after_exact": len(data), "after_fuzzy": len(deduped), "fuzzy_dropped": fuzzy_dropped}
    return deduped, report
