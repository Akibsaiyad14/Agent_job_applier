from __future__ import annotations

import unittest
from pathlib import Path
import tempfile

from src.job_sources import generate_jobs_from_profile
from src.resume_parser import infer_profile_from_text
from src.apply_queue import run_application_queue
from streamlit_app import make_archive


class ResumeParserTests(unittest.TestCase):
    def test_infers_profile_from_resume_text(self) -> None:
        text = """
        BAHARUNI MAHMADAKIB
        Python Developer | AI/ML Engineer | Backend Specialist
        +91 7383648614 | akibsaiyad163@gmail.com | linkedin.com/in/baharuni-mahmadakib | github.com/akibsaiyad14
        Ahmedabad, Gujarat, India
        PROFESSIONAL SUMMARY
        Backend Engineer and AI/ML Developer with 3+ years of experience building scalable backend systems with Python, Django, FastAPI, PostgreSQL, OpenCV, YOLO, and anomaly detection.
        TECHNICAL SKILLS
        Python, Django REST Framework, FastAPI, PostgreSQL, Pandas, NumPy, OpenCV, YOLO, TensorFlow, Redis, Celery, Docker
        """

        profile = infer_profile_from_text(text, "resume.docx")

        self.assertEqual(profile.name, "Baharuni Mahmadakib")
        self.assertEqual(profile.email, "akibsaiyad163@gmail.com")
        self.assertIn("Python", profile.skills)
        self.assertIn("FastAPI", profile.skills)
        self.assertIn("Computer Vision Engineer", profile.target_roles)
        self.assertGreaterEqual(profile.experience_years, 3)

    def test_generates_jobs_from_profile_roles(self) -> None:
        profile = infer_profile_from_text(
            "Jane Doe\nPython Backend Engineer\njane@example.com\n3 years of experience with Python FastAPI PostgreSQL",
            "resume.txt",
        )

        jobs = generate_jobs_from_profile(profile, max_jobs=4)

        self.assertEqual(len(jobs), 4)
        self.assertTrue(all(job.portal for job in jobs))
        self.assertTrue(all(job.requirements for job in jobs))

    def test_make_archive_uses_given_output_folder(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            folder = Path(temp_dir) / "resume_run"
            folder.mkdir()
            (folder / "packet.txt").write_text("ready", encoding="utf-8")

            archive = make_archive(folder)

            self.assertTrue(archive.exists())
            self.assertEqual(archive.suffix, ".zip")

    def test_application_queue_processes_jobs_one_by_one(self) -> None:
        profile = infer_profile_from_text(
            "Jane Doe\nPython Backend Engineer\njane@example.com\n3 years of experience with Python FastAPI PostgreSQL",
            "resume.txt",
        )
        jobs = generate_jobs_from_profile(profile, max_jobs=3)
        seen_steps = []

        with tempfile.TemporaryDirectory() as temp_dir:
            report = run_application_queue(
                profile=profile,
                jobs=jobs,
                output_dir=Path(temp_dir),
                progress_callback=lambda index, total, job: seen_steps.append((index, total, job.id)),
            )

            self.assertEqual(report.processed, 3)
            self.assertEqual(report.drafted, 3)
            self.assertEqual([step[0] for step in seen_steps], [1, 2, 3])


if __name__ == "__main__":
    unittest.main()
