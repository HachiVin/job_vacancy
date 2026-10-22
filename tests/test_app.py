"""End-to-end tests: the real app (navigation + pages) runs under Streamlit's AppTest."""

import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from recruitment import ai, analysis, company, config, ui, vacancies
from tests.conftest import write_vacancy
from tests.fakes import FakeSend, reply, response

APP = str(Path(__file__).resolve().parents[1] / "app.py")
JOB = {
    "role_title": "Machine Learning Engineer",
    "job_description": ["Train and deploy models"],
    "job_requirement": {
        "background": ["S1 Informatika"],
        "work_experience": ["1 year ML"],
        "project_experience": ["End-to-end ML project"],
    },
    "skills": ["Python", "PyTorch"],
}


def start(page: str | None = None) -> AppTest:
    """Run the app, optionally on another page.

    AppTest reruns the default page after a click unless the page is set with ``switch_page``,
    so tests that interact with a page open it this way (a browser keeps it in the URL).
    """
    app = AppTest.from_file(APP, default_timeout=60)
    if page:
        app.switch_page(page)
    return app.run()


def click(app: AppTest, label: str, nth: int = 0) -> AppTest:
    return [b for b in app.button if b.label == label][nth].click().run()


def texts(elements) -> list[str]:
    return [element.value for element in elements]


@pytest.fixture
def with_ai(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")

    def use(*outcomes) -> FakeSend:
        fake = FakeSend(*outcomes)
        monkeypatch.setattr(ai, "_send", fake)
        return fake

    return use


# --- dashboard ------------------------------------------------------------------------------
def test_dashboard_shows_every_vacancy_with_its_applicant_count():
    analysis.save_results("JOB-2025-002", [{"candidate_file": "a.pdf"}, {"candidate_file": "b"}])
    app = start()

    assert not app.exception
    assert len([b for b in app.button if b.label == "Show Details"]) == 7
    assert any("Total Applicants: 2" in c for c in texts(app.caption))
    assert [b.label for b in app.button][:2] == ["Create New Vacancy", "Company Profile"]


def test_show_details_opens_without_errors():
    app = start()
    app.button(key="details_JOB-2025-002").click().run()
    assert not app.exception


def test_empty_dashboard_explains_what_to_do():
    for path in config.VACANCIES_DIR.glob("*.json"):
        path.unlink()
    app = start()
    assert any("Belum ada lowongan" in i for i in texts(app.info))


def test_upload_cv_button_opens_the_upload_page_for_that_vacancy():
    app = start()
    app = app.button(key="upload_JOB-2025-003").click().run()

    assert not app.exception
    assert app.selectbox[0].value == "JOB-2025-003"
    assert any(b.label == "Process CVs" for b in app.button)


# --- upload CV page -------------------------------------------------------------------------
def test_upload_page_lists_saved_results_best_first_with_download():
    analysis.save_results(
        "JOB-2025-003",
        [
            {
                "candidate_file": "low.pdf",
                "skill_score": 20.0,
                "total_score": 20.0,
                "category": config.CATEGORY_REJECTED,
                "matched_skills": ["Canva"],
                "missing_skills": ["Photoshop"],
                "analyzed_at": "2026-01-02T10:00:00+07:00",
            },
            {
                "candidate_file": "high.pdf",
                "skill_score": 80.0,
                "total_score": 80.0,
                "category": config.CATEGORY_RECOMMENDED,
                "matched_skills": ["Canva"],
                "missing_skills": [],
                "analyzed_at": "2026-01-02T10:05:00+07:00",
            },
        ],
    )
    app = start()
    app = app.button(key="upload_JOB-2025-003").click().run()

    assert any("Hasil Analisis (2 kandidat)" in s for s in texts(app.subheader))
    table = app.dataframe[0].value
    assert list(table["Kandidat"]) == ["high.pdf", "low.pdf"]
    assert list(table["Kategori"]) == [config.CATEGORY_RECOMMENDED, config.CATEGORY_REJECTED]
    assert app.get("download_button")


def test_process_button_is_disabled_until_files_are_chosen():
    app = start()
    app = app.button(key="upload_JOB-2025-003").click().run()
    assert next(b for b in app.button if b.label == "Process CVs").disabled


def test_vacancy_without_skills_cannot_be_scored():
    write_vacancy(config.VACANCIES_DIR, skills_required=[], created_at="2030-01-01T00:00:00")
    app = start()
    app = app.button(key="upload_JOB-2026-001").click().run()

    assert any("belum punya **Skills Required**" in w for w in texts(app.warning))
    assert not any(b.label == "Process CVs" for b in app.button)


# --- create vacancy -------------------------------------------------------------------------
def open_create() -> AppTest:
    return start(ui.PAGE_CREATE_VACANCY)


def test_generate_without_api_key_asks_for_manual_input():
    app = open_create()
    app.text_area[0].input("Butuh ML engineer")
    app = click(app, "Generate Job Details")
    assert any("AI belum aktif" in w for w in texts(app.warning))
    assert not app.exception


def test_generate_and_save_creates_a_vacancy_on_the_dashboard(with_ai):
    fake = with_ai(reply("```json\n" + json.dumps(JOB) + "\n```"))
    app = open_create()
    app.text_area[0].input("Butuh ML engineer untuk tim AI")
    app = click(app, "Generate Job Details")
    assert not app.exception
    assert app.text_input(key="vacancy_title").value == "Machine Learning Engineer"

    app.text_input[0].input("AI Team")  # Department
    app.selectbox[0].select("Full Time")
    app.text_input[1].input("Surakarta")
    app = click(app, "Save Job Vacancy")

    assert not app.exception
    saved = [v for v in vacancies.list_vacancies() if v["title"] == "Machine Learning Engineer"]
    assert len(saved) == 1
    vacancy = saved[0]
    assert vacancy["job_id"].startswith("JOB-")
    assert vacancy["department"] == "AI Team"
    assert vacancy["employment_type"] == "Full Time"
    assert vacancy["location"] == "Surakarta"
    assert vacancy["responsibilities"] == ["Train and deploy models"]
    assert vacancy["requirements"] == ["S1 Informatika", "1 year ML", "End-to-end ML project"]
    assert vacancy["skills_required"] == ["Python", "PyTorch"]
    assert any(vacancy["job_id"] in s for s in texts(app.success))  # flash on the dashboard
    assert len([b for b in app.button if b.label == "Show Details"]) == 8
    assert "Butuh ML engineer" in fake.payloads[0]["messages"][1]["content"]


@pytest.mark.parametrize(
    ("outcome", "message"),
    [(response(429, {}), "Batas request"), (reply("maaf, tidak bisa"), "bukan JSON")],
)
def test_ai_failure_shows_a_message_and_keeps_the_form_usable(with_ai, outcome, message):
    with_ai(outcome)
    app = open_create()
    app.text_area[0].input("Butuh ML engineer")
    app = click(app, "Generate Job Details")

    assert not app.exception
    assert any(message in e for e in texts(app.error))
    assert any(b.label == "Save Job Vacancy" for b in app.button)


def test_saving_without_a_title_is_refused():
    app = click(open_create(), "Save Job Vacancy")
    assert any("Role Title wajib" in e for e in texts(app.error))
    assert len(vacancies.list_vacancies()) == 7


# --- company profile ------------------------------------------------------------------------
def open_profile() -> AppTest:
    return start(ui.PAGE_COMPANY_PROFILE)


def test_saved_profile_is_loaded_into_the_form():
    company.save_profile(
        {"company_name": "PT Contoh", "company_values": [{"name": "Integrity", "weight": 100}]}
    )
    app = open_profile()
    assert app.text_input(key="company_name").value == "PT Contoh"
    assert not next(b for b in app.button if b.label == "Save Company Settings").disabled


def test_ai_values_with_decimal_weights_can_be_saved(with_ai):
    values = [
        {"id": "val_01", "name": "Integrity", "description": "d", "weight": 33.33},
        {"id": "val_02", "name": "Innovation", "description": "d", "weight": 33.33},
        {"id": "val_03", "name": "Teamwork", "description": "d", "weight": 33.34},
    ]
    with_ai(reply(json.dumps({"name": "PT Contoh", "values": values})))
    app = open_profile()
    app.text_input(key="company_name").input("PT Contoh")
    app.text_area(key="company_narrative").input("Kami menjunjung integritas.")
    app = click(app, "Generate Company Values (AI)")
    assert not app.exception

    app = click(app, "Save Company Settings")

    assert not app.exception
    saved = company.load_profile()
    assert saved["company_name"] == "PT Contoh"
    assert [v["weight"] for v in saved["company_values"]] == [33.33, 33.33, 33.34]
    assert any("tersimpan" in s for s in texts(app.success))


def test_save_is_disabled_until_weights_total_100():
    company.save_profile({"company_name": "PT", "company_values": [{"name": "A", "weight": 100}]})
    data = json.loads(config.COMPANY_PROFILE_PATH.read_text(encoding="utf-8"))
    data["company_values"][0]["weight"] = 60
    config.COMPANY_PROFILE_PATH.write_text(json.dumps(data), encoding="utf-8")

    app = open_profile()

    assert next(b for b in app.button if b.label == "Save Company Settings").disabled
    assert any("harus tepat 100%" in w for w in texts(app.warning))


def test_generate_values_without_narrative_asks_for_it(with_ai):
    fake = with_ai(reply("{}"))
    app = click(open_profile(), "Generate Company Values (AI)")
    assert any("narasi" in w for w in texts(app.warning))
    assert fake.payloads == []


def test_dashboard_buttons_open_their_pages():
    assert [t.value for t in click(start(), "Create New Vacancy").title] == ["Create Job Vacancy"]
    assert [t.value for t in click(start(), "Company Profile").title] == ["Company Profile"]


def test_back_button_returns_to_the_dashboard():
    app = click(open_profile(), "Back")
    assert any(b.label == "Create New Vacancy" for b in app.button)


# --- deactivate / delete --------------------------------------------------------------------
def open_details(job_id: str = "JOB-2025-002") -> AppTest:
    return start().button(key=f"details_{job_id}").click().run()


# Clicks inside an st.dialog rerun only the dialog, which AppTest does not support; those clicks
# are checked in a real browser. Here we test what the dialog shows and the resulting state.
def test_show_details_offers_deactivate_and_a_confirmed_delete():
    app = open_details()
    assert app.button(key="close").label == "Nonaktifkan lowongan"
    assert app.button(key="delete").disabled
    assert app.checkbox(key="confirm_delete").value is False


def test_closed_vacancy_offers_reactivation_and_blocks_upload():
    vacancies.set_status("JOB-2025-002", "closed")
    app = open_details()
    assert app.button(key="reopen").label == "Aktifkan kembali"
    assert app.button(key="upload_JOB-2025-002").disabled
    assert not app.button(key="upload_JOB-2025-003").disabled


def test_closed_vacancy_accepts_no_cvs_but_keeps_results():
    vacancies.set_status("JOB-2025-002", "closed")
    analysis.save_results("JOB-2025-002", [{"candidate_file": "a.pdf", "total_score": 50.0}])
    app = AppTest.from_file(APP, default_timeout=60)
    app.session_state[config.STATE_JOB_ID] = "JOB-2025-002"
    app.switch_page(ui.PAGE_UPLOAD_CV)
    app = app.run()

    assert any("nonaktif" in w for w in texts(app.warning))
    assert not any(b.label == "Process CVs" for b in app.button)
    assert len(app.dataframe) == 1