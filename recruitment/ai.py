"""Optional AI assistant (OpenRouter): draft job details and company values as JSON.

Only free models are used (IDs ending in ``:free``, or ``openrouter/free``). Every failure is
raised as ``AIError`` with a readable message, so the pages can fall back to manual input.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

import requests

from recruitment import config


class AIError(Exception):
    """The AI call failed or returned something unusable."""


@dataclass(frozen=True)
class AISettings:
    api_key: str
    model: str


_STATUS_HINTS = {
    401: "API key tidak valid atau sudah dicabut.",
    402: "Kredit OpenRouter tidak mencukupi atau saldo akun negatif.",
    404: "Model tidak ditemukan. Periksa OPENROUTER_MODEL.",
    429: "Batas request model gratis tercapai atau provider sedang penuh. Coba lagi nanti.",
}

JOB_SYSTEM_PROMPT = """
You are an HR Talent Acquisition Specialist with strong expertise in recruitment,
job profiling, competency mapping, and hiring standards.

Return ONLY this JSON structure:

{
  "role_title": "",
  "job_description": [""],
  "job_requirement": {
    "background": [""],
    "work_experience": [""],
    "project_experience": [""]
  },
  "skills": [""]
}

Rules:
- Job description max 7 bullets.
- Background max 3 bullets.
- Work experience max 5 bullets.
- Project experience max 5 bullets.
- Skills max 10 bullets, one-word simple skills.
- JSON only, no explanations.
""".strip()

VALUES_SYSTEM_PROMPT = """
You are an expert HR analyst. Extract company values from company narrative.
Return ONLY valid JSON. Weight total must be 100.
Format:
{
  "name": "",
  "values": [
    {
      "id": "val_01",
      "name": "",
      "description": "",
      "weight": 20
    }
  ]
}
""".strip()


def is_free_model(model: str) -> bool:
    return model.endswith(":free") or model == config.FREE_ROUTER_MODEL


def resolve_settings(
    env: Mapping[str, str], secrets_section: Mapping[str, Any] | None = None
) -> AISettings | None:
    """Environment variables win over the ``[openrouter]`` secrets section.

    On Streamlit Cloud, top-level secrets such as ``OPENROUTER_API_KEY`` are exposed as
    environment variables too, so either secrets layout works.
    """
    section = secrets_section or {}
    api_key = (env.get("OPENROUTER_API_KEY") or section.get("api_key") or "").strip()
    if not api_key:
        return None
    model = (env.get("OPENROUTER_MODEL") or section.get("model") or config.DEFAULT_MODEL).strip()
    return AISettings(api_key=api_key, model=model)


def _send(settings: AISettings, payload: dict[str, Any]) -> requests.Response:
    """The single network call; tests replace this function."""
    return requests.post(
        config.OPENROUTER_URL,
        headers={"Authorization": f"Bearer {settings.api_key}", "Content-Type": "application/json"},
        json=payload,
        timeout=config.AI_TIMEOUT_SECONDS,
    )


def _error_message(response: requests.Response) -> str:
    hint = _STATUS_HINTS.get(response.status_code)
    if hint:
        return f"{hint} (HTTP {response.status_code})"
    try:
        detail = response.json().get("error", {}).get("message", "")
    except (ValueError, AttributeError):
        detail = ""
    return f"HTTP {response.status_code}: {detail or response.reason or 'permintaan ditolak'}"


def _content_text(content: object) -> str:
    """Message content is a string, or a list of ``{"text": ...}`` parts for some models."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(p.get("text", "") for p in content if isinstance(p, dict))
    return ""


def parse_json_object(text: str) -> dict[str, Any]:
    """Parse a JSON object from a model reply, tolerating ```json fences and stray prose."""
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.IGNORECASE)
    candidates = [cleaned]
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if 0 <= start < end:
        candidates.append(cleaned[start : end + 1])
    for candidate in candidates:
        try:
            data = json.loads(candidate)
        except ValueError:
            continue
        if isinstance(data, dict):
            return data
    raise AIError("Balasan AI bukan JSON yang valid. Coba generate ulang atau isi manual.")


def chat_json(settings: AISettings, system_prompt: str, user_prompt: str) -> dict[str, Any]:
    """Send one chat completion and return the JSON object in the reply."""
    if not is_free_model(settings.model):
        raise AIError(
            f"Model '{settings.model}' bukan model gratis. Gunakan ID yang berakhiran ':free' "
            f"atau '{config.FREE_ROUTER_MODEL}'."
        )
    payload = {
        "model": settings.model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    try:
        response = _send(settings, payload)
    except requests.Timeout as exc:
        raise AIError("AI tidak merespons (timeout). Coba lagi nanti.") from exc
    except requests.RequestException as exc:
        raise AIError("Tidak dapat terhubung ke OpenRouter. Periksa koneksi internet.") from exc

    if not response.ok:
        raise AIError(_error_message(response))
    try:
        body = response.json()
        content = body["choices"][0]["message"].get("content")
    except (ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
        raise AIError("Format balasan OpenRouter tidak dikenali.") from exc
    text = _content_text(content).strip()
    if not text:
        raise AIError("AI mengembalikan jawaban kosong. Coba generate ulang.")
    return parse_json_object(text)


def _strings(value: object) -> list[str]:
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list):
        return []
    return [str(item).strip() for item in value if str(item).strip()]


def generate_job_details(settings: AISettings, story: str) -> dict[str, Any]:
    """Recruiter notes -> {title, responsibilities, background, work/project experience, skills}."""
    user_prompt = (
        f'Recruiter / Client Notes:\n"""{story}"""\n\n'
        "Convert this into structured job details using the JSON schema."
    )
    data = chat_json(settings, JOB_SYSTEM_PROMPT, user_prompt)
    requirement = data.get("job_requirement")
    requirement = requirement if isinstance(requirement, dict) else {}
    draft = {
        "title": str(data.get("role_title") or "").strip(),
        "responsibilities": _strings(data.get("job_description")),
        "background": _strings(requirement.get("background")),
        "work_experience": _strings(requirement.get("work_experience")),
        "project_experience": _strings(requirement.get("project_experience")),
        "skills": _strings(data.get("skills")),
    }
    if not any(draft.values()):
        raise AIError("AI tidak mengembalikan detail lowongan. Coba perjelas job story.")
    return draft


def generate_company_values(
    settings: AISettings, company_name: str, narrative: str
) -> list[dict[str, Any]]:
    """Company narrative -> list of {name, description, weight}."""
    user_prompt = (
        f'Company Name: {company_name}\n\nCompany Narrative:\n"""{narrative}"""\n\n'
        "Generate 3-6 company values.\nTotal weight must be 100.\nReturn ONLY JSON."
    )
    data = chat_json(settings, VALUES_SYSTEM_PROMPT, user_prompt)
    rows = data.get("values")
    values = []
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict) or not str(row.get("name") or "").strip():
            continue
        try:
            weight = float(row.get("weight") or 0)
        except (TypeError, ValueError):
            weight = 0.0
        values.append(
            {
                "name": str(row["name"]).strip(),
                "description": str(row.get("description") or "").strip(),
                "weight": weight,
            }
        )
    if not values:
        raise AIError("AI tidak mengembalikan company values. Coba perjelas narasi perusahaan.")
    return values
