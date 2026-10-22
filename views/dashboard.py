"""Dashboard: vacancy cards with Show Details and Upload CV."""

from __future__ import annotations

from typing import Any

import streamlit as st

from recruitment import analysis, config, ui
from recruitment import vacancies as store
from recruitment.vacancies import list_vacancies

COLUMNS = 3


@st.dialog("Detail Lowongan", width="large")
def show_details(vacancy: dict[str, Any]) -> None:
    st.subheader(vacancy["title"])
    meta = [
        f":material/apartment: {vacancy['department']}",
        f":material/work: {vacancy['employment_type']}",
        f":material/location_on: {vacancy['location']}",
    ]
    st.caption("  ·  ".join(meta))
    manage(vacancy)
    st.divider()
    if vacancy["summary"]:
        st.write(vacancy["summary"])
    for label, key in (
        ("Responsibilities", "responsibilities"),
        ("Requirements", "requirements"),
    ):
        st.markdown(f"**{label}**")
        items = vacancy[key]
        st.markdown("\n".join(f"- {item}" for item in items) if items else "-")
    st.markdown("**Skills Required**")
    skills = vacancy["skills_required"]
    st.markdown(" ".join(f":blue-badge[{skill}]" for skill in skills) if skills else "-")


def manage(vacancy: dict[str, Any]) -> None:
    """Deactivate/reactivate or permanently delete a vacancy (shown at the top of the dialog)."""
    job_id, title = vacancy["job_id"], vacancy["title"]
    status_column, delete_column, _ = st.columns([1.3, 1.1, 2])
    with status_column:
        if vacancy["status"] == "open":
            if st.button(
                "Nonaktifkan lowongan",
                icon=":material/pause_circle:",
                key="close",
                width="stretch",
                help="Lowongan tetap tampil, tetapi tidak menerima CV baru.",
            ):
                store.set_status(job_id, "closed")
                ui.flash(f"Lowongan {job_id} — {title} dinonaktifkan.")
                st.rerun()
        elif st.button(
            "Aktifkan kembali", icon=":material/play_circle:", key="reopen", width="stretch"
        ):
            store.set_status(job_id, "open")
            ui.flash(f"Lowongan {job_id} — {title} diaktifkan kembali.")
            st.rerun()

    with delete_column.popover("Hapus lowongan", icon=":material/delete:", width="stretch"):
        applicants = analysis.count_applicants(job_id)
        st.markdown(
            f"Hapus **{title}** beserta **{applicants} CV** dan hasil analisisnya? "
            "Tindakan ini tidak bisa dibatalkan."
        )
        confirm = st.checkbox("Ya, saya yakin", key="confirm_delete")
        if st.button(
            "Hapus permanen",
            icon=":material/delete_forever:",
            type="primary",
            disabled=not confirm,
            key="delete",
        ):
            store.delete_vacancy(job_id)
            analysis.delete_job_data(job_id)
            ui.flash(f"Lowongan {job_id} — {title} dihapus.")
            st.rerun()


def open_upload(job_id: str) -> None:
    st.session_state[config.STATE_JOB_ID] = job_id
    st.switch_page(ui.PAGE_UPLOAD_CV)


def render_card(vacancy: dict[str, Any]) -> None:
    job_id = vacancy["job_id"]
    with st.container(border=True, key=f"card_{job_id}"):
        title_column, badge_column = st.columns([4, 1], vertical_alignment="center")
        title_column.markdown(f"**{vacancy['title']}**")
        with badge_column:
            if vacancy["status"] == "open":
                st.badge("active", color="green")
            else:
                st.badge("nonaktif", color="gray")
        st.caption(
            f":material/location_on: {vacancy['location']}  \n"
            f":material/work: {vacancy['employment_type']}  \n"
            f":material/group: Total Applicants: {analysis.count_applicants(job_id)}"
        )
        details_column, upload_column = st.columns(2)
        if details_column.button("Show Details", key=f"details_{job_id}", width="stretch"):
            show_details(vacancy)
        if upload_column.button(
            "Upload CV",
            icon=":material/upload:",
            key=f"upload_{job_id}",
            width="stretch",
            disabled=vacancy["status"] != "open",
            help=None if vacancy["status"] == "open" else "Lowongan nonaktif",
        ):
            open_upload(job_id)


def main() -> None:
    ui.page_header("Job Vacancies", "Manage your job postings and analyze candidates")

    _, create_column, profile_column, _ = st.columns([1.4, 1.3, 1.3, 1.4])
    if create_column.button("Create New Vacancy", icon=":material/add:", width="stretch"):
        st.switch_page(ui.PAGE_CREATE_VACANCY)
    if profile_column.button("Company Profile", icon=":material/apartment:", width="stretch"):
        st.switch_page(ui.PAGE_COMPANY_PROFILE)

    st.divider()
    ui.show_flash()

    vacancies = list_vacancies()
    if not vacancies:
        st.info("Belum ada lowongan. Klik **Create New Vacancy** untuk menambahkan.")
        return
    for start in range(0, len(vacancies), COLUMNS):
        columns = st.columns(COLUMNS)
        for column, vacancy in zip(columns, vacancies[start : start + COLUMNS], strict=False):
            with column:
                render_card(vacancy)


main()