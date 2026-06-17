# Job Application Agent

This project is a small, understandable Python agent that helps you apply to jobs in a controlled way.

It does not try to secretly bypass job portal rules, captchas, login protections, or anti-bot systems. By default it runs in `dry_run` mode: it reads your profile and job list, scores matching jobs, creates application drafts, saves cover letters and question answers, and records what happened. Real submission should be added portal by portal only where automation is allowed.

## Streamlit App

```powershell
pip install -r requirements.txt
streamlit run streamlit_app.py
```

Upload a DOCX, PDF, TXT, or MD resume. The app starts a one-by-one application queue automatically, builds role targets, prepares portal-ready application packets, and packages everything for download.

Generated packets are saved under:

```text
outputs/applications/ui_run/
```

## CLI Quick Start

```powershell
python -m src.main
```

The CLI-generated application packets are saved under:

```text
outputs/applications/
```

This default command uses your resume-based profile:

```text
data/profile.baharuni.json
```

and the role template built around your resume:

```text
data/jobs.baharuni.example.json
```

## Project Structure

```text
.
|-- README.md
|-- requirements.txt
|-- .env.example
|-- streamlit_app.py
|-- data/
|   |-- jobs.baharuni.example.json
|   |-- jobs.example.json
|   |-- profile.baharuni.json
|   `-- profile.example.json
|-- src/
|   |-- main.py
|   |-- config.py
|   |-- models.py
|   |-- storage.py
|   |-- resume_parser.py
|   |-- job_sources.py
|   |-- agents/
|   |   `-- job_application_agent.py
|   `-- portals/
|       |-- base.py
|       `-- draft_portal.py
`-- tests/
    `-- test_job_application_agent.py
```

## How It Works

1. You upload a resume in the Streamlit app.
2. The parser extracts contact details, headline, summary, skills, links, and experience.
3. The job source generator creates portal targets for matching roles.
4. The auto queue processes every target one by one.
5. The agent calculates a simple match score.
6. If a target passes the minimum score, the agent creates:
   - a cover letter draft
   - answers to common application questions
   - a full application JSON packet
7. The portal adapter decides what to do next.

The included adapter is `DraftOnlyPortalAdapter`, which only creates local files. This is the safest starting point and works for every portal because you can manually review and submit the prepared packet.

The UI intentionally does not bypass logins, captchas, paid portal controls, or terms of service. Full automatic submission is only supported through portal adapters that use an approved API or a permitted workflow.

## Configuration

Copy `.env.example` to `.env` if you want to keep default settings in one place.

Important settings:

```text
JOB_AGENT_DRY_RUN=true
JOB_AGENT_REQUIRE_CONFIRMATION=true
JOB_AGENT_ALLOW_REAL_SUBMIT=false
JOB_AGENT_MAX_APPLICATIONS_PER_RUN=5
JOB_AGENT_MIN_MATCH_SCORE=0.35
JOB_AGENT_OUTPUT_DIR=outputs/applications
```

## Add Your Profile

Your resume has already been converted into:

```text
data/profile.baharuni.json
```

It includes your Python backend, Django/DRF, FastAPI, PostgreSQL, AI/ML, anomaly detection, and computer vision experience from the attached resume.

For a fresh profile, copy `data/profile.example.json` and edit it:

```json
{
  "name": "Your Name",
  "email": "you@example.com",
  "phone": "+91 00000 00000",
  "location": "Your City",
  "resume_path": "data/resume.pdf",
  "skills": ["Python", "FastAPI", "Automation"],
  "experience_years": 2,
  "links": {
    "github": "https://github.com/yourname",
    "linkedin": "https://linkedin.com/in/yourname"
  },
  "answers": {
    "Are you authorized to work in this location?": "Yes.",
    "When can you start?": "I can discuss a suitable start date."
  }
}
```

## Add Jobs

Your resume-matched job template is:

```text
data/jobs.baharuni.example.json
```

Replace the example companies and URLs with real job posts from LinkedIn, Naukri, Indeed, Wellfound, company career pages, or any other portal. Keep `"portal": "draft"` until a real portal adapter has been implemented for that site.

You can also edit `data/jobs.example.json` or create your own file:

```json
[
  {
    "id": "python-backend-001",
    "title": "Python Backend Developer",
    "company": "Example Company",
    "portal": "draft",
    "url": "https://example.com/jobs/python-backend-001",
    "location": "Remote",
    "description": "Build APIs and automation tools using Python.",
    "requirements": ["Python", "FastAPI", "REST APIs"],
    "questions": ["When can you start?", "Are you authorized to work in this location?"],
    "easy_apply": true
  }
]
```

## Add A Real Portal Adapter

Create a new file in `src/portals/`, for example `my_portal.py`, and implement the `PortalAdapter` interface from `src/portals/base.py`.

Only set `supports_submit = True` if the portal allows that automation through an official API or approved workflow.

Then register it in `src/main.py`:

```python
agent.register_adapter(MyPortalAdapter())
```

## Run Tests

```powershell
python -m unittest discover -s tests
```

## Safe Automation Rules

Use this agent as an assistant, not as a spam bot.

- Review applications before submission.
- Do not submit false information.
- Do not bypass captchas or login protections.
- Respect each portal's terms.
- Keep your resume and personal data private.
