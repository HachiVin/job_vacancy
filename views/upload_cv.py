"""Upload CV: up to 10 PDFs per run, rule-based scoring, results table and JSON download."""

from __future__ import annotations

import json
from typing import Any

import pandas as pd
import streamlit as st

from recruitment import analysis, config, ui
from recruitment.cv_parser import CVReadError
from recruitment.vacancies import list_vacancies

UPLOADER_VERSION_KEY = "cv_uploader_version"  # bumped to clear the uploader after a run
REPORT_KEY = "cv_process_report"  # messages from the last run, shown after the rerun


def label(vacancy: dict[str, Any]) -> str:
    suffix = "" if vacancy["status"] == "open" else " (nonaktif)"
    return f"{vacancy['job_id']} — {vacancy['title']}{suffix}"


def choose_vacancy(vacancies: list[dict[str, Any]]) -> dict[str, Any]:
    ids = [v["job_id"] for v in vacancies]
    current = st.session_state.get(config.STATE_JOB_ID)
    index = ids.index(current) if current in ids else 0
    job_id = st.selectbox(
        "Lowongan",
        ids,
        index=index,
        format_func=lambda i: label(vacancies[ids.index(i)]),
    )
    st.session_state[config.STATE_JOB_ID] = job_id
    return vacancies[ids.index(job_id)]


def process(vacancy: dict[str, Any], files: list) -> None:
    records, failures = [], []
    progress = st.progress(0.0, text="Memproses CV...")
    for done, file in enumerate(files, start=1):
        try:
            records.append(analysis.analyze_cv(vacancy, file.name, file.getvalue()))
        except CVReadError as exc:
            failures.append(f"{file.name}: {exc}")
        progress.progress(done / len(files), text=f"Memproses CV... ({done}/{len(files)})")

    if records:
        job_id = vacancy["job_id"]
        merged = analysis.merge_results(analysis.load_results(job_id), records)
        analysis.save_results(job_id, merged)
    st.session_state[REPORT_KEY] = {"done": len(records), "failures": failures}
    st.session_state[UPLOADER_VERSION_KEY] = st.session_state.get(UPLOADER_VERSION_KEY, 0) + 1
    st.rerun()


def show_report() -> None:
    report = st.session_state.pop(REPORT_KEY, None)
    if not report:
        return
    if report["done"]:
        st.success(f"{report['done']} CV berhasil dianalisis.")
    for failure in report["failures"]:
        st.warning(f"Dilewati — {failure}")


def results_table(results: list[dict[str, Any]]) -> None:
    frame = pd.DataFrame(
        [
            {
                "Kandidat": r.get("candidate_file", ""),
                "Skill Score": r.get("skill_score", 0),
                "Total Score": r.get("total_score", 0),
                "Kategori": r.get("category", ""),
                "Matched Skills": ", ".join(r.get("matched_skills", [])),
                "Missing Skills": ", ".join(r.get("missing_skills", [])),
                "Dianalisis": str(r.get("analyzed_at", ""))[:19].replace("T", " "),
            }
            for r in results
        ]
    ).sort_values("Total Score", ascending=False)
    st.dataframe(
        frame,
        hide_index=True,
        width="stretch",
        column_config={
            "Skill Score": st.column_config.NumberColumn(format="%.1f"),
            "Total Score": st.column_config.ProgressColumn(
                min_value=0, max_value=100, format="%.1f"
            ),
        },
    )


def main() -> None:
    ui.back_button()
    vacancies = list_vacancies()
    if not vacancies:
        st.info("Belum ada lowongan. Buat lowongan terlebih dahulu.")
        return

    with st.container(key="hero"):
        st.markdown("## Upload CV")
        vacancy = choose_vacancy(vacancies)
        st.caption(f"Apply for Job ID: **{vacancy['job_id']}**")

    show_report()
    job_id = vacancy["job_id"]

    if vacancy["status"] != "open":
        st.warning(
            "Lowongan ini **nonaktif**, jadi tidak menerima CV baru. Hasil analisis sebelumnya "
            "tetap bisa dilihat di bawah. Aktifkan kembali lewat Show Details di dashboard."
        )
    elif not vacancy["is_scoring_ready"]:
        st.warning(
            "Lowongan ini belum punya **Skills Required**, jadi CV belum bisa dinilai. "
            "Tambahkan skill pada data lowongan terlebih dahulu."
        )
    else:
        st.caption(
            f"Upload file CV dalam format PDF. Kamu bisa memilih hingga "
            f"**{config.MAX_CV_FILES} file** sekaligus, lalu klik **Process CVs**."
        )
        files = st.file_uploader(
            "Upload CV (PDF)",
            type=["pdf"],
            accept_multiple_files=True,
            key=f"cv_uploader_{job_id}_{st.session_state.get(UPLOADER_VERSION_KEY, 0)}",
        )
        too_many = len(files) > config.MAX_CV_FILES
        if too_many:
            st.error(
                f"Maksimal {config.MAX_CV_FILES} file per proses (dipilih {len(files)}). "
                "Kurangi jumlah file."
            )
        if st.button(
            "Process CVs",
            icon=":material/bolt:",
            type="primary",
            width="stretch",
            disabled=not files or too_many,
        ):
            process(vacancy, files)

    with st.expander("Lihat ringkasan lowongan"):
        meta = f"{vacancy['employment_type']} · {vacancy['location']}"
        st.markdown(f"**{vacancy['title']}** · {meta}")
        skills = vacancy["skills_required"]
        st.markdown("**Skills Required:** " + (", ".join(skills) if skills else "-"))
        if vacancy["requirements"]:
            bullets = "\n".join(f"- {item}" for item in vacancy["requirements"])
            st.markdown("**Requirements:**\n" + bullets)

    results = analysis.load_results(job_id)
    st.subheader(f"Hasil Analisis ({len(results)} kandidat)")
    if not results:
        st.caption("Belum ada CV yang dianalisis untuk lowongan ini.")
        return
    st.caption(
        f"Kategori: {config.CATEGORY_RECOMMENDED} ≥ {config.RECOMMENDED_MIN_SCORE:g} · "
        f"{config.CATEGORY_REVIEW} ≥ {config.REVIEW_MIN_SCORE:g} · "
        f"{config.CATEGORY_REJECTED} < {config.REVIEW_MIN_SCORE:g}"
    )
    results_table(results)
    st.download_button(
        "Download hasil (JSON)",
        data=json.dumps(results, indent=2, ensure_ascii=False),
        file_name=f"{job_id}_analysis.json",
        mime="application/json",
        icon=":material/download:",
    )


main()