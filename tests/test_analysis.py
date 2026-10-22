import json

import pytest

from recruitment import analysis, config
from recruitment.cv_parser import CVReadError, extract_text, normalize_text
from tests.conftest import make_pdf

VACANCY = {"job_id": "JOB-2026-001", "skills_required": ["Python", "SQL", "Tableau", "Excel"]}


# --- PDF text extraction ------------------------------------------------------------------
def test_text_is_extracted_from_a_pdf():
    text = extract_text(make_pdf("Rina Wijaya", "Skills: Python, SQL"))
    assert "Rina Wijaya" in text
    assert "Python, SQL" in text


def test_normalize_text_folds_case_and_whitespace():
    assert normalize_text("  Python\n\n  SQL\tEXCEL ") == "python sql excel"


@pytest.mark.parametrize("data", [b"", b"bukan pdf", b"%PDF-1.4 rusak"])
def test_invalid_pdf_is_reported(data):
    with pytest.raises(CVReadError, match="bukan PDF"):
        extract_text(data)


def test_pdf_without_text_is_reported_as_scanned():
    with pytest.raises(CVReadError, match="scan"):
        extract_text(make_pdf())


# --- analyze_cv ---------------------------------------------------------------------------
def test_analyze_cv_scores_stores_the_file_and_returns_the_record():
    data = make_pdf("Skills: Python, SQL, Tableau")

    record = analysis.analyze_cv(VACANCY, "CV Rina.pdf", data)

    assert record["candidate_file"] == "CV Rina.pdf"
    assert record["stored_file"] == "uploads/JOB-2026-001/CV Rina.pdf"
    assert record["skill_score"] == 75.0
    assert record["total_score"] == 75.0
    assert record["category"] == config.CATEGORY_RECOMMENDED
    assert record["matched_skills"] == ["Python", "SQL", "Tableau"]
    assert record["missing_skills"] == ["Excel"]
    assert record["analyzed_at"]
    assert (config.UPLOADS_DIR / "JOB-2026-001" / "CV Rina.pdf").read_bytes() == data


def test_unreadable_cv_is_not_stored():
    with pytest.raises(CVReadError):
        analysis.analyze_cv(VACANCY, "scan.pdf", make_pdf())
    assert not (config.UPLOADS_DIR / "JOB-2026-001").exists()


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("cv.pdf", "cv.pdf"),
        ("../../etc/passwd", "passwd.pdf"),
        ("C:\\Users\\ACER\\cv budi.PDF", "cv budi.pdf"),
        ("cv<script>.pdf", "cv_script.pdf"),
        ("....pdf", "cv.pdf"),
    ],
)
def test_uploaded_file_names_are_made_safe(name, expected):
    assert analysis.safe_filename(name) == expected


@pytest.mark.parametrize("job_id", ["../x", "JOB/1", "", "a b"])
def test_unsafe_job_ids_are_rejected(job_id):
    with pytest.raises(ValueError):
        analysis.results_path(job_id)


# --- results store ------------------------------------------------------------------------
def test_results_round_trip_and_applicant_count():
    results = [{"candidate_file": "a.pdf", "total_score": 50.0}]
    analysis.save_results("JOB-2026-001", results)
    assert analysis.load_results("JOB-2026-001") == results
    assert analysis.count_applicants("JOB-2026-001") == 1
    assert analysis.count_applicants("JOB-2026-999") == 0


@pytest.mark.parametrize("content", ["{rusak", '{"a": 1}', '"teks"'])
def test_corrupt_results_file_is_treated_as_empty(content):
    path = analysis.results_path("JOB-2026-001")
    path.parent.mkdir(parents=True)
    path.write_text(content, encoding="utf-8")
    assert analysis.load_results("JOB-2026-001") == []


def test_reuploading_a_file_replaces_the_previous_result():
    old = [{"candidate_file": "a.pdf", "total_score": 10}, {"candidate_file": "b.pdf"}]
    new = [{"candidate_file": "a.pdf", "total_score": 90}, {"candidate_file": "c.pdf"}]
    merged = analysis.merge_results(old, new)
    assert [r["candidate_file"] for r in merged] == ["a.pdf", "b.pdf", "c.pdf"]
    assert merged[0]["total_score"] == 90


def test_results_file_is_valid_json_list():
    analysis.save_results("JOB-2026-001", [{"candidate_file": "a.pdf"}])
    path = analysis.results_path("JOB-2026-001")
    assert isinstance(json.loads(path.read_text(encoding="utf-8")), list)
    assert not list(path.parent.glob("*.tmp"))
