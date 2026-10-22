"""CV analysis pipeline and its storage.

PDF -> text -> rule-based score -> result record. Uploaded files go to
``data/uploads/<job_id>/`` and results to ``data/analysis_results/<job_id>.json`` (a list with
one record per candidate file).
"""

from __future__ import annotations

import re
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

from recruitment import config
from recruitment.cv_parser import extract_text, normalize_text
from recruitment.scoring import score_cv
from recruitment.storage import read_json, require_safe_id, write_json


def safe_filename(name: str) -> str:
    """Keep only the base name and safe characters; always end in .pdf."""
    stem = Path(name.replace("\\", "/")).stem
    stem = re.sub(r"[^A-Za-z0-9._ -]+", "_", stem).strip(" ._") or "cv"
    return f"{stem}.pdf"


def results_path(job_id: str, directory: Path | None = None) -> Path:
    return (directory or config.RESULTS_DIR) / f"{require_safe_id(job_id)}.json"


def load_results(job_id: str, directory: Path | None = None) -> list[dict[str, Any]]:
    data = read_json(results_path(job_id, directory))
    if not isinstance(data, list):
        return []
    return [item for item in data if isinstance(item, dict)]


def save_results(job_id: str, results: list[dict[str, Any]], directory: Path | None = None) -> None:
    write_json(results_path(job_id, directory), results)


def count_applicants(job_id: str, directory: Path | None = None) -> int:
    return len(load_results(job_id, directory))


def merge_results(
    existing: list[dict[str, Any]], new: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Re-uploading a file with the same name replaces that candidate's previous result."""
    by_file = {item.get("candidate_file"): item for item in existing}
    for item in new:
        by_file[item["candidate_file"]] = item
    return list(by_file.values())


def analyze_cv(
    vacancy: dict[str, Any],
    filename: str,
    data: bytes,
    uploads_dir: Path | None = None,
) -> dict[str, Any]:
    """Score one CV against ``vacancy``, store the PDF and return the result record.

    Raises ``CVReadError`` for unreadable PDFs and ``ValueError`` when the vacancy has no
    required skills; nothing is stored in either case.
    """
    text = normalize_text(extract_text(data))
    score = score_cv(text, vacancy["skills_required"])

    job_id = require_safe_id(vacancy["job_id"])
    stored_name = safe_filename(filename)
    target = (uploads_dir or config.UPLOADS_DIR) / job_id / stored_name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)

    return {
        "candidate_file": stored_name,
        "stored_file": f"uploads/{job_id}/{stored_name}",
        "analyzed_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "skill_score": score.skill_score,
        "total_score": score.total_score,
        "category": score.category,
        "matched_skills": score.matched_skills,
        "missing_skills": score.missing_skills,
    }


def delete_job_data(
    job_id: str, results_dir: Path | None = None, uploads_dir: Path | None = None
) -> None:
    """Delete a vacancy's analysis results and uploaded CVs."""
    results_path(job_id, results_dir).unlink(missing_ok=True)
    shutil.rmtree((uploads_dir or config.UPLOADS_DIR) / require_safe_id(job_id), ignore_errors=True)