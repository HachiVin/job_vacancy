"""Vacancy store: one JSON file per vacancy in ``data/vacancies/<job_id>.json``.

Schema (required fields): ``job_id``, ``title``, ``created_at``; ``status`` is "open" or
"closed". ``skills_required`` drives CV scoring, so a vacancy without it cannot be scored.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
from pathlib import Path
from typing import Any

from recruitment import config
from recruitment.storage import read_json, require_safe_id, write_json

LIST_FIELDS = ("responsibilities", "requirements", "skills_required", "skills_preferred")

_DEFAULTS: dict[str, Any] = {
    "department": "-",
    "employment_type": "-",
    "location": "-",
    "status": "open",
    "summary": "",
    "responsibilities": [],
    "requirements": [],
    "skills_required": [],
    "skills_preferred": [],
    "experience_min_years": 0,
    "education_min": "-",
}
_COMPUTED = ("is_scoring_ready",)


def validate(vacancy: object) -> list[str]:
    """Return the list of problems; an empty list means the vacancy is valid."""
    if not isinstance(vacancy, dict):
        return ["vacancy must be a JSON object"]
    errors = []
    for key in ("job_id", "title", "created_at"):
        value = vacancy.get(key)
        if not isinstance(value, str) or not value.strip():
            errors.append(f"{key} is required")
    status = vacancy.get("status", "open")
    if not isinstance(status, str) or status.strip().lower() not in ("open", "closed"):
        errors.append("status must be 'open' or 'closed'")
    for key in LIST_FIELDS:
        if not isinstance(vacancy.get(key, []), list):
            errors.append(f"{key} must be a list")
    return errors


def clean_list(values: Iterable[object] | None) -> list[str]:
    """Strip items, drop blanks, keep order."""
    return [str(item).strip() for item in values or [] if str(item).strip()]


def normalize(vacancy: dict[str, Any]) -> dict[str, Any]:
    """Fill defaults, tidy list fields and add ``is_scoring_ready``."""
    out = {**_DEFAULTS, **vacancy}
    for key in LIST_FIELDS:
        out[key] = clean_list(out.get(key))
    out["status"] = str(out.get("status") or "open").strip().lower()
    out.setdefault("updated_at", out["created_at"])
    out["is_scoring_ready"] = bool(out["skills_required"])
    return out


def _directory(directory: Path | None) -> Path:
    return directory or config.VACANCIES_DIR


def _created(vacancy: dict[str, Any]) -> datetime:
    try:
        parsed = datetime.fromisoformat(str(vacancy.get("created_at", "")).replace("Z", "+00:00"))
    except ValueError:
        return datetime.min
    return parsed.replace(tzinfo=None)


def list_vacancies(directory: Path | None = None) -> list[dict[str, Any]]:
    """All valid vacancies, newest first. Unreadable or invalid files are skipped."""
    vacancies = []
    for path in sorted(_directory(directory).glob("*.json")):
        raw = read_json(path)
        if not validate(raw):
            vacancies.append(normalize(raw))
    return sorted(vacancies, key=_created, reverse=True)


def get_vacancy(job_id: str, directory: Path | None = None) -> dict[str, Any] | None:
    return next((v for v in list_vacancies(directory) if v["job_id"] == job_id), None)


def next_job_id(existing_ids: Iterable[str], year: int | None = None) -> str:
    """Next id in the ``JOB-<year>-NNN`` sequence, e.g. JOB-2026-001."""
    year = year or datetime.now().year
    prefix = f"JOB-{year}-"
    tails = (i[len(prefix) :] for i in existing_ids if i.startswith(prefix))
    numbers = [int(tail) for tail in tails if tail.isdigit()]
    return f"{prefix}{max(numbers, default=0) + 1:03d}"


def save_vacancy(vacancy: dict[str, Any], directory: Path | None = None) -> Path:
    """Validate and write a vacancy; sets ``created_at``/``updated_at``."""
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    data = {key: value for key, value in vacancy.items() if key not in _COMPUTED}
    data.setdefault("created_at", now)
    data["updated_at"] = now
    errors = validate(data)
    if errors:
        raise ValueError("Lowongan tidak valid: " + "; ".join(errors))
    path = _directory(directory) / f"{require_safe_id(data['job_id'])}.json"
    write_json(path, data)
    return path


def _path(job_id: str, directory: Path | None) -> Path:
    return _directory(directory) / f"{require_safe_id(job_id)}.json"


def set_status(job_id: str, status: str, directory: Path | None = None) -> None:
    """Open or close a vacancy. A closed vacancy stays listed but accepts no new CVs."""
    if status not in ("open", "closed"):
        raise ValueError("status must be 'open' or 'closed'")
    raw = read_json(_path(job_id, directory))
    if validate(raw):
        raise ValueError(f"Lowongan {job_id} tidak ditemukan.")
    raw["status"] = status
    save_vacancy(raw, directory)


def delete_vacancy(job_id: str, directory: Path | None = None) -> None:
    """Remove the vacancy file (its CVs and results are removed by ``analysis.delete_job_data``)."""
    _path(job_id, directory).unlink(missing_ok=True)