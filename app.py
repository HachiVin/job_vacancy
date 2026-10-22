"""Entry point: page setup and navigation. Run with ``streamlit run app.py``."""

import streamlit as st
from dotenv import load_dotenv

from recruitment import config, ui

load_dotenv()  # Local development only; on Streamlit Cloud use Secrets.

st.set_page_config(page_title=config.APP_TITLE, page_icon=":material/work:", layout="wide")

pages = [
    st.Page(ui.PAGE_DASHBOARD, title="Job Vacancies", icon=":material/work:", default=True),
    st.Page(ui.PAGE_CREATE_VACANCY, title="Create Vacancy"),
    st.Page(ui.PAGE_COMPANY_PROFILE, title="Company Profile"),
    st.Page(ui.PAGE_UPLOAD_CV, title="Upload CV"),
]
page = st.navigation(pages, position="hidden")
ui.apply_theme()
page.run()
