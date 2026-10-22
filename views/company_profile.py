"""Company Profile: name, narrative and weighted company values (optional AI draft)."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from recruitment import ai, company, ui

VALUES_KEY = "company_values_draft"
VERSION_KEY = "company_values_version"  # bumped to reset the editor to a new set of values
LOADED_KEY = "company_profile_loaded"


def load_into_state() -> None:
    """Fill the form from the saved profile once per session."""
    if st.session_state.get(LOADED_KEY):
        return
    profile = company.load_profile()
    st.session_state["company_name"] = profile["company_name"]
    st.session_state["company_narrative"] = profile["company_narrative"]
    st.session_state[VALUES_KEY] = profile["company_values"]
    st.session_state[VERSION_KEY] = 0
    st.session_state[LOADED_KEY] = True


def values_editor(values: list[dict], version: int) -> list[dict]:
    frame = pd.DataFrame(
        [
            {
                "name": v.get("name", ""),
                "description": v.get("description", ""),
                "weight": float(v.get("weight") or 0),
            }
            for v in values
        ],
        columns=["name", "description", "weight"],
    ).astype({"name": "string", "description": "string", "weight": "float"})
    edited = st.data_editor(
        frame,
        num_rows="dynamic",
        hide_index=True,
        width="stretch",
        column_config={
            "name": st.column_config.TextColumn("Value Name", width="medium"),
            "description": st.column_config.TextColumn("Description", width="large"),
            "weight": st.column_config.NumberColumn(
                "Weight (%)", min_value=0.0, max_value=100.0, step=0.01, format="%.2f"
            ),
        },
        key=f"values_editor_{version}",
    )
    rows = edited.fillna({"name": "", "description": "", "weight": 0.0}).to_dict("records")
    return company.clean_values(rows)


def generate(settings: ai.AISettings | None) -> None:
    name = st.session_state.get("company_name", "").strip()
    narrative = st.session_state.get("company_narrative", "").strip()
    if settings is None:
        st.warning("AI belum aktif (OPENROUTER_API_KEY belum diatur). Isi tabel secara manual.")
        return
    if not narrative:
        st.warning("Tulis narasi perusahaan terlebih dahulu.")
        return
    with st.spinner("AI sedang menyusun company values..."):
        try:
            values = ai.generate_company_values(settings, name, narrative)
        except ai.AIError as exc:
            st.error(f"Gagal generate: {exc}")
            return
    st.session_state[VALUES_KEY] = values
    st.session_state[VERSION_KEY] += 1
    st.rerun()


def main() -> None:
    ui.back_button()
    ui.page_header("Company Profile")
    load_into_state()
    ui.show_flash()

    st.subheader("Basic Information")
    st.text_input("Company Name", key="company_name")
    st.text_area("Company Narrative (used for AI)", key="company_narrative", height=150)
    if st.button("Generate Company Values (AI)", icon=":material/auto_awesome:"):
        generate(ui.ai_settings())

    st.divider()
    st.subheader("Company Values")
    st.caption("AI bisa mengisi otomatis, atau tambah/ubah baris manual. Total bobot = 100%.")
    values = values_editor(st.session_state[VALUES_KEY], st.session_state[VERSION_KEY])

    total = company.total_weight(values)
    valid = company.weights_are_valid(values)
    st.progress(min(total, 100) / 100, text=f"Total weight: {total:g}%")
    if values and not valid:
        st.warning(f"Total bobot {total:g}% — harus tepat 100% sebelum disimpan.")

    save = st.button(
        "Save Company Settings", icon=":material/save:", type="primary", disabled=not valid
    )
    if save:
        try:
            company.save_profile(
                {
                    "company_name": st.session_state["company_name"],
                    "company_narrative": st.session_state["company_narrative"],
                    "company_values": values,
                }
            )
        except ValueError as exc:
            st.error(str(exc))
            return
        st.session_state[VALUES_KEY] = values
        st.session_state[VERSION_KEY] += 1
        ui.flash("Company profile tersimpan.")
        st.rerun()


main()
