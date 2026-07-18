from __future__ import annotations

from .utils import clean_text


def generate_tailored_resume(original_resume: str, job: dict) -> str:
    matched = job.get("matched_skills", [])
    missing = job.get("missing_skills", [])
    title = job.get("title", "selected role")
    company = job.get("company", "the company")
    summary = (
        f"Targeted Summary\n"
        f"Candidate targeting {title} at {company}. Emphasize verified experience with "
        f"{', '.join(matched) if matched else 'the skills already present in the resume'}."
    )
    skills = f"Relevant Skills\n{', '.join(matched) if matched else 'Add verified relevant skills from your background.'}"
    gap_note = f"Skills to review or develop for this job\n{', '.join(missing) if missing else 'No major controlled-dictionary gaps found.'}"
    body = clean_text(original_resume)
    return (
        f"{summary}\n\n{skills}\n\nExperience Reordered for Fit\n{body}\n\n{gap_note}\n\n"
        "Generated resume should be reviewed before submission."
    )
