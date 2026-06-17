"""One-by-one application queue runner."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from src.agents.job_application_agent import JobApplicationAgent, RunItem, RunReport
from src.config import AgentConfig
from src.models import CandidateProfile, JobOpportunity
from src.storage import write_json


ProgressCallback = Callable[[int, int, JobOpportunity], None]


def run_application_queue(
    profile: CandidateProfile,
    jobs: list[JobOpportunity],
    output_dir: Path,
    min_match_score: float = 0.2,
    progress_callback: ProgressCallback | None = None,
) -> RunReport:
    """Prepare every generated job target one by one.

    The queue intentionally runs in dry-run mode. Real portal submission belongs
    in explicit portal adapters that use approved APIs or permitted workflows.
    """

    items: list[RunItem] = []
    total = len(jobs)

    config = AgentConfig(
        dry_run=True,
        require_confirmation=True,
        allow_real_submit=False,
        max_applications_per_run=1,
        min_match_score=min_match_score,
        output_dir=output_dir,
    )
    agent = JobApplicationAgent(profile=profile, config=config)

    for index, job in enumerate(jobs, start=1):
        if progress_callback:
            progress_callback(index, total, job)
        report = agent.run([job])
        items.extend(report.items)

    final_report = RunReport(
        processed=total,
        drafted=sum(1 for item in items if item.status == "drafted"),
        skipped=sum(1 for item in items if item.status == "skipped"),
        submitted=sum(1 for item in items if item.status == "submitted"),
        failed=sum(1 for item in items if item.status == "failed"),
        items=items,
        report_path=str(output_dir / "run_report.json"),
    )
    write_json(final_report.report_path, final_report.to_dict())
    return final_report
