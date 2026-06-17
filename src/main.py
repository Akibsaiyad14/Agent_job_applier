"""Command line entry point for the job application agent."""

from __future__ import annotations

import argparse
from dataclasses import replace

from src.agents import JobApplicationAgent
from src.config import AgentConfig
from src.models import CandidateProfile, JobOpportunity
from src.storage import load_json


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Prepare job applications from a profile and job list.")
    parser.add_argument("--profile", default="data/profile.baharuni.json", help="Path to candidate profile JSON.")
    parser.add_argument("--jobs", default="data/jobs.baharuni.example.json", help="Path to jobs JSON.")
    parser.add_argument("--output-dir", help="Where generated applications should be saved.")
    parser.add_argument("--max", type=int, dest="max_applications", help="Maximum applications per run.")
    parser.add_argument("--min-score", type=float, help="Minimum match score required before drafting.")
    parser.add_argument("--real-submit", action="store_true", help="Disable dry-run mode. Requires portal support.")
    parser.add_argument(
        "--no-confirmation",
        action="store_true",
        help="Allow submission without confirmation when real submission is enabled.",
    )
    return parser.parse_args()


def load_profile(path: str) -> CandidateProfile:
    return CandidateProfile.from_dict(load_json(path))


def load_jobs(path: str) -> list[JobOpportunity]:
    payload = load_json(path)
    if not isinstance(payload, list):
        raise ValueError("Jobs file must contain a JSON list")
    return [JobOpportunity.from_dict(item) for item in payload]


def build_config(args: argparse.Namespace) -> AgentConfig:
    config = AgentConfig.from_env()
    updates = {}
    if args.output_dir:
        from pathlib import Path

        updates["output_dir"] = Path(args.output_dir)
    if args.max_applications is not None:
        updates["max_applications_per_run"] = args.max_applications
    if args.min_score is not None:
        updates["min_match_score"] = args.min_score
    if args.real_submit:
        updates["dry_run"] = False
        updates["allow_real_submit"] = True
    if args.no_confirmation:
        updates["require_confirmation"] = False
    return replace(config, **updates)


def main() -> None:
    args = parse_args()
    profile = load_profile(args.profile)
    jobs = load_jobs(args.jobs)
    config = build_config(args)

    agent = JobApplicationAgent(profile=profile, config=config)
    report = agent.run(jobs)

    print(f"Processed: {report.processed}")
    print(f"Drafted:   {report.drafted}")
    print(f"Skipped:   {report.skipped}")
    print(f"Submitted: {report.submitted}")
    print(f"Failed:    {report.failed}")
    print(f"Report:    {report.report_path}")

    for item in report.items:
        print(f"- [{item.status}] {item.company} - {item.title}: {item.message}")


if __name__ == "__main__":
    main()
