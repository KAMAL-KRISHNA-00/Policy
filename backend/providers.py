"""Small OpenAI-compatible chat and embedding helpers."""

import json
import sys
from typing import TypeVar

from openai import OpenAI
from pydantic import BaseModel, ValidationError

from backend.config import EMBEDDING_MODEL, PROVIDERS, get_api_key

ModelT = TypeVar("ModelT", bound=BaseModel)
MAX_VALIDATION_RETRIES = 2


def _make_client(provider: str) -> OpenAI:
    """Build a client using that provider's endpoint and environment key."""
    if provider not in PROVIDERS:
        raise ValueError(f"Unknown provider: {provider}")
    settings = PROVIDERS[provider]
    return OpenAI(api_key=get_api_key(provider), base_url=settings["base_url"])


def ask(
    provider: str,
    prompt: str,
    system: str = "",
    temperature: float = 0,
    max_tokens: int = 1000,
    *,
    _client=None,
) -> str:
    """Send one chat request and return its text."""
    if provider not in PROVIDERS:
        raise ValueError(f"Unknown provider: {provider}")
    client = _client or _make_client(provider)
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    result = client.chat.completions.create(
        model=PROVIDERS[provider]["model"],
        messages=messages,
        temperature=temperature,
        max_tokens=max_tokens,
    )
    return result.choices[0].message.content or ""


def embed(texts: list[str]) -> list[list[float]]:
    """Embed text with the shared OpenAI embedding model."""
    client = _make_client("openai")
    result = client.embeddings.create(model=EMBEDDING_MODEL, input=texts)
    return [item.embedding for item in result.data]


def ask_structured(
    model_cls: type[ModelT],
    prompt: str,
    provider: str = "groq",
    system: str = "Return only valid JSON matching the requested schema.",
    temperature: float = 0,
    max_tokens: int = 1000,
    *,
    _client=None,
) -> ModelT:
    """Ask for JSON, validate it, and retry twice with validation feedback."""
    client = _client or _make_client(provider)
    current_prompt = prompt
    for attempt in range(MAX_VALIDATION_RETRIES + 1):
        answer = ask(
            provider, current_prompt, system, temperature, max_tokens, _client=client
        )
        try:
            try:
                return model_cls.model_validate_json(answer)
            except (ValidationError, ValueError):
                # Also accept a JSON object wrapped in a code fence or extra text.
                start, end = answer.find("{"), answer.rfind("}")
                if start >= 0 and end > start:
                    data = json.loads(answer[start : end + 1])
                    return model_cls.model_validate(data)
                raise
        except (ValidationError, ValueError, json.JSONDecodeError) as error:
            if attempt == MAX_VALIDATION_RETRIES:
                raise
            current_prompt = (
                f"{prompt}\n\nThe previous response failed validation. "
                f"Validation error: {error}\nReturn corrected JSON only."
            )
    raise RuntimeError("Structured response retry loop ended unexpectedly")


def _ping_configured_providers() -> None:
    """Ping each hosted provider that has a key and print one status line."""
    for name, settings in PROVIDERS.items():
        key_name = settings["key_env"]
        if key_name is None:
            continue
        try:
            get_api_key(name)
        except ValueError:
            continue
        try:
            ask(name, "Reply with OK.", max_tokens=10)
            print(f"{name}: OK")
        except Exception as error:
            print(f"{name}: ERROR ({type(error).__name__})")


if __name__ == "__main__":
    _ping_configured_providers()
