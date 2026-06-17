"""Data models used by the job application agent."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any


def _require_text(data: dict[str, Any], key: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Missing required text field: {key}")
    return value.strip()


def _as_text_list(value: Any, field_name: str) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValueError(f"{field_name} must be a list of strings")
    return [str(item).strip() for item in value if str(item).strip()]


@dataclass(frozen=True)
class CandidateProfile:
    name: str
    email: str
    phone: str
    location: str
    resume_path: str
    skills: list[str]
    experience_years: float = 0
    headline: str = ""
    summary: str = ""
    target_roles: list[str] = field(default_factory=list)
    links: dict[str, str] = field(default_factory=dict)
    answers: dict[str, str] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CandidateProfile":
        return cls(
            name=_require_text(data, "name"),
            email=_require_text(data, "email"),
            phone=_require_text(data, "phone"),
            location=_require_text(data, "location"),
            resume_path=_require_text(data, "resume_path"),
            skills=_as_text_list(data.get("skills"), "skills"),
            experience_years=float(data.get("experience_years", 0)),
            headline=str(data.get("headline", "")).strip(),
            summary=str(data.get("summary", "")).strip(),
            target_roles=_as_text_list(data.get("target_roles"), "target_roles"),
            links={str(k): str(v) for k, v in dict(data.get("links", {})).items()},
            answers={str(k): str(v) for k, v in dict(data.get("answers", {})).items()},
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class JobOpportunity:
    id: str
    title: str
    company: str
    portal: str
    url: str
    location: str
    description: str
    requirements: list[str] = field(default_factory=list)
    questions: list[str] = field(default_factory=list)
    easy_apply: bool = False

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "JobOpportunity":
        return cls(
            id=_require_text(data, "id"),
            title=_require_text(data, "title"),
            company=_require_text(data, "company"),
            portal=str(data.get("portal", "draft")).strip().lower() or "draft",
            url=_require_text(data, "url"),
            location=str(data.get("location", "")).strip(),
            description=str(data.get("description", "")).strip(),
            requirements=_as_text_list(data.get("requirements"), "requirements"),
            questions=_as_text_list(data.get("questions"), "questions"),
            easy_apply=bool(data.get("easy_apply", False)),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ApplicationDraft:
    job: JobOpportunity
    match_score: float
    matched_keywords: list[str]
    missing_keywords: list[str]
    cover_letter: str
    answers: dict[str, str]
    status: str = "drafted"
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["match_score"] = round(self.match_score, 3)
        return data
