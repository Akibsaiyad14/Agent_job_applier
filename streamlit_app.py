from __future__ import annotations

import json
import shutil
from pathlib import Path

import streamlit as st

from src.apply_queue import run_application_queue
from src.job_sources import generate_jobs_from_profile
from src.resume_parser import extract_resume_text, infer_profile_from_text
from src.storage import write_json


UPLOAD_DIR = Path("outputs/uploads")
UI_OUTPUT_ROOT = Path("outputs/applications/ui_run")


def main() -> None:
    st.set_page_config(page_title="Resume Apply Agent", layout="wide")
    inject_styles()

    st.title("Resume Apply Agent")
    st.caption("Upload resume. The queue starts automatically.")

    uploaded = st.file_uploader("Resume", type=["docx", "pdf", "txt", "md"], label_visibility="collapsed")
    if uploaded is None:
        st.markdown('<div class="empty-state">Drop a resume to start.</div>', unsafe_allow_html=True)
        return

    run_key = f"{uploaded.name}:{uploaded.size}"
    if st.session_state.get("run_key") != run_key:
        st.session_state["run_key"] = run_key
        st.session_state.pop("run_result", None)

    if "run_result" not in st.session_state:
        with st.status("Running resume agent", expanded=True) as status:
            status.write("Saving resume")
            resume_path = save_uploaded_resume(uploaded.name, uploaded.getvalue())
            run_output_dir = UI_OUTPUT_ROOT / safe_stem(uploaded.name)

            status.write("Extracting resume profile")
            text = extract_resume_text(uploaded.name, uploaded.getvalue())
            profile = infer_profile_from_text(text, str(resume_path))

            status.write("Generating portal targets")
            jobs = generate_jobs_from_profile(profile)

            status.write("Starting one-by-one application queue")
            queue_progress = st.progress(0)

            def update_queue(index: int, total: int, job) -> None:
                queue_progress.progress(index / total, text=f"{index}/{total}: {job.portal} - {job.title}")
                status.write(f"{index}/{total}: preparing {job.title} on {job.portal}")

            report = run_application_queue(
                profile=profile,
                jobs=jobs,
                output_dir=run_output_dir,
                min_match_score=0.2,
                progress_callback=update_queue,
            )
            profile_path = run_output_dir / "inferred_profile.json"
            jobs_path = run_output_dir / "generated_jobs.json"
            write_json(profile_path, profile.to_dict())
            write_json(jobs_path, [job.to_dict() for job in jobs])

            status.write("Packaging artifacts")
            archive_path = make_archive(run_output_dir)
            st.session_state["run_result"] = {
                "profile": profile.to_dict(),
                "jobs": [job.to_dict() for job in jobs],
                "report": report.to_dict(),
                "profile_path": str(profile_path),
                "jobs_path": str(jobs_path),
                "archive_path": str(archive_path),
                "output_dir": str(run_output_dir),
            }
            status.update(label="Application packets ready", state="complete", expanded=False)

    render_result(st.session_state["run_result"])


def render_result(result: dict[str, object]) -> None:
    profile = result["profile"]
    report = result["report"]
    jobs = result["jobs"]

    metrics = st.columns(5)
    metrics[0].metric("Processed", report["processed"])
    metrics[1].metric("Drafted", report["drafted"])
    metrics[2].metric("Skipped", report["skipped"])
    metrics[3].metric("Submitted", report["submitted"])
    metrics[4].metric("Failed", report["failed"])

    tab_queue, tab_profile, tab_packets, tab_files = st.tabs(["Auto Queue", "Profile", "Packets", "Files"])

    with tab_queue:
        st.subheader("Auto Apply Queue")
        st.progress(queue_completion(report), text=f"{report['processed']} of {report['processed']} processed")
        queue_rows = build_queue_rows(report["items"], jobs)
        st.dataframe(queue_rows, use_container_width=True, hide_index=True)
        for row in queue_rows:
            with st.expander(f"{row['step']} | {row['portal']} | {row['role']}"):
                st.markdown(f"[Open portal target]({row['url']})")
                st.write(row["status"])
                st.write(row["message"])
                packet = row.get("packet")
                if packet:
                    st.code(packet, language="text")

    with tab_profile:
        st.subheader(profile["name"])
        st.write(profile.get("headline") or "Candidate profile")
        st.write(profile.get("summary") or "")
        st.json(profile)

    with tab_packets:
        rows = report["items"]
        st.dataframe(rows, use_container_width=True, hide_index=True)
        for item in rows:
            with st.expander(f"{item['status'].upper()} | {item['company']} | {item['title']}"):
                st.write(item["message"])
                st.write(f"Match score: {item['match_score']}")
                for artifact in item["artifacts"]:
                    st.code(artifact, language="text")
                cover_letter = first_artifact(item["artifacts"], "cover_letter.txt")
                if cover_letter:
                    st.text_area("Cover letter", Path(cover_letter).read_text(encoding="utf-8"), height=260)

    with tab_files:
        st.download_button(
            "Download all packets",
            data=Path(result["archive_path"]).read_bytes(),
            file_name="application_packets.zip",
            mime="application/zip",
            use_container_width=True,
        )
        st.download_button(
            "Download inferred profile",
            data=json.dumps(profile, indent=2).encode("utf-8"),
            file_name="inferred_profile.json",
            mime="application/json",
            use_container_width=True,
        )
        st.code(str(result["output_dir"]), language="text")


def build_queue_rows(items: list[dict[str, object]], jobs: list[dict[str, object]]) -> list[dict[str, object]]:
    jobs_by_id = {job["id"]: job for job in jobs}
    rows: list[dict[str, object]] = []
    for index, item in enumerate(items, start=1):
        job = jobs_by_id.get(item["job_id"], {})
        rows.append(
            {
                "step": index,
                "portal": job.get("portal", "unknown"),
                "role": item["title"],
                "status": item["status"],
                "match": item["match_score"],
                "url": job.get("url", ""),
                "message": item["message"],
                "packet": first_artifact(item.get("artifacts", []), "application.json"),
            }
        )
    return rows


def queue_completion(report: dict[str, object]) -> float:
    processed = int(report.get("processed", 0))
    if processed == 0:
        return 0.0
    completed = (
        int(report.get("drafted", 0))
        + int(report.get("submitted", 0))
        + int(report.get("skipped", 0))
        + int(report.get("failed", 0))
    )
    return min(1.0, completed / processed)


def save_uploaded_resume(filename: str, content: bytes) -> Path:
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    safe_name = "".join(char if char.isalnum() or char in ".-_" else "_" for char in filename)
    path = UPLOAD_DIR / safe_name
    path.write_bytes(content)
    return path


def safe_stem(filename: str) -> str:
    stem = Path(filename).stem or "resume"
    return "".join(char if char.isalnum() or char in ".-_" else "_" for char in stem).strip("_").lower()


def make_archive(folder: Path) -> Path:
    archive_base = folder.parent / "application_packets"
    archive = shutil.make_archive(str(archive_base), "zip", root_dir=folder)
    return Path(archive)


def first_artifact(artifacts: list[str], filename: str) -> str:
    for artifact in artifacts:
        if artifact.endswith(filename) and Path(artifact).exists():
            return artifact
    return ""


def inject_styles() -> None:
    st.markdown(
        """
        <style>
        .stApp {
            background: #f7f8fb;
            color: #172033;
        }
        .block-container {
            padding-top: 2rem;
            max-width: 1180px;
        }
        .empty-state {
            border: 1px dashed #9aa7bd;
            background: #ffffff;
            border-radius: 8px;
            color: #475569;
            padding: 56px 24px;
            text-align: center;
            font-size: 18px;
            margin-top: 24px;
        }
        [data-testid="stMetric"] {
            background: #ffffff;
            border: 1px solid #e1e7ef;
            border-radius: 8px;
            padding: 12px 14px;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
