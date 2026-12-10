"""Chat Completions transport for a configured LLM provider."""

import os

import httpx
from pydantic import BaseModel, Field, ValidationError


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
    try:
        response = httpx.post(
            base.rstrip("/") + "/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json={"model": model, "messages": messages, "response_format": {"type": "json_object"}},
            timeout=30.0,
        )
        response.raise_for_status()
    except httpx.TimeoutException:
        raise ProviderError("Language service timed out.") from None
    except httpx.HTTPStatusError as error:
        print("HTTP STATUS:", error.response.status_code)
        print("API ERROR:", error.response.text[:1000])
        raise ProviderError(
            f"API returned HTTP {error.response.status_code}"
        ) from None

    except httpx.TimeoutException:
        print("API ERROR: Request timed out")
        raise ProviderError("Language service timed out.") from None

    except httpx.RequestError as error:
        print("CONNECTION ERROR TYPE:", type(error).__name__)
        print("CONNECTION ERROR:", str(error)[:1000])
        raise ProviderError(
            f"Connection failed: {type(error).__name__}"
        ) from None
    try:
        result = Completion.model_validate_json(response.content)
    except ValidationError:
        raise InvalidResponse("Malformed completion envelope.") from None
    return result.choices[0].message.content, result.usage.total_tokens if result.usage else None
