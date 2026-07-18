from __future__ import annotations

from dataclasses import dataclass, field

from .clean_jobs import extract_skills
from .utils import normalize_pipe_list


@dataclass
class UserProfile:
    resume_text: str = ""
    target_roles: list[str] = field(default_factory=list)
    preferred_locations: list[str] = field(default_factory=list)
    minimum_salary: float = 0
    dealbreakers: list[str] = field(default_factory=list)
    visa_requirement: bool = False
    preferred_industries: list[str] = field(default_factory=list)
    excluded_industries: list[str] = field(default_factory=list)
    years_experience: float = 0
    strict_location: bool = False
    extracted_skills: list[str] = field(default_factory=list)


def profile_from_inputs(
    resume_text: str,
    target_roles: str,
    preferred_locations: str,
    minimum_salary: float,
    dealbreakers: list[str],
    visa_requirement: bool,
    preferred_industries: str,
    excluded_industries: str,
    years_experience: float,
    strict_location: bool,
    manual_skills: str = "",
) -> UserProfile:
    skills = extract_skills(f"{resume_text} {manual_skills}")
    return UserProfile(
        resume_text=resume_text,
        target_roles=[x.strip() for x in target_roles.split(",") if x.strip()],
        preferred_locations=[x.strip() for x in preferred_locations.split(",") if x.strip()],
        minimum_salary=minimum_salary,
        dealbreakers=dealbreakers,
        visa_requirement=visa_requirement,
        preferred_industries=[x.strip() for x in preferred_industries.split(",") if x.strip()],
        excluded_industries=[x.strip() for x in excluded_industries.split(",") if x.strip()],
        years_experience=years_experience,
        strict_location=strict_location,
        extracted_skills=skills,
    )


def profile_to_text(profile: UserProfile) -> str:
    parts = [
        "Target roles: " + normalize_pipe_list(profile.target_roles),
        "Skills: " + normalize_pipe_list(profile.extracted_skills),
        "Locations: " + normalize_pipe_list(profile.preferred_locations),
        "Industries: " + normalize_pipe_list(profile.preferred_industries),
        "Experience years: " + str(profile.years_experience),
        profile.resume_text,
    ]
    return "\n".join([p for p in parts if p.strip()])
