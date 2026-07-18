from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from datetime import date
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

from .utils import SKILL_DICTIONARY, clean_text, split_pipe


@dataclass
class ApplicationPackage:
    job_id: str
    company: str
    title: str
    apply_url: str
    fit_score: int
    matched_keywords: list[str]
    missing_keywords: list[str]
    tailored_resume: str
    cover_letter: str
    review_notes: str

    def to_dict(self) -> dict:
        return asdict(self)


def _unique(values: list[str]) -> list[str]:
    seen: set[str] = set()
    output: list[str] = []
    for value in values:
        normalized = clean_text(value)
        key = normalized.lower()
        if normalized and key not in seen:
            seen.add(key)
            output.append(normalized)
    return output


def _job_skills(job: dict) -> list[str]:
    supplied = job.get("missing_skills", []) or []
    matched = job.get("matched_skills", []) or []
    encoded = split_pipe(job.get("skills", ""))
    description = clean_text(job.get("description", "")).lower()
    detected = [skill for skill in SKILL_DICTIONARY if skill.lower() in description]
    return _unique(list(matched) + encoded + list(supplied) + detected)


def _resume_skills(resume: str) -> list[str]:
    lowered = (resume or "").lower()
    return [skill for skill in SKILL_DICTIONARY if skill.lower() in lowered]


def analyze_fit(original_resume: str, job: dict) -> tuple[int, list[str], list[str]]:
    resume_skills = _resume_skills(original_resume)
    required = _job_skills(job)
    resume_lookup = {item.lower() for item in resume_skills}
    matched = [item for item in required if item.lower() in resume_lookup]
    missing = [item for item in required if item.lower() not in resume_lookup]
    if required:
        keyword_score = len(matched) / len(required)
    else:
        keyword_score = 0.5
    ranking_score = float(job.get("final_score", 0) or 0)
    if ranking_score <= 1:
        fit = round(100 * (0.75 * keyword_score + 0.25 * max(0.0, ranking_score)))
    else:
        fit = round(100 * keyword_score)
    return max(1, min(99, fit)), matched, missing


def _candidate_name(resume: str, supplied_name: str = "") -> str:
    if clean_text(supplied_name):
        return clean_text(supplied_name)
    for raw_line in (resume or "").splitlines()[:5]:
        line = clean_text(raw_line)
        if 2 <= len(line.split()) <= 5 and not re.search(r"[@|\d]", line):
            return line
    return "Candidate Name"


def generate_tailored_resume(
    original_resume: str,
    job: dict,
    candidate_name: str = "",
    contact_line: str = "",
) -> str:
    """Create a truth-preserving ATS draft without inventing experience.

    The original resume remains the evidence layer. We only add a targeted header,
    a summary derived from verified keyword overlap, and a reordered skill block.
    """
    title = clean_text(job.get("title", "Selected Role")) or "Selected Role"
    company = clean_text(job.get("company", "Target Company")) or "Target Company"
    fit, matched, _ = analyze_fit(original_resume, job)
    name = _candidate_name(original_resume, candidate_name)
    verified = matched[:10]
    skill_phrase = ", ".join(verified[:6]) if verified else "transferable experience documented below"
    contact = clean_text(contact_line)
    original = (original_resume or "").strip()
    return "\n".join(
        part
        for part in [
            name.upper(),
            contact,
            f"TARGET ROLE: {title} | {company}",
            "",
            "PROFESSIONAL SUMMARY",
            (
                f"Candidate targeting the {title} role at {company}, with verified experience in "
                f"{skill_phrase}. This draft emphasizes evidence already present in the source resume "
                f"and is aligned to the role's highest-priority keywords. Estimated keyword fit: {fit}%."
            ),
            "",
            "CORE SKILLS",
            " | ".join(verified) if verified else "Review the source resume and add only verified job-relevant skills.",
            "",
            "EXPERIENCE, EDUCATION & PROJECT EVIDENCE",
            original,
        ]
        if part is not None
    ).strip()


def generate_cover_letter(
    original_resume: str,
    job: dict,
    candidate_name: str = "",
    contact_line: str = "",
) -> str:
    title = clean_text(job.get("title", "the role")) or "the role"
    company = clean_text(job.get("company", "your organization")) or "your organization"
    name = _candidate_name(original_resume, candidate_name)
    _, matched, _ = analyze_fit(original_resume, job)
    evidence = matched[:4]
    if evidence:
        evidence_sentence = (
            "My background includes hands-on work with "
            + ", ".join(evidence[:-1])
            + (f" and {evidence[-1]}" if len(evidence) > 1 else evidence[0])
            + ", all of which are documented in my resume."
        )
    else:
        evidence_sentence = "My attached resume outlines the transferable experience I would bring to this position."
    return f"""{name}
{clean_text(contact_line)}
{date.today().strftime('%B %d, %Y')}

Hiring Manager
{company}

Dear Hiring Manager,

I am writing to apply for the {title} position at {company}. {evidence_sentence}

I am especially interested in this opportunity because it would let me apply my analytical and problem-solving experience to the priorities described in the job posting. I would welcome the chance to discuss how my verified experience and project work can support the team.

Thank you for your time and consideration.

Sincerely,
{name}
""".strip()


def generate_application_package(
    original_resume: str,
    job: dict,
    candidate_name: str = "",
    contact_line: str = "",
) -> ApplicationPackage:
    fit, matched, missing = analyze_fit(original_resume, job)
    company = clean_text(job.get("company", "Target Company")) or "Target Company"
    title = clean_text(job.get("title", "Selected Role")) or "Selected Role"
    missing_text = ", ".join(missing[:12]) if missing else "No controlled-dictionary gaps detected."
    notes = f"""APPLICATION REVIEW

- Estimated keyword fit: {fit}%
- Verified matched keywords: {', '.join(matched) if matched else 'None detected automatically'}
- Requirements not found in the source resume: {missing_text}
- Confirm dates, metrics, contact details, work authorization, and every claim before submission.
- The draft intentionally does not add unsupported employers, titles, tools, certifications, or results.
- Final submission is completed on the employer's official page; JobPilot does not bypass login or consent steps.
""".strip()
    return ApplicationPackage(
        job_id=clean_text(job.get("job_id", "manual-job")) or "manual-job",
        company=company,
        title=title,
        apply_url=clean_text(job.get("apply_url", "")),
        fit_score=fit,
        matched_keywords=matched,
        missing_keywords=missing,
        tailored_resume=generate_tailored_resume(original_resume, job, candidate_name, contact_line),
        cover_letter=generate_cover_letter(original_resume, job, candidate_name, contact_line),
        review_notes=notes,
    )


def _safe_filename(value: str) -> str:
    normalized = re.sub(r"[^A-Za-z0-9._-]+", "_", value).strip("_")
    return normalized[:80] or "application"


def package_to_zip(package: ApplicationPackage) -> bytes:
    output = BytesIO()
    prefix = _safe_filename(f"{package.company}_{package.title}")
    job_details = (
        f"Company: {package.company}\nRole: {package.title}\n"
        f"Official apply URL: {package.apply_url or 'Not available'}\nFit: {package.fit_score}%\n"
    )
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        archive.writestr(f"{prefix}_resume.txt", package.tailored_resume)
        archive.writestr(f"{prefix}_cover_letter.txt", package.cover_letter)
        archive.writestr(f"{prefix}_review_checklist.md", package.review_notes)
        archive.writestr(f"{prefix}_job.txt", job_details)
    return output.getvalue()
