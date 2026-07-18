from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import urlparse

import pandas as pd
import requests
from bs4 import BeautifulSoup

from .clean_jobs import clean_jobs
from .utils import DATA_DIR, GREENHOUSE_JOBS_PATH, RAW_DIR, ensure_dirs, now_iso

GREENHOUSE_URL = "https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs?content=true"
COMPANY_TOKEN_COLUMNS = ["company_display", "board_token", "input_type", "original_input", "added_at"]


def html_to_text(html: str) -> str:
    return BeautifulSoup(html or "", "html.parser").get_text(" ", strip=True)


def parse_greenhouse_input(raw_input: str) -> list[dict]:
    rows = []
    for raw_line in (raw_input or "").splitlines():
        original = raw_line.strip()
        if not original:
            continue
        input_type = "token"
        token_source = original
        if "boards.greenhouse.io/" in original:
            parsed = urlparse(original if "://" in original else f"https://{original}")
            token_source = parsed.path.strip("/").split("/")[0]
            input_type = "url"
        elif original.startswith(("http://", "https://")):
            parsed = urlparse(original)
            token_source = parsed.path.strip("/").split("/")[0] or parsed.netloc.split(".")[0]
            input_type = "url"
        else:
            input_type = "company_name" if re.search(r"[\s\W]", original) else "token"
        board_token = re.sub(r"[^a-z0-9_-]", "", token_source.lower())
        if not board_token:
            continue
        rows.append(
            {
                "company_display": original if input_type == "company_name" else board_token.replace("-", " ").title(),
                "board_token": board_token,
                "input_type": input_type,
                "original_input": original,
            }
        )
    return rows


def load_company_tokens(company_tokens_path: Path | str = DATA_DIR / "company_tokens.csv") -> pd.DataFrame:
    path = Path(company_tokens_path)
    if not path.exists():
        return pd.DataFrame(columns=COMPANY_TOKEN_COLUMNS)
    tokens = pd.read_csv(path)
    if "company_display" not in tokens.columns and "company" in tokens.columns:
        tokens["company_display"] = tokens["company"]
    if "board_token" not in tokens.columns:
        tokens["board_token"] = ""
    if "input_type" not in tokens.columns:
        tokens["input_type"] = "seed"
    if "original_input" not in tokens.columns:
        tokens["original_input"] = tokens["board_token"]
    if "added_at" not in tokens.columns:
        tokens["added_at"] = ""
    tokens["board_token"] = tokens["board_token"].fillna("").astype(str).str.strip().str.lower()
    tokens = tokens[tokens["board_token"] != ""].drop_duplicates("board_token")
    return tokens[COMPANY_TOKEN_COLUMNS].reset_index(drop=True)


def save_company_tokens(new_rows: list[dict], company_tokens_path: Path | str = DATA_DIR / "company_tokens.csv") -> tuple[pd.DataFrame, int]:
    ensure_dirs()
    existing = load_company_tokens(company_tokens_path)
    if not new_rows:
        existing.to_csv(company_tokens_path, index=False)
        return existing, 0
    incoming = pd.DataFrame(new_rows)
    incoming["added_at"] = now_iso()
    for col in COMPANY_TOKEN_COLUMNS:
        if col not in incoming.columns:
            incoming[col] = ""
    incoming = incoming[COMPANY_TOKEN_COLUMNS]
    before = set(existing["board_token"].tolist())
    combined = pd.concat([existing, incoming], ignore_index=True)
    combined["board_token"] = combined["board_token"].fillna("").astype(str).str.strip().str.lower()
    combined = combined[combined["board_token"] != ""].drop_duplicates("board_token", keep="first").reset_index(drop=True)
    added = len(set(combined["board_token"].tolist()) - before)
    combined.to_csv(company_tokens_path, index=False)
    return combined, added


def _fetch_board(company: str, board_token: str, timeout: int, max_jobs_per_board: int) -> tuple[list[dict], str | None]:
    url = GREENHOUSE_URL.format(board_token=board_token)
    try:
        resp = requests.get(url, headers={"User-Agent": "JobPilot/1.0"}, timeout=(3, timeout))
        if resp.status_code != 200:
            return [], f"{company} ({board_token}): HTTP {resp.status_code}"
        payload = resp.json()
        (RAW_DIR / f"greenhouse_{board_token}.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
        rows = []
        for job in payload.get("jobs", [])[:max_jobs_per_board]:
            offices = job.get("offices") or []
            departments = job.get("departments") or []
            rows.append(
                {
                    "job_id": f"greenhouse-{board_token}-{job.get('id')}",
                    "source": "greenhouse_live",
                    "company": company,
                    "company_token": board_token,
                    "title": job.get("title", ""),
                    "location": ", ".join([o.get("name", "") for o in offices]) or "Unknown",
                    "department": ", ".join([d.get("name", "") for d in departments]),
                    "description": html_to_text(job.get("content", "")),
                    "salary_min": None,
                    "salary_max": None,
                    "employment_type": "",
                    "seniority": "",
                    "skills": "",
                    "apply_url": job.get("absolute_url", ""),
                    "link_status": "live_apply_url" if str(job.get("absolute_url", "")).startswith(("http://", "https://")) else "missing_url",
                    "updated_at": job.get("updated_at", ""),
                    "ingested_at": now_iso(),
                }
            )
        return rows, None
    except Exception as exc:
        return [], f"{company} ({board_token}): {exc}"


def ingest_greenhouse(
    company_tokens_path: Path | str = DATA_DIR / "company_tokens.csv",
    timeout: int = 5,
    max_workers: int = 8,
    max_jobs_per_board: int = 50,
) -> tuple[pd.DataFrame, list[str]]:
    ensure_dirs()
    tokens = load_company_tokens(company_tokens_path)
    rows: list[dict] = []
    errors: list[str] = []

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = []
        for _, token_row in tokens.iterrows():
            company = str(token_row["company_display"]).strip()
            board_token = str(token_row["board_token"]).strip()
            futures.append(executor.submit(_fetch_board, company, board_token, timeout, max_jobs_per_board))

        for future in as_completed(futures):
            board_rows, error = future.result()
            rows.extend(board_rows)
            if error:
                errors.append(error)

    cleaned = clean_jobs(pd.DataFrame(rows)) if rows else pd.DataFrame()
    if not cleaned.empty:
        cleaned.to_csv(GREENHOUSE_JOBS_PATH, index=False)
    return cleaned, errors


def greenhouse_summary(jobs: pd.DataFrame, errors: list[str], attempted: int) -> dict:
    successful = int(jobs["company"].nunique()) if not jobs.empty and "company" in jobs else 0
    latest_updated = ""
    if not jobs.empty and "updated_at" in jobs:
        latest_updated = str(jobs["updated_at"].dropna().max() or "")
    return {
        "companies_attempted": attempted,
        "companies_successful": successful,
        "jobs_fetched": len(jobs),
        "failed_tokens": len(errors),
        "latest_updated_at": latest_updated,
    }
