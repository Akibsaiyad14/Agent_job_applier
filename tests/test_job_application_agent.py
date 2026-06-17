from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.agents import JobApplicationAgent
from src.config import AgentConfig
from src.models import CandidateProfile, JobOpportunity


class JobApplicationAgentTests(unittest.TestCase):
    def make_profile(self) -> CandidateProfile:
        return CandidateProfile(
            name="Test Candidate",
            email="candidate@example.com",
            phone="+91 00000 00000",
            location="Remote",
            resume_path="data/resume.pdf",
            skills=["Python", "FastAPI", "SQL"],
            experience_years=2,
            links={"github": "https://github.com/example"},
            answers={"When can you start?": "Immediately after discussion."},
        )

    def test_builds_draft_for_matching_job(self) -> None:
        profile = self.make_profile()
        job = JobOpportunity(
            id="job-1",
            title="Python Developer",
            company="Example Co",
            portal="draft",
            url="https://example.com/job-1",
            location="Remote",
            description="Python APIs",
            requirements=["Python", "FastAPI"],
            questions=["When can you start?"],
            easy_apply=True,
        )

        with tempfile.TemporaryDirectory() as temp_dir:
            config = AgentConfig(output_dir=Path(temp_dir), min_match_score=0.5)
            agent = JobApplicationAgent(profile=profile, config=config)
            report = agent.run([job])

            self.assertEqual(report.processed, 1)
            self.assertEqual(report.drafted, 1)
            self.assertEqual(report.skipped, 0)
            self.assertTrue((Path(temp_dir) / "run_report.json").exists())
            self.assertTrue(report.items[0].artifacts)

    def test_skips_low_match_job(self) -> None:
        profile = self.make_profile()
        job = JobOpportunity(
            id="job-2",
            title="React Developer",
            company="Frontend Co",
            portal="draft",
            url="https://example.com/job-2",
            location="Remote",
            description="React UI",
            requirements=["React", "TypeScript"],
        )

        with tempfile.TemporaryDirectory() as temp_dir:
            config = AgentConfig(output_dir=Path(temp_dir), min_match_score=0.5)
            agent = JobApplicationAgent(profile=profile, config=config)
            report = agent.run([job])

            self.assertEqual(report.processed, 1)
            self.assertEqual(report.drafted, 0)
            self.assertEqual(report.skipped, 1)
            self.assertEqual(report.items[0].status, "skipped")

    def test_saved_answer_is_used_for_known_question(self) -> None:
        profile = self.make_profile()
        job = JobOpportunity(
            id="job-3",
            title="API Developer",
            company="API Co",
            portal="draft",
            url="https://example.com/job-3",
            location="Remote",
            description="Python API work",
            requirements=["Python"],
            questions=["When can you start?"],
        )
        agent = JobApplicationAgent(profile=profile)
        draft = agent.build_draft(job)

        self.assertEqual(draft.answers["When can you start?"], "Immediately after discussion.")


if __name__ == "__main__":
    unittest.main()
