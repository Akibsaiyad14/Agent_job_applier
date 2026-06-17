"""Automatic job target generation from an inferred profile."""

from __future__ import annotations

import re
from dataclasses import dataclass

from src.models import CandidateProfile, JobOpportunity


@dataclass(frozen=True)
class PortalTarget:
    key: str
    label: str
    search_url: str


PORTAL_TARGETS = [
    PortalTarget("linkedin", "LinkedIn Jobs", "https://www.linkedin.com/jobs/search/?keywords={query}"),
    PortalTarget("naukri", "Naukri", "https://www.naukri.com/{slug}-jobs"),
    PortalTarget("indeed", "Indeed", "https://in.indeed.com/jobs?q={query}"),
    PortalTarget("foundit", "Foundit", "https://www.foundit.in/srp/results?query={query}"),
    PortalTarget("wellfound", "Wellfound", "https://wellfound.com/jobs?query={query}"),
    PortalTarget("instahyre", "Instahyre", "https://www.instahyre.com/search-jobs/?q={query}"),
]


ROLE_REQUIREMENTS = {
    "python": ["Python", "RESTful API Design", "PostgreSQL", "Git"],
    "backend": ["Python", "FastAPI", "Django REST Framework", "PostgreSQL", "Redis", "Celery"],
    "django": ["Python", "Django", "Django REST Framework", "PostgreSQL", "JWT Authentication"],
    "fastapi": ["Python", "FastAPI", "RESTful API Design", "Async Processing", "PostgreSQL"],
    "ai": ["Python", "Machine Learning", "Pandas", "NumPy", "TensorFlow"],
    "machine": ["Python", "Machine Learning", "Anomaly Detection", "Pandas", "NumPy"],
    "vision": ["Python", "Computer Vision", "OpenCV", "YOLO", "Deep Learning"],
    "analytics": ["Python", "Pandas", "SQL", "Time-Series Analysis", "PostgreSQL"],
}


DEFAULT_QUESTIONS = [
    "Tell us about yourself.",
    "When can you start?",
    "What is your expected salary?",
    "Are you authorized to work in this location?",
]


def generate_jobs_from_profile(profile: CandidateProfile, max_jobs: int = 18) -> list[JobOpportunity]:
    roles = profile.target_roles or infer_roles_from_skills(profile.skills)
    jobs: list[JobOpportunity] = []

    for role in roles:
        requirements = requirements_for_role(role, profile.skills)
        for portal in PORTAL_TARGETS:
            if len(jobs) >= max_jobs:
                return jobs
            query = quote_query(role)
            jobs.append(
                JobOpportunity(
                    id=f"{portal.key}-{slugify(role)}-{len(jobs) + 1:03d}",
                    title=role,
                    company=f"{portal.label} matched jobs",
                    portal=portal.key,
                    url=portal.search_url.format(query=query, slug=query.replace("+", "-")),
                    location=profile.location,
                    description=(
                        f"Auto-generated application packet for {role} opportunities on {portal.label}. "
                        f"Use this packet to apply to matching job posts from the portal search results."
                    ),
                    requirements=requirements,
                    questions=DEFAULT_QUESTIONS,
                    easy_apply=True,
                )
            )
    return jobs


def infer_roles_from_skills(skills: list[str]) -> list[str]:
    text = " ".join(skills).lower()
    roles: list[str] = []
    if "python" in text:
        roles.extend(["Python Developer", "Backend Developer"])
    if "django" in text:
        roles.append("Django Developer")
    if "fastapi" in text:
        roles.append("FastAPI Developer")
    if "machine learning" in text or "tensorflow" in text:
        roles.append("AI/ML Engineer")
    if "opencv" in text or "yolo" in text or "computer vision" in text:
        roles.append("Computer Vision Engineer")
    return list(dict.fromkeys(roles)) or ["Software Engineer"]


def requirements_for_role(role: str, skills: list[str]) -> list[str]:
    lowered = role.lower()
    requirements: list[str] = []
    for keyword, values in ROLE_REQUIREMENTS.items():
        if keyword in lowered:
            requirements.extend(values)

    if not requirements:
        requirements = skills[:6] or ["Software Engineering"]

    boosted = [skill for skill in skills if any(overlaps(skill, req) for req in requirements)]
    return list(dict.fromkeys(boosted + requirements))[:8]


def overlaps(left: str, right: str) -> bool:
    left_terms = set(re.findall(r"[a-z0-9+#.-]+", left.lower()))
    right_terms = set(re.findall(r"[a-z0-9+#.-]+", right.lower()))
    return bool(left_terms & right_terms) or left.lower() in right.lower() or right.lower() in left.lower()


def slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


def quote_query(value: str) -> str:
    return "+".join(part for part in re.findall(r"[a-zA-Z0-9+#.]+", value) if part)
