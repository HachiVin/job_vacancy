"""Streamlit helpers shared by the pages: theme, headers, navigation and AI settings."""

from __future__ import annotations

import os

import streamlit as st

from recruitment import ai, config

PAGE_DASHBOARD = "views/dashboard.py"
PAGE_CREATE_VACANCY = "views/create_vacancy.py"
PAGE_COMPANY_PROFILE = "views/company_profile.py"
PAGE_UPLOAD_CV = "views/upload_cv.py"

_CSS = """
<style>
.stApp { background-color: #f8f9fa; }
.block-container { padding-top: 2rem; max-width: 1200px; }
h1 { text-align: center; font-weight: 800 !important; color: #111 !important; }
.page-subtitle { text-align: center; color: #6b7280; font-size: 1.15rem; margin-top: -0.6rem; }
div[class*="st-key-card_"] {
    background: #ffffff; border-radius: 14px;
    box-shadow: 0 2px 6px rgba(0, 0, 0, 0.04);
    transition: transform 0.2s ease, box-shadow 0.2s ease;
}
div[class*="st-key-card_"]:hover {
    transform: translateY(-3px); box-shadow: 0 6px 14px rgba(0, 0, 0, 0.08);
}
[data-testid="stHeaderActionElements"] { display: none; }
div[class*="st-key-hero"] {
    background: #ffffff; border-radius: 20px; padding: 1.5rem 2.5rem 1rem;
    box-shadow: 0 15px 35px rgba(0, 0, 0, 0.08);
}
</style>
"""


def apply_theme() -> None:
    st.markdown(_CSS, unsafe_allow_html=True)


def page_header(title: str, subtitle: str | None = None) -> None:
    st.title(title)
    if subtitle:
        st.markdown(f'<p class="page-subtitle">{_escape(subtitle)}</p>', unsafe_allow_html=True)


def back_button(key: str = "back") -> None:
    if st.button("Back", icon=":material/arrow_back:", key=key):
        st.switch_page(PAGE_DASHBOARD)


def flash(message: str) -> None:
    """Show ``message`` once on the next page that calls ``show_flash``."""
    st.session_state[config.STATE_FLASH] = message


def show_flash() -> None:
    message = st.session_state.pop(config.STATE_FLASH, None)
    if message:
        st.success(message)


def ai_settings() -> ai.AISettings | None:
    """AI settings from the environment / .env or from ``[openrouter]`` in Streamlit secrets."""
    try:
        section = dict(st.secrets["openrouter"])
    except (KeyError, FileNotFoundError, TypeError, ValueError):
        section = None
    return ai.resolve_settings(os.environ, section)


def _escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
