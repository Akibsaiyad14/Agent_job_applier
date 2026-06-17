"""Main job application agent."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from textwrap import dedent

from src.config import AgentConfig
from src.models import ApplicationDraft, CandidateProfile, JobOpportunity
from src.portals.base import ApplicationResult, PortalAdapter
from src.portals.draft_portal import DraftOnlyPortalAdapter
from src.storage import write_json


@dataclass(frozen=True)
class RunItem:
    job_id: str
    company: str
    title: str
    status: str
    message: str
    match_score: float
    artifacts: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class RunReport:
    processed: int
    drafted: int
    skipped: int
    submitted: int
    failed: int
    items: list[RunItem]
    report_path: str

    def to_dict(self) -> dict[str, object]:
        return {
            "processed": self.processed,
            "drafted": self.drafted,
            "skipped": self.skipped,
            "submitted": self.submitted,
            "failed": self.failed,
            "items": [
                {
                    "job_id": item.job_id,
                    "company": item.company,
                    "title": item.title,
                    "status": item.status,
                    "message": item.message,
                    "match_score": round(item.match_score, 3),
                    "artifacts": item.artifacts,
                }
                for item in self.items
            ],
            "report_path": self.report_path,
        }


class JobApplicationAgent:
    def __init__(
        self,
        profile: CandidateProfile,
        config: AgentConfig | None = None,
        adapters: list[PortalAdapter] | None = None,
    ) -> None:
        self.profile = profile
        self.config = config or AgentConfig.from_env()
        self._fallback_adapter = DraftOnlyPortalAdapter()
        self._adapters: dict[str, PortalAdapter] = {self._fallback_adapter.name: self._fallback_adapter}
        for adapter in adapters or []:
            self.register_adapter(adapter)

    def register_adapter(self, adapter: PortalAdapter) -> None:
        self._adapters[adapter.name.lower()] = adapter

    def run(self, jobs: list[JobOpportunity]) -> RunReport:
        items: list[RunItem] = []
        processed = 0
        successful_attempts = 0

        for job in jobs:
            if successful_attempts >= self.config.max_applications_per_run:
                break

            processed += 1
            draft = self.build_draft(job)
            if draft.match_score < self.config.min_match_score:
                items.append(
                    self._item_from_result(
                        draft,
                        ApplicationResult(
                            status="skipped",
                            message=(
                                f"Match score {draft.match_score:.2f} is below "
                                f"minimum {self.config.min_match_score:.2f}"
                            ),
                        ),
                    )
                )
                continue

            adapter = self._adapters.get(job.portal.lower(), self._fallback_adapter)
            result = self._handle_with_adapter(adapter, draft)
            items.append(self._item_from_result(draft, result))

            if result.status in {"drafted", "submitted", "needs_review"}:
                successful_attempts += 1

        report = self._make_report(items, processed)
        write_json(report.report_path, report.to_dict())
        return report

    def build_draft(self, job: JobOpportunity) -> ApplicationDraft:
        score, matched, missing = self.calculate_match(job)
        answers = self.answer_questions(job)
        cover_letter = self.create_cover_letter(job, matched)
        return ApplicationDraft(
            job=job,
            match_score=score,
            matched_keywords=matched,
            missing_keywords=missing,
            cover_letter=cover_letter,
            answers=answers,
        )

    def calculate_match(self, job: JobOpportunity) -> tuple[float, list[str], list[str]]:
        requirements = job.requirements or self._keywords_from_text(job.description)
        if not requirements:
            return 0.0, [], []

        profile_skills = [skill.lower() for skill in self.profile.skills]
        matched: list[str] = []
        missing: list[str] = []

        for requirement in requirements:
            normalized_requirement = requirement.lower()
            matched_requirement = any(
                self._terms_overlap(normalized_requirement, skill)
                for skill in profile_skills
            )
            if matched_requirement:
                matched.append(requirement)
            else:
                missing.append(requirement)

        score = len(matched) / len(requirements)
        if job.easy_apply and score > 0:
            score = min(1.0, score + 0.05)
        return score, matched, missing

    def create_cover_letter(self, job: JobOpportunity, matched_keywords: list[str]) -> str:
        skill_sentence = ", ".join(matched_keywords[:5]) if matched_keywords else "the required skills"
        links = ", ".join(self.profile.links.values())
        links_sentence = f"\n\nYou can also review my work here: {links}." if links else ""
        summary_sentence = (
            f"\n\nMy resume reflects this focus: {self.profile.summary}"
            if self.profile.summary
            else ""
        )

        return dedent(f"""
Dear Hiring Team,

I am interested in the {job.title} role at {job.company}. My background includes {skill_sentence}, and I would like to bring that experience to your team.

I have {self.profile.experience_years:g}+ years of experience and I am based in {self.profile.location}. I am especially interested in this opportunity because the role matches the kind of practical engineering and problem solving I want to keep doing.{summary_sentence}

I have attached my resume for your review. Thank you for considering my application.{links_sentence}

Best regards,
{self.profile.name}
{self.profile.email}
{self.profile.phone}
""").strip()

    def answer_questions(self, job: JobOpportunity) -> dict[str, str]:
        answers: dict[str, str] = {}
        for question in job.questions:
            answers[question] = self._answer_question(question)
        return answers

    def _answer_question(self, question: str) -> str:
        if question in self.profile.answers:
            return self.profile.answers[question]

        normalized = question.lower()
        for saved_question, saved_answer in self.profile.answers.items():
            if self._terms_overlap(normalized, saved_question.lower()):
                return saved_answer

        if "salary" in normalized or "compensation" in normalized:
            return "I am open to discussing compensation based on the role, responsibilities, and overall fit."
        if "start" in normalized or "notice" in normalized:
            return "I can discuss a suitable start date."
        if "authorized" in normalized or "work authorization" in normalized:
            return "I will provide accurate work authorization details during the application."
        if "relocat" in normalized:
            return "I am open to discussing location requirements for the right opportunity."

        return "I will answer this accurately after reviewing the application field."

    def _handle_with_adapter(self, adapter: PortalAdapter, draft: ApplicationDraft) -> ApplicationResult:
        if self.config.dry_run:
            return adapter.prepare(draft, self.profile, self.config.output_dir)

        if not self.config.allow_real_submit:
            return ApplicationResult(
                status="needs_review",
                message="Real submission is disabled. Set JOB_AGENT_ALLOW_REAL_SUBMIT=true only after review.",
            )

        if self.config.require_confirmation:
            return ApplicationResult(
                status="needs_review",
                message="Application prepared, but confirmation is required before submission.",
            )

        if not adapter.supports_submit:
            return adapter.prepare(draft, self.profile, self.config.output_dir)

        return adapter.submit(draft, self.profile)

    def _item_from_result(self, draft: ApplicationDraft, result: ApplicationResult) -> RunItem:
        return RunItem(
            job_id=draft.job.id,
            company=draft.job.company,
            title=draft.job.title,
            status=result.status,
            message=result.message,
            match_score=draft.match_score,
            artifacts=result.artifacts,
        )

    def _make_report(self, items: list[RunItem], processed: int) -> RunReport:
        report_path = Path(self.config.output_dir) / "run_report.json"
        return RunReport(
            processed=processed,
            drafted=sum(1 for item in items if item.status == "drafted"),
            skipped=sum(1 for item in items if item.status == "skipped"),
            submitted=sum(1 for item in items if item.status == "submitted"),
            failed=sum(1 for item in items if item.status == "failed"),
            items=items,
            report_path=str(report_path),
        )

    def _keywords_from_text(self, text: str) -> list[str]:
        words = re.findall(r"[a-zA-Z][a-zA-Z0-9+#.-]{2,}", text)
        ignored = {
            "and",
            "the",
            "with",
            "for",
            "you",
            "will",
            "this",
            "that",
            "using",
            "build",
        }
        seen: set[str] = set()
        keywords: list[str] = []
        for word in words:
            normalized = word.lower()
            if normalized in ignored or normalized in seen:
                continue
            seen.add(normalized)
            keywords.append(word)
        return keywords[:10]

    def _terms_overlap(self, left: str, right: str) -> bool:
        left_terms = set(re.findall(r"[a-z0-9+#.-]+", left.lower()))
        right_terms = set(re.findall(r"[a-z0-9+#.-]+", right.lower()))
        if not left_terms or not right_terms:
            return False
        if left in right or right in left:
            return True
        return bool(left_terms & right_terms)
