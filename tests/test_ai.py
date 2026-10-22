import json

import pytest
import requests

from recruitment import ai, config
from tests.fakes import FakeSend, reply, response

SETTINGS = ai.AISettings(api_key="sk-or-test", model="openai/gpt-oss-20b:free")

JOB = {
    "role_title": "Data Scientist",
    "job_description": ["Build models", " "],
    "job_requirement": {
        "background": ["S1 Informatika"],
        "work_experience": "1 year Python",
        "project_experience": [],
    },
    "skills": ["Python", "SQL"],
}


def use(monkeypatch, *outcomes) -> FakeSend:
    fake = FakeSend(*outcomes)
    monkeypatch.setattr(ai, "_send", fake)
    return fake


# --- settings -----------------------------------------------------------------------------
def test_no_key_means_ai_is_off():
    assert ai.resolve_settings({}, None) is None
    assert ai.resolve_settings({"OPENROUTER_API_KEY": "  "}, {"api_key": ""}) is None


def test_environment_wins_and_default_model_is_free():
    env = {"OPENROUTER_API_KEY": " sk-env "}
    assert ai.resolve_settings(env, {"api_key": "sk-sec", "model": "x:free"}) == ai.AISettings(
        "sk-env", "x:free"
    )
    assert ai.resolve_settings({}, {"api_key": "sk-sec"}).model == config.DEFAULT_MODEL


@pytest.mark.parametrize(
    ("model", "free"),
    [("openai/gpt-oss-20b:free", True), ("openrouter/free", True), ("openai/gpt-4o", False)],
)
def test_is_free_model(model, free):
    assert ai.is_free_model(model) is free


# --- JSON parsing ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "text",
    [
        '{"a": 1}',
        '```json\n{"a": 1}\n```',
        '```\n{"a": 1}\n```',
        'Here is the JSON:\n{"a": 1}\nHope it helps!',
    ],
)
def test_json_is_found_in_common_reply_shapes(text):
    assert ai.parse_json_object(text) == {"a": 1}


@pytest.mark.parametrize("text", ["tidak ada json", "[1, 2]", '{"a": '])
def test_non_object_replies_are_errors(text):
    with pytest.raises(ai.AIError, match="bukan JSON"):
        ai.parse_json_object(text)


# --- chat_json ----------------------------------------------------------------------------
def test_request_uses_the_configured_free_model(monkeypatch):
    fake = use(monkeypatch, reply('{"ok": true}'))
    assert ai.chat_json(SETTINGS, "system", "user") == {"ok": True}
    (payload,) = fake.payloads
    assert payload["model"] == "openai/gpt-oss-20b:free"
    assert [m["role"] for m in payload["messages"]] == ["system", "user"]


def test_paid_model_is_refused_before_sending(monkeypatch):
    fake = use(monkeypatch, reply("{}"))
    with pytest.raises(ai.AIError, match="bukan model gratis"):
        ai.chat_json(ai.AISettings("sk-or-test", "openai/gpt-4o"), "s", "u")
    assert fake.payloads == []


def test_content_given_as_a_list_of_parts_is_joined(monkeypatch):
    use(monkeypatch, reply([{"type": "text", "text": '{"a": '}, {"type": "text", "text": "1}"}]))
    assert ai.chat_json(SETTINGS, "s", "u") == {"a": 1}


@pytest.mark.parametrize(
    ("outcome", "message"),
    [
        (response(401, {"error": {"message": "No auth"}}), "API key tidak valid"),
        (response(402, {"error": {"message": "credits"}}), "Kredit OpenRouter"),
        (response(404, {}), "Model tidak ditemukan"),
        (response(429, {"error": {"message": "Rate limit"}}), "Batas request"),
        (response(500, {"error": {"message": "upstream down"}}), "HTTP 500: upstream down"),
        (response(503, text="<html>bad gateway</html>"), "HTTP 503"),
        (requests.Timeout(), "timeout"),
        (requests.ConnectionError(), "Tidak dapat terhubung"),
        (response(200, text="bukan json"), "tidak dikenali"),
        (response(200, {"choices": []}), "tidak dikenali"),
        (reply(None), "kosong"),
        (reply("   "), "kosong"),
    ],
)
def test_failures_become_readable_errors(monkeypatch, outcome, message):
    use(monkeypatch, outcome)
    with pytest.raises(ai.AIError, match=message) as caught:
        ai.chat_json(SETTINGS, "s", "u")
    assert SETTINGS.api_key not in str(caught.value)


def test_real_send_uses_a_timeout(monkeypatch):
    seen = {}

    def fake_post(url, **kwargs):
        seen.update(kwargs, url=url)
        return reply('{"a": 1}')

    monkeypatch.setattr(ai.requests, "post", fake_post)
    ai.chat_json(SETTINGS, "s", "u")
    assert seen["url"] == config.OPENROUTER_URL
    assert seen["timeout"] == config.AI_TIMEOUT_SECONDS
    assert seen["headers"]["Authorization"] == "Bearer sk-or-test"


# --- job details --------------------------------------------------------------------------
def test_job_details_are_normalised(monkeypatch):
    fake = use(monkeypatch, reply(json.dumps(JOB)))
    draft = ai.generate_job_details(SETTINGS, "Butuh data scientist")
    assert draft == {
        "title": "Data Scientist",
        "responsibilities": ["Build models"],
        "background": ["S1 Informatika"],
        "work_experience": ["1 year Python"],
        "project_experience": [],
        "skills": ["Python", "SQL"],
    }
    assert "Butuh data scientist" in fake.payloads[0]["messages"][1]["content"]


def test_missing_fields_become_empty_lists_instead_of_crashing(monkeypatch):
    use(monkeypatch, reply('{"role_title": "QA Engineer", "job_requirement": "teks"}'))
    draft = ai.generate_job_details(SETTINGS, "x")
    assert draft["title"] == "QA Engineer"
    assert draft["background"] == [] and draft["skills"] == []


def test_empty_job_details_are_an_error(monkeypatch):
    use(monkeypatch, reply("{}"))
    with pytest.raises(ai.AIError, match="tidak mengembalikan detail"):
        ai.generate_job_details(SETTINGS, "x")


# --- company values -----------------------------------------------------------------------
def test_company_values_keep_decimal_weights(monkeypatch):
    values = {
        "name": "PT",
        "values": [
            {"id": "val_01", "name": "Integrity", "description": "d", "weight": 33.33},
            {"id": "val_02", "name": "Innovation", "description": "d", "weight": "33.33"},
            {"id": "val_03", "name": "Teamwork", "weight": 33.34},
            {"id": "val_04", "name": "", "weight": 10},
            "bukan objek",
        ],
    }
    use(monkeypatch, reply(json.dumps(values)))
    result = ai.generate_company_values(SETTINGS, "PT", "narasi")
    assert [v["name"] for v in result] == ["Integrity", "Innovation", "Teamwork"]
    assert [v["weight"] for v in result] == [33.33, 33.33, 33.34]
    assert result[2]["description"] == ""


def test_empty_company_values_are_an_error(monkeypatch):
    use(monkeypatch, reply('{"name": "PT", "values": []}'))
    with pytest.raises(ai.AIError, match="company values"):
        ai.generate_company_values(SETTINGS, "PT", "narasi")
