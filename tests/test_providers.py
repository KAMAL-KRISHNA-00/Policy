"""Offline tests for structured response retries."""

from types import SimpleNamespace

import pytest
from pydantic import BaseModel, ValidationError

from backend.providers import ask_structured


class Result(BaseModel):
    count: int


class FakeClient:
    """Return queued responses and record each request without network access."""

    def __init__(self, responses):
        self.responses = iter(responses)
        self.prompts = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **request):
        self.prompts.append(request["messages"][-1]["content"])
        content = next(self.responses)
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=content))]
        )


def test_structured_call_retries_with_validation_error():
    client = FakeClient(['{"count":"wrong"}', '{"count":3}'])

    result = ask_structured(Result, "Give me a count.", _client=client)

    assert result == Result(count=3)
    assert len(client.prompts) == 2
    assert "validation" in client.prompts[1].lower()
    assert "count" in client.prompts[1]


def test_structured_call_stops_after_two_retries():
    client = FakeClient(["{}", "{}", "{}"])

    with pytest.raises(ValidationError):
        ask_structured(Result, "Give me a count.", _client=client)

    assert len(client.prompts) == 3
