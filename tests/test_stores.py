import json

import pytest

from recruitment import company, config, vacancies
from tests.conftest import write_vacancy


# --- vacancies ----------------------------------------------------------------------------
def test_bundled_vacancies_load_and_are_scoring_ready():
    loaded = vacancies.list_vacancies()
    assert len(loaded) == 7
    assert all(v["is_scoring_ready"] for v in loaded)
    assert all(v["responsibilities"] and v["requirements"] for v in loaded)


def test_vacancies_are_sorted_newest_first():
    created = [v["created_at"] for v in vacancies.list_vacancies()]
    assert created == sorted(created, reverse=True)


def test_invalid_and_corrupt_files_are_skipped():
    (config.VACANCIES_DIR / "broken.json").write_text("{rusak", encoding="utf-8")
    (config.VACANCIES_DIR / "no-title.json").write_text(
        json.dumps({"job_id": "X", "created_at": "2025-01-01"}), encoding="utf-8"
    )
    assert len(vacancies.list_vacancies()) == 7


def test_normalize_fills_defaults_and_flags_scoring_readiness():
    vacancy = vacancies.normalize(
        {"job_id": "J", "title": "T", "created_at": "2025-01-01", "skills_required": [" ", "SQL "]}
    )
    assert vacancy["skills_required"] == ["SQL"]
    assert vacancy["location"] == "-"
    assert vacancy["is_scoring_ready"] is True
    assert (
        vacancies.normalize({"job_id": "J", "title": "T", "created_at": "x"})["is_scoring_ready"]
        is False
    )


@pytest.mark.parametrize(
    ("vacancy", "problem"),
    [
        ({"title": "T", "created_at": "x"}, "job_id"),
        ({"job_id": "J", "created_at": "x"}, "title"),
        ({"job_id": "J", "title": "T", "created_at": "x", "status": "draft"}, "status"),
        ({"job_id": "J", "title": "T", "created_at": "x", "skills_required": "SQL"}, "list"),
    ],
)
def test_validate_reports_problems(vacancy, problem):
    assert any(problem in error for error in vacancies.validate(vacancy))


def test_get_vacancy_by_id():
    assert vacancies.get_vacancy("JOB-2025-002")["title"] == "Data Analyst Intern"
    assert vacancies.get_vacancy("JOB-0000-000") is None


def test_next_job_id_continues_the_sequence_per_year():
    ids = ["JOB-2026-001", "JOB-2026-009", "JOB-2025-050", "LAIN"]
    assert vacancies.next_job_id(ids, year=2026) == "JOB-2026-010"
    assert vacancies.next_job_id(ids, year=2027) == "JOB-2027-001"


def test_save_vacancy_writes_a_file_that_loads_back(tmp_path):
    path = vacancies.save_vacancy(
        {"job_id": "JOB-2026-001", "title": "QA", "is_scoring_ready": True}, tmp_path
    )
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert path.name == "JOB-2026-001.json"
    assert "is_scoring_ready" not in saved
    assert saved["created_at"] and saved["updated_at"]
    assert vacancies.get_vacancy("JOB-2026-001", tmp_path)["title"] == "QA"


def test_save_vacancy_rejects_invalid_data(tmp_path):
    with pytest.raises(ValueError, match="title"):
        vacancies.save_vacancy({"job_id": "JOB-2026-001", "title": ""}, tmp_path)
    with pytest.raises(ValueError):
        vacancies.save_vacancy({"job_id": "../evil", "title": "X"}, tmp_path)


def test_write_vacancy_helper(isolated_data):
    write_vacancy(config.VACANCIES_DIR)
    assert vacancies.get_vacancy("JOB-2026-001")["skills_required"][0] == "Python"


# --- company profile ----------------------------------------------------------------------
def test_missing_profile_loads_empty():
    assert company.load_profile() == company.empty_profile()


def test_profile_round_trip_renumbers_ids_and_keeps_weights():
    company.save_profile(
        {
            "company_name": " PT Contoh ",
            "company_narrative": "Narasi",
            "company_values": [
                {"name": "Integrity", "description": "d", "weight": 33.33},
                {"name": "", "description": "dibuang", "weight": 50},
                {"name": "Innovation", "description": "d", "weight": 33.33},
                {"name": "Teamwork", "description": "d", "weight": 33.34},
            ],
        }
    )
    profile = company.load_profile()
    assert profile["company_name"] == "PT Contoh"
    assert [v["id"] for v in profile["company_values"]] == ["val_01", "val_02", "val_03"]
    assert [v["weight"] for v in profile["company_values"]] == [33.33, 33.33, 33.34]


def test_whole_number_weights_are_stored_as_integers():
    assert company.clean_values([{"name": "A", "weight": 50.0}])[0]["weight"] == 50


@pytest.mark.parametrize(
    ("weights", "valid"), [([50, 50], True), ([33.33, 33.33, 33.34], True), ([50, 40], False)]
)
def test_weights_must_total_100(weights, valid):
    values = [{"name": f"v{i}", "weight": w} for i, w in enumerate(weights)]
    assert company.weights_are_valid(values) is valid


def test_empty_values_are_not_valid():
    assert not company.weights_are_valid([])


@pytest.mark.parametrize(
    ("profile", "message"),
    [
        ({"company_name": "", "company_values": [{"name": "A", "weight": 100}]}, "Nama"),
        ({"company_name": "PT", "company_values": [{"name": "A", "weight": 90}]}, "100%"),
    ],
)
def test_invalid_profile_is_not_saved(profile, message):
    with pytest.raises(ValueError, match=message):
        company.save_profile(profile)
    assert not config.COMPANY_PROFILE_PATH.exists()


def test_non_numeric_weight_counts_as_zero():
    assert company.clean_values([{"name": "A", "weight": "banyak"}])[0]["weight"] == 0


# --- deactivate / delete --------------------------------------------------------------------
def test_vacancy_can_be_closed_and_reopened():
    vacancies.set_status("JOB-2025-002", "closed")
    closed = vacancies.get_vacancy("JOB-2025-002")
    assert closed["status"] == "closed"
    vacancies.set_status("JOB-2025-002", "open")
    assert vacancies.get_vacancy("JOB-2025-002")["status"] == "open"


@pytest.mark.parametrize(("job_id", "status"), [("JOB-0000-000", "closed"), ("JOB-2025-002", "x")])
def test_set_status_rejects_unknown_vacancy_or_status(job_id, status):
    with pytest.raises(ValueError):
        vacancies.set_status(job_id, status)


def test_delete_vacancy_removes_it_and_its_candidate_data():
    from recruitment import analysis

    analysis.save_results("JOB-2025-002", [{"candidate_file": "a.pdf"}])
    folder = config.UPLOADS_DIR / "JOB-2025-002"
    folder.mkdir(parents=True)
    (folder / "a.pdf").write_bytes(b"%PDF")

    vacancies.delete_vacancy("JOB-2025-002")
    analysis.delete_job_data("JOB-2025-002")

    assert vacancies.get_vacancy("JOB-2025-002") is None
    assert analysis.load_results("JOB-2025-002") == []
    assert not folder.exists()
    assert len(vacancies.list_vacancies()) == 6


def test_delete_rejects_unsafe_ids():
    with pytest.raises(ValueError):
        vacancies.delete_vacancy("../JOB-2025-002")