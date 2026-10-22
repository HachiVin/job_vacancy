"""Create Vacancy: optional AI draft from a job story, edited in tables, saved to the dashboard."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from recruitment import ai, config, ui
from recruitment.vacancies import clean_list, list_vacancies, next_job_id, save_vacancy

DRAFT_KEY = "vacancy_draft"
VERSION_KEY = "vacancy_draft_version"  # bumped to reset the table editors to a new draft

SECTIONS = [
    ("responsibilities", "Job Description", "Tanggung jawab"),
    ("background", "Educational Background", "Latar belakang pendidikan"),
    ("work_experience", "Work Experience", "Pengalaman kerja"),
    ("project_experience", "Project Experience", "Pengalaman project"),
    ("skills", "Skills Required (dipakai untuk scoring CV)", "Skill"),
]


def empty_draft() -> dict[str, object]:
    return {"title": "", **{key: [] for key, _, _ in SECTIONS}}


def set_draft(draft: dict[str, object]) -> None:
    st.session_state[DRAFT_KEY] = draft
    st.session_state[VERSION_KEY] = st.session_state.get(VERSION_KEY, 0) + 1
    st.session_state["vacancy_title"] = draft["title"]


def list_editor(key: str, label: str, column: str, items: list[str], version: int) -> list[str]:
    st.markdown(f"**{label}**")
    edited = st.data_editor(
        pd.DataFrame({column: items}, dtype="string"),
        num_rows="dynamic",
        hide_index=True,
        width="stretch",
        column_config={column: st.column_config.TextColumn(column, width="large")},
        key=f"editor_{key}_{version}",
    )
    return clean_list(edited[column].dropna().tolist())


def generate(story: str, settings: ai.AISettings | None) -> None:
    if settings is None:
        st.warning("AI belum aktif (OPENROUTER_API_KEY belum diatur). Isi tabel secara manual.")
        return
    if not story.strip():
        st.warning("Tulis job story terlebih dahulu.")
        return
    with st.spinner("AI sedang menyusun detail lowongan..."):
        try:
            draft = ai.generate_job_details(settings, story)
        except ai.AIError as exc:
            st.error(f"Gagal generate: {exc}")
            return
    set_draft(draft)
    st.rerun()


def main() -> None:
    ui.back_button()
    ui.page_header(
        "Create Job Vacancy",
        "AI Job Creation Assistant — generate draft, edit, lalu simpan ke Dashboard.",
    )
    st.session_state.setdefault(DRAFT_KEY, empty_draft())
    st.session_state.setdefault(VERSION_KEY, 0)
    draft = st.session_state[DRAFT_KEY]
    version = st.session_state[VERSION_KEY]
    settings = ui.ai_settings()

    story_column, meta_column = st.columns([3, 2], gap="large")
    with story_column:
        st.subheader("1) Job Story")
        story = st.text_area(
            "Job Story & Requirements",
            placeholder="Jelaskan role, tanggung jawab, kualifikasi, tools, ekspektasi, dll...",
            height=170,
        )
        if st.button("Generate Job Details", icon=":material/auto_awesome:", width="stretch"):
            generate(story, settings)
        st.caption("Jika AI error/rate limit, kamu tetap bisa isi tabel manual di bawah.")
    with meta_column:
        st.subheader("2) Vacancy Metadata")
        department = st.text_input("Department", placeholder="-")
        employment_type = st.selectbox("Employment Type", config.EMPLOYMENT_TYPES)
        location = st.text_input("Location", placeholder="-")

    st.divider()
    st.subheader("3) Job Details")
    st.session_state.setdefault("vacancy_title", draft["title"])
    title = st.text_input("Role Title", key="vacancy_title")
    lists = {
        key: list_editor(key, label, column, list(draft[key]), version)
        for key, label, column in SECTIONS
    }

    st.divider()
    if st.button("Save Job Vacancy", icon=":material/save:", type="primary"):
        if not title.strip():
            st.error("Role Title wajib diisi.")
            return
        job_id = next_job_id(v["job_id"] for v in list_vacancies())
        save_vacancy(
            {
                "job_id": job_id,
                "title": title.strip(),
                "department": department.strip() or "-",
                "employment_type": employment_type,
                "location": location.strip() or "-",
                "status": "open",
                "summary": "",
                "responsibilities": lists["responsibilities"],
                "requirements": lists["background"]
                + lists["work_experience"]
                + lists["project_experience"],
                "skills_required": lists["skills"],
                "skills_preferred": [],
                "experience_min_years": 0,
                "education_min": "-",
            }
        )
        message = f"Lowongan {job_id} — {title.strip()} tersimpan."
        if not lists["skills"]:
            message += " Tambahkan Skills Required agar CV bisa dinilai."
        ui.flash(message)
        st.session_state.pop(DRAFT_KEY, None)
        st.session_state.pop("vacancy_title", None)
        st.switch_page(ui.PAGE_DASHBOARD)


main()
