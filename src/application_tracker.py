from __future__ import annotations

from pathlib import Path

import pandas as pd

from .utils import DATA_DIR, now_iso

APPLICATIONS_PATH = DATA_DIR / "applications.csv"
APPLICATION_COLUMNS = [
    "job_id",
    "company",
    "title",
    "status",
    "apply_url",
    "fit_score",
    "created_at",
    "updated_at",
    "notes",
]


STATUS_TRANSLATIONS = {
    "\u6750\u6599\u5df2\u751f\u6210": "Materials Ready",
    "\u51c6\u5907\u6295\u9012": "Ready to Apply",
    "\u5df2\u6295\u9012": "Applied",
    "\u9762\u8bd5": "Interview",
    "\u62d2\u7edd": "Rejected",
    "\u653e\u5f03": "Withdrawn",
}


def load_applications(path: Path = APPLICATIONS_PATH) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame(columns=APPLICATION_COLUMNS)
    frame = pd.read_csv(path).fillna("")
    for column in APPLICATION_COLUMNS:
        if column not in frame:
            frame[column] = ""
    frame["status"] = frame["status"].replace(STATUS_TRANSLATIONS)
    return frame[APPLICATION_COLUMNS]


def upsert_application(package: dict, status: str = "Materials Ready", notes: str = "", path: Path = APPLICATIONS_PATH) -> pd.DataFrame:
    frame = load_applications(path)
    job_id = str(package.get("job_id", "manual-job"))
    timestamp = now_iso()
    row = {
        "job_id": job_id,
        "company": package.get("company", ""),
        "title": package.get("title", ""),
        "status": status,
        "apply_url": package.get("apply_url", ""),
        "fit_score": package.get("fit_score", ""),
        "created_at": timestamp,
        "updated_at": timestamp,
        "notes": notes,
    }
    mask = frame["job_id"].astype(str) == job_id
    if mask.any():
        row["created_at"] = frame.loc[mask, "created_at"].iloc[0] or timestamp
        frame.loc[mask, APPLICATION_COLUMNS] = [row[column] for column in APPLICATION_COLUMNS]
    else:
        frame = pd.concat([frame, pd.DataFrame([row])], ignore_index=True)
    path.parent.mkdir(exist_ok=True)
    frame.to_csv(path, index=False)
    return frame


def update_application_status(job_id: str, status: str, notes: str = "", path: Path = APPLICATIONS_PATH) -> pd.DataFrame:
    frame = load_applications(path)
    mask = frame["job_id"].astype(str) == str(job_id)
    if mask.any():
        frame.loc[mask, "status"] = status
        frame.loc[mask, "updated_at"] = now_iso()
        if notes:
            frame.loc[mask, "notes"] = notes
        frame.to_csv(path, index=False)
    return frame
