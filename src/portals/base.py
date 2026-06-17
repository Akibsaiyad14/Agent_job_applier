"""Portal adapter contract."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from src.models import ApplicationDraft, CandidateProfile


@dataclass(frozen=True)
class ApplicationResult:
    status: str
    message: str
    artifacts: list[str] = field(default_factory=list)


class PortalAdapter(Protocol):
    name: str
    supports_submit: bool

    def prepare(
        self,
        draft: ApplicationDraft,
        profile: CandidateProfile,
        output_dir: Path,
    ) -> ApplicationResult:
        """Create local artifacts needed for the application."""
        ...

    def submit(self, draft: ApplicationDraft, profile: CandidateProfile) -> ApplicationResult:
        """Submit the application when a portal allows automation."""
        ...
