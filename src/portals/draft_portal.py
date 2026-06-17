"""A safe adapter that creates local application drafts only."""

from __future__ import annotations

import re
from textwrap import dedent
from pathlib import Path

from src.models import ApplicationDraft, CandidateProfile
from src.portals.base import ApplicationResult
from src.storage import write_json, write_text


class DraftOnlyPortalAdapter:
    name = "draft"
    supports_submit = False

    def prepare(
        self,
        draft: ApplicationDraft,
        profile: CandidateProfile,
        output_dir: Path,
    ) -> ApplicationResult:
        folder = output_dir / self._safe_folder_name(draft)
        cover_letter_path = folder / "cover_letter.txt"
        answers_path = folder / "answers.json"
        application_path = folder / "application.json"
        checklist_path = folder / "review_checklist.txt"

        write_text(cover_letter_path, draft.cover_letter)
        write_json(answers_path, draft.answers)
        write_json(
            application_path,
            {
                "profile": profile.to_dict(),
                "application": draft.to_dict(),
            },
        )
        write_text(checklist_path, self._review_checklist(draft, profile))

        return ApplicationResult(
            status="drafted",
            message=f"Draft created for {draft.job.company} - {draft.job.title}",
            artifacts=[
                str(cover_letter_path),
                str(answers_path),
                str(application_path),
                str(checklist_path),
            ],
        )

    def submit(self, draft: ApplicationDraft, profile: CandidateProfile) -> ApplicationResult:
        return ApplicationResult(
            status="needs_review",
            message="DraftOnlyPortalAdapter does not submit applications.",
        )

    def _safe_folder_name(self, draft: ApplicationDraft) -> str:
        raw = f"{draft.job.portal}_{draft.job.company}_{draft.job.title}_{draft.job.id}"
        return re.sub(r"[^a-zA-Z0-9._-]+", "_", raw).strip("_").lower()

    def _review_checklist(self, draft: ApplicationDraft, profile: CandidateProfile) -> str:
        links = "\n".join(f"- {name}: {url}" for name, url in profile.links.items())
        if not links:
            links = "- No profile links provided"

        return dedent(f"""
Review before submitting:

- Job: {draft.job.title}
- Company: {draft.job.company}
- Portal: {draft.job.portal}
- URL: {draft.job.url}
- Resume: {profile.resume_path}
- Match score: {draft.match_score:.2f}
- Matched keywords: {", ".join(draft.matched_keywords) or "None"}
- Missing keywords to review: {", ".join(draft.missing_keywords) or "None"}

Profile links:
{links}

Manual steps:
1. Open the job URL.
2. Upload the resume.
3. Paste the cover letter if the portal asks for one.
4. Copy answers from answers.json into the application form.
5. Review every field carefully before submitting.
""").strip()
