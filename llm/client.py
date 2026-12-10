"""Chat Completions transport for a configured LLM provider."""

import os
from time import perf_counter

import httpx
from pydantic import BaseModel, Field, ValidationError
from telemetry import record_call


class NLPError(Exception):
    """Base exception for recoverable NLP service failures."""


class ConfigurationError(NLPError):
    """Provider settings are missing or invalid."""


class ProviderError(NLPError):
    """The configured service was unavailable or rejected the request."""


class InvalidResponse(NLPError):
    """The provider returned an unusable response."""


class Message(BaseModel):
    content: str


class Choice(BaseModel):
    message: Message


class Usage(BaseModel):
    total_tokens: int | None = Field(default=None, ge=0)
    prompt_tokens: int | None = Field(default=None, ge=0)
    completion_tokens: int | None = Field(default=None, ge=0)


class Completion(BaseModel):
    choices: list[Choice] = Field(min_length=1)
    usage: Usage | None = None


def complete(messages: list[dict[str, str]]) -> tuple[str, int | None]:
    """Request a JSON object and return its raw text and available token count."""
    key = os.environ.get("SERVICEMATE_LLM_API_KEY")
    model = os.environ.get("SERVICEMATE_LLM_MODEL")
    base = os.environ.get("SERVICEMATE_LLM_BASE_URL", "https://api.openai.com/v1")
    if not key or not model or not base.startswith("https://"):
        raise ConfigurationError("Configure an API key, model and HTTPS provider URL.")
    settings = {"model": model, "messages": messages, "response_format": {"type": "json_object"}}
    temperature = os.environ.get("SERVICEMATE_LLM_TEMPERATURE")
    if temperature:
        try:
            settings["temperature"] = float(temperature)
            if not 0 <= settings["temperature"] <= 2:
                raise ValueError
        except ValueError:
            raise ConfigurationError("Temperature must be a number between 0 and 2.") from None
    started = perf_counter()
    try:
        response = httpx.post(
            base.rstrip("/") + "/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json=settings,
            timeout=30.0,
        )
        response.raise_for_status()
    except httpx.TimeoutException:
        record_call("llm", model=model, status="timeout", latency_seconds=perf_counter() - started)
        raise ProviderError("Language service timed out.") from None
    except httpx.HTTPStatusError as error:
        record_call("llm", model=model, status=error.response.status_code, latency_seconds=perf_counter() - started)
        raise ProviderError(
            f"API returned HTTP {error.response.status_code}"
        ) from None

    except (httpx.RequestError, httpx.InvalidURL) as error:
        record_call("llm", model=model, status="connection_error", latency_seconds=perf_counter() - started)
        raise ProviderError(
            f"Connection failed: {type(error).__name__}"
        ) from None
    try:
        result = Completion.model_validate_json(response.content)
    except ValidationError:
        record_call("llm", model=model, status="invalid_envelope", latency_seconds=perf_counter() - started)
        raise InvalidResponse("Malformed completion envelope.") from None
    record_call("llm", model=model, status="success", latency_seconds=perf_counter() - started,
                usage=result.usage.model_dump() if result.usage else None,
                temperature=settings.get("temperature"),
                prompt_strategy=os.environ.get("SERVICEMATE_LLM_PROMPT", "zero_shot"))
    return result.choices[0].message.content, result.usage.total_tokens if result.usage else None
