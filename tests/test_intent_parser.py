import json

import httpx
import pytest

from llm import ConfigurationError, InvalidResponse, ProviderError, parse_intent
from llm import client
from llm.evaluate import DATA

CASES = [json.loads(line) for line in DATA.read_text(encoding="utf-8").splitlines()]


def reply(monkeypatch, extraction):
    monkeypatch.setattr(client, "complete", lambda messages: (json.dumps(extraction), 42))


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["message"])
def test_multilingual_contract(monkeypatch, case):
    expected = {k: v for k, v in case.items() if k != "message"}

    def complete(messages):
        assert json.loads(messages[1]["content"])["message"] == case["message"]
        return json.dumps(expected), 42

    monkeypatch.setattr(client, "complete", complete)
    result = parse_intent(case["message"], {"reference_date": "2026-12-01"})
    assert result.intent == case["intent"]
    assert result.language == case["language"]
    assert result.entities.model_dump(mode="json", exclude_none=True) == case["entities"]
    assert result.resident_id == case.get("resident_id")
    assert result.total_tokens == 42
    if result.intent == "ambiguous" or result.missing_fields:
        assert result.next_action == "clarify" and result.clarification_question
    elif result.intent == "unsupported":
        assert result.next_action == "unsupported"


def test_missing_booking_slot(monkeypatch):
    reply(monkeypatch, {"intent": "book_clubhouse", "language": "hinglish", "entities": {}})
    result = parse_intent("Clubhouse book karna hai", {"resident_id": "R101"})
    assert result.missing_fields == ["booking_date", "start_time", "end_time"]
    assert result.requires_confirmation and result.next_action == "clarify"


@pytest.mark.parametrize("intent,entities,action", [
    ("book_clubhouse", {"booking_date": "2026-12-05", "start_time": "16:00", "end_time": "18:00"}, "confirm"),
    ("cancel_clubhouse_booking", {"booking_id": "CB1001"}, "confirm"),
    ("get_payment_history", {}, "route"),
])
def test_ready_action(monkeypatch, intent, entities, action):
    reply(monkeypatch, {"intent": intent, "language": "english", "entities": entities})
    result = parse_intent("Request", {"resident_id": "R101"})
    assert result.next_action == action and result.missing_fields == []
    assert result.requires_confirmation == (action == "confirm")


@pytest.mark.parametrize("raw", ["{", "null", "{}", '{"intent":"other"}',
    json.dumps({"intent": "book_clubhouse", "language": "english",
                "entities": {"start_time": "18:00", "end_time": "16:00"}})])
def test_rejects_malformed_output(monkeypatch, raw):
    monkeypatch.setattr(client, "complete", lambda messages: (raw, None))
    with pytest.raises(InvalidResponse):
        parse_intent("Hello")


@pytest.fixture
def configured(monkeypatch):
    monkeypatch.setenv("SERVICEMATE_LLM_API_KEY", "synthetic-test-key")
    monkeypatch.setenv("SERVICEMATE_LLM_MODEL", "test-model")
    monkeypatch.setenv("SERVICEMATE_LLM_BASE_URL", "https://example.invalid/v1")


def test_transport(configured, monkeypatch):
    def post(url, **kwargs):
        assert url == "https://example.invalid/v1/chat/completions"
        assert kwargs["json"]["model"] == "test-model"
        assert kwargs["headers"]["Authorization"] == "Bearer synthetic-test-key"
        return httpx.Response(200, request=httpx.Request("POST", url), json={
            "choices": [{"message": {"content": "{}"}}], "usage": {"total_tokens": 7}})
    monkeypatch.setattr(httpx, "post", post)
    assert client.complete([]) == ("{}", 7)


@pytest.mark.parametrize("status,error", [(429, ProviderError), (200, InvalidResponse)])
def test_bad_provider_response(configured, monkeypatch, status, error):
    monkeypatch.setattr(httpx, "post", lambda url, **kwargs: httpx.Response(
        status, request=httpx.Request("POST", url), json={"choices": []}))
    with pytest.raises(error):
        parse_intent("Hello")


def test_timeout(configured, monkeypatch):
    def timeout(*args, **kwargs):
        raise httpx.ReadTimeout("timeout")
    monkeypatch.setattr(httpx, "post", timeout)
    with pytest.raises(ProviderError, match="timed out"):
        parse_intent("Hello")


def test_input_and_configuration(monkeypatch):
    monkeypatch.delenv("SERVICEMATE_LLM_API_KEY", raising=False)
    with pytest.raises(ValueError):
        parse_intent(" ")
    with pytest.raises(ConfigurationError):
        parse_intent("Hello")
