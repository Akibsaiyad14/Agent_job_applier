"""Resume text extraction and profile inference."""

from __future__ import annotations

import io
import re
import zipfile
from pathlib import Path
from typing import Iterable
from xml.etree import ElementTree

from src.models import CandidateProfile


SKILL_CATALOG = [
    "Python",
    "Django",
    "Django REST Framework",
    "DRF",
    "Flask",
    "FastAPI",
    "Flask-SocketIO",
    "PostgreSQL",
    "MySQL",
    "SQLite",
    "MongoDB",
    "Raw SQL Optimization",
    "RESTful API Design",
    "REST API",
    "JWT Authentication",
    "WebSockets",
    "Web Scraping",
    "Pandas",
    "NumPy",
    "OpenCV",
    "Computer Vision",
    "YOLO",
    "YOLOv8",
    "TensorFlow",
    "Keras",
    "Anomaly Detection",
    "Predictive Maintenance",
    "Deep Learning",
    "Machine Learning",
    "Time-Series Analysis",
    "Industrial Analytics",
    "Docker",
    "Linux",
    "Gunicorn",
    "WhiteNoise",
    "Redis",
    "Celery",
    "Firebase Cloud Messaging",
    "FCM",
    "Microservices",
    "Async Processing",
    "Background Workers",
    "API Security",
    "System Design",
    "Caching Strategies",
    "Rate Limiting",
    "Database Optimization",
    "Pillow",
    "Git",
    "AWS",
    "Azure",
    "GCP",
    "JavaScript",
    "TypeScript",
    "React",
    "Node.js",
    "SQL",
]


def extract_resume_text(filename: str, content: bytes) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix == ".docx":
        return extract_docx_text(content)
    if suffix == ".pdf":
        return extract_pdf_text(content)
    if suffix in {".txt", ".md"}:
        return content.decode("utf-8", errors="ignore")
    raise ValueError("Upload a DOCX, PDF, TXT, or MD resume.")


def extract_docx_text(content: bytes) -> str:
    namespace = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        root = ElementTree.fromstring(archive.read("word/document.xml"))

    paragraphs: list[str] = []
    for paragraph in root.iter(namespace + "p"):
        texts = [node.text for node in paragraph.iter(namespace + "t") if node.text]
        line = "".join(texts).strip()
        if line:
            paragraphs.append(line)
    return "\n".join(paragraphs)


def extract_pdf_text(content: bytes) -> str:
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise ValueError("PDF parsing needs the pypdf package. Run: pip install -r requirements.txt") from exc

    reader = PdfReader(io.BytesIO(content))
    pages = [(page.extract_text() or "").strip() for page in reader.pages]
    return "\n".join(page for page in pages if page)


def infer_profile_from_text(text: str, resume_path: str) -> CandidateProfile:
    cleaned = normalize_text(text)
    lines = useful_lines(cleaned)
    contact_blob = "\n".join(lines[:8])

    name = infer_name(lines)
    email = infer_email(cleaned)
    phone = infer_phone(cleaned)
    links = infer_links(cleaned)
    headline = infer_headline(lines)
    summary = infer_summary(cleaned)
    skills = infer_skills(cleaned)
    experience_years = infer_experience_years(cleaned)
    location = infer_location(lines, contact_blob)
    target_roles = infer_target_roles(skills, headline, summary)

    return CandidateProfile(
        name=name or "Candidate",
        email=email or "not-provided@example.com",
        phone=phone or "Not provided",
        location=location or "Not provided",
        resume_path=resume_path,
        skills=skills or ["Python"],
        experience_years=experience_years,
        headline=headline,
        summary=summary,
        target_roles=target_roles,
        links=links,
        answers=default_answers(headline, summary),
    )


def normalize_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def useful_lines(text: str) -> list[str]:
    return [line.strip(" -|") for line in text.splitlines() if line.strip(" -|")]


def infer_name(lines: list[str]) -> str:
    for line in lines[:6]:
        lower = line.lower()
        if "@" in line or "linkedin" in lower or "github" in lower or re.search(r"\d{7,}", line):
            continue
        if any(word in lower for word in ["resume", "curriculum vitae", "phone", "email"]):
            continue
        words = re.findall(r"[A-Za-z]+", line)
        if 2 <= len(words) <= 5:
            return " ".join(word.capitalize() for word in words)
    return ""


def infer_headline(lines: list[str]) -> str:
    for line in lines[1:8]:
        lower = line.lower()
        if "@" in line or "linkedin" in lower or "github" in lower or re.search(r"\d{7,}", line):
            continue
        if len(line) <= 90 and any(token in lower for token in ["developer", "engineer", "specialist", "analyst"]):
            return line
    return ""


def infer_email(text: str) -> str:
    match = re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text)
    return match.group(0) if match else ""


def infer_phone(text: str) -> str:
    match = re.search(r"(?:\+\d{1,3}[\s-]?)?(?:\d[\s-]?){9,14}", text)
    return re.sub(r"\s+", " ", match.group(0)).strip() if match else ""


def infer_links(text: str) -> dict[str, str]:
    links: dict[str, str] = {}
    patterns = {
        "linkedin": r"(?:https?://)?(?:www\.)?linkedin\.com/in/[A-Za-z0-9_.-]+/?",
        "github": r"(?:https?://)?(?:www\.)?github\.com/[A-Za-z0-9_.-]+/?",
        "portfolio": r"https?://[^\s)]+",
    }
    for key, pattern in patterns.items():
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if not match:
            continue
        url = match.group(0).rstrip(".,")
        if not url.startswith("http"):
            url = "https://" + url
        links.setdefault(key, url)
    return links


def infer_location(lines: list[str], contact_blob: str) -> str:
    location_words = [
        "india",
        "remote",
        "hybrid",
        "ahmedabad",
        "mumbai",
        "pune",
        "bangalore",
        "bengaluru",
        "delhi",
        "gurugram",
        "hyderabad",
        "chennai",
        "kolkata",
        "gujarat",
        "maharashtra",
        "karnataka",
    ]
    for line in lines[:10]:
        lower = line.lower()
        if any(word in lower for word in location_words) and "@" not in line:
            return line

    match = re.search(r"([A-Z][A-Za-z ]+,\s*[A-Z][A-Za-z ]+(?:,\s*[A-Z][A-Za-z ]+)?)", contact_blob)
    return match.group(1).strip() if match else ""


def infer_summary(text: str) -> str:
    patterns = [
        r"professional summary\s*(.*?)(?:technical skills|skills|professional experience|experience|projects|education)",
        r"summary\s*(.*?)(?:technical skills|skills|professional experience|experience|projects|education)",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE | re.DOTALL)
        if match:
            return compact_sentence(match.group(1), 520)

    lines = useful_lines(text)
    candidate = " ".join(lines[2:6])
    return compact_sentence(candidate, 420)


def infer_skills(text: str) -> list[str]:
    found: list[str] = []
    lowered = text.lower()
    for skill in SKILL_CATALOG:
        pattern = r"\b" + re.escape(skill.lower()).replace(r"\ ", r"[\s/-]+") + r"\b"
        if re.search(pattern, lowered) and skill not in found:
            found.append(skill)
    return normalize_skill_aliases(found)


def normalize_skill_aliases(skills: Iterable[str]) -> list[str]:
    result: list[str] = []
    for skill in skills:
        if skill == "REST API" and "RESTful API Design" in result:
            continue
        if skill == "FCM" and "Firebase Cloud Messaging" in result:
            continue
        if skill not in result:
            result.append(skill)
    return result


def infer_experience_years(text: str) -> float:
    matches = re.findall(r"(\d+(?:\.\d+)?)\+?\s*(?:years|yrs)\s+of\s+experience", text, flags=re.IGNORECASE)
    if not matches:
        matches = re.findall(r"(\d+(?:\.\d+)?)\+?\s*(?:years|yrs)", text, flags=re.IGNORECASE)
    if not matches:
        return 0
    return max(float(value) for value in matches)


def infer_target_roles(skills: list[str], headline: str, summary: str) -> list[str]:
    text = " ".join(skills + [headline, summary]).lower()
    roles: list[str] = []

    if "python" in text:
        roles.extend(["Python Developer", "Backend Developer"])
    if "django" in text or "drf" in text:
        roles.append("Django Developer")
    if "fastapi" in text:
        roles.append("FastAPI Developer")
    if "machine learning" in text or "tensorflow" in text or "anomaly detection" in text:
        roles.extend(["AI/ML Engineer", "Machine Learning Engineer"])
    if "computer vision" in text or "opencv" in text or "yolo" in text:
        roles.append("Computer Vision Engineer")
    if "pandas" in text or "analytics" in text:
        roles.append("Data Analytics Engineer")

    if not roles:
        roles = ["Software Engineer"]
    return list(dict.fromkeys(roles))[:8]


def default_answers(headline: str, summary: str) -> dict[str, str]:
    about = summary or headline or "I am a software professional with experience matching this role."
    return {
        "Tell us about yourself.": about,
        "When can you start?": "I can discuss a suitable start date based on the opportunity and notice requirements.",
        "What is your expected salary?": "I am open to discussing compensation based on the role, responsibilities, location, and overall fit.",
        "Are you authorized to work in this location?": "I will provide accurate work authorization details based on the job location and employer requirements.",
        "Are you willing to relocate?": "I am open to discussing remote, hybrid, or relocation requirements for the right opportunity.",
    }


def compact_sentence(text: str, limit: int) -> str:
    compact = re.sub(r"\s+", " ", text).strip(" :-")
    if len(compact) <= limit:
        return compact
    return compact[: limit - 3].rsplit(" ", 1)[0] + "..."
