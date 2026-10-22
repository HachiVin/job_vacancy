"""Company profile store: name, narrative and weighted company values (weights total 100)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from recruitment import config
from recruitment.storage import read_json, write_json

WEIGHT_TOLERANCE = 0.01


def empty_profile() -> dict[str, Any]:
    return {"company_name": "", "company_narrative": "", "company_values": []}


def load_profile(path: Path | None = None) -> dict[str, Any]:
    data = read_json(path or config.COMPANY_PROFILE_PATH)
    if not isinstance(data, dict):
        return empty_profile()
    profile = {**empty_profile(), **data}
    if not isinstance(profile["company_values"], list):
        profile["company_values"] = []
    return profile


def clean_values(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Drop rows without a name, coerce weights to numbers and renumber the ids."""
    values = []
    for row in rows:
        name = str(row.get("name") or "").strip()
        if not name:
            continue
        try:
            weight = float(row.get("weight") or 0)
        except (TypeError, ValueError):
            weight = 0.0
        values.append(
            {
                "id": f"val_{len(values) + 1:02d}",
                "name": name,
                "description": str(row.get("description") or "").strip(),
                "weight": int(weight) if weight.is_integer() else round(weight, 2),
            }
        )
    return values


def total_weight(values: list[dict[str, Any]]) -> float:
    return round(sum(float(v.get("weight") or 0) for v in values), 2)


def weights_are_valid(values: list[dict[str, Any]]) -> bool:
    return bool(values) and abs(total_weight(values) - 100) <= WEIGHT_TOLERANCE


def save_profile(profile: dict[str, Any], path: Path | None = None) -> Path:
    name = str(profile.get("company_name") or "").strip()
    values = clean_values(profile.get("company_values") or [])
    if not name:
        raise ValueError("Nama perusahaan wajib diisi.")
    if not weights_are_valid(values):
        raise ValueError(f"Total bobot harus 100% (sekarang {total_weight(values)}%).")
    target = path or config.COMPANY_PROFILE_PATH
    write_json(
        target,
        {
            "company_name": name,
            "company_narrative": str(profile.get("company_narrative") or "").strip(),
            "company_values": values,
        },
    )
    return target
