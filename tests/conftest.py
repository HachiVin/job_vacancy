import json
import shutil
from pathlib import Path

import pytest
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from recruitment import config

BUNDLED_VACANCIES = Path(__file__).resolve().parents[1] / "data" / "vacancies"


@pytest.fixture(autouse=True)
def isolated_data(monkeypatch, tmp_path):
    """Every test works on a private copy of the data folder and never sees a real API key."""
    data = tmp_path / "data"
    shutil.copytree(BUNDLED_VACANCIES, data / "vacancies")
    monkeypatch.setattr(config, "VACANCIES_DIR", data / "vacancies")
    monkeypatch.setattr(config, "RESULTS_DIR", data / "analysis_results")
    monkeypatch.setattr(config, "UPLOADS_DIR", data / "uploads")
    monkeypatch.setattr(config, "COMPANY_PROFILE_PATH", data / "company_profile.json")
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_MODEL", raising=False)
    monkeypatch.setattr("dotenv.load_dotenv", lambda *args, **kwargs: False)
    return data


def make_pdf(*lines: str) -> bytes:
    """A one-page PDF containing ``lines`` as text (no lines = a page without any text)."""
    from io import BytesIO

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    y = 800
    for line in lines:
        pdf.drawString(72, y, line)
        y -= 18
    if not lines:
        pdf.rect(72, 600, 200, 100)
    pdf.save()
    return buffer.getvalue()


def write_vacancy(directory: Path, **fields) -> dict:
    vacancy = {
        "job_id": "JOB-2026-001",
        "title": "Data Scientist",
        "status": "open",
        "created_at": "2026-01-05T09:00:00+07:00",
        "skills_required": ["Python", "SQL", "Machine Learning", "Tableau"],
        **fields,
    }
    directory.mkdir(parents=True, exist_ok=True)
    (directory / f"{vacancy['job_id']}.json").write_text(json.dumps(vacancy), encoding="utf-8")
    return vacancy
