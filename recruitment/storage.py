"""Small JSON file helpers shared by the stores."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

_SAFE_ID = re.compile(r"^[A-Za-z0-9_-]+$")


def read_json(path: Path) -> Any | None:
    """Return the parsed file, or None when it is missing or not valid JSON."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def write_json(path: Path, data: Any) -> None:
    """Write ``data`` atomically, so a crash never leaves a half-written file behind."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


def require_safe_id(value: str) -> str:
    """Reject ids that could escape their folder when used as a file name."""
    value = str(value).strip()
    if not _SAFE_ID.match(value):
        raise ValueError(f"ID tidak valid: {value!r}")
    return value
