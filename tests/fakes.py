"""Fake HTTP responses for the OpenRouter client, so no test touches the network."""

from __future__ import annotations

import json

import requests


def response(status: int = 200, body: object = None, text: str | None = None) -> requests.Response:
    resp = requests.Response()
    resp.status_code = status
    resp.reason = {200: "OK", 500: "Internal Server Error"}.get(status, "Error")
    resp._content = (text if text is not None else json.dumps(body)).encode()
    return resp


def reply(content: object) -> requests.Response:
    return response(body={"choices": [{"message": {"content": content}}]})


class FakeSend:
    """Replaces ``ai._send``: records payloads and returns (or raises) the queued outcomes."""

    def __init__(self, *outcomes: object) -> None:
        self.outcomes = list(outcomes)
        self.payloads: list[dict] = []

    def __call__(self, settings, payload):
        self.payloads.append(payload)
        outcome = self.outcomes.pop(0) if len(self.outcomes) > 1 else self.outcomes[0]
        if isinstance(outcome, Exception):
            raise outcome
        return outcome
