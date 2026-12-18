import httpx
import pytest
from groq import BadRequestError, RateLimitError
from pydantic import BaseModel

from resume_analyzer.llm import LLMError, call_llm_json


class Ticket(BaseModel):
    name: str
    email: str


GOOD = '{"name": "Rahul", "email": "rahul@example.com"}'


def api_error(error_class, status):
    """Build a real Groq error object without any network call."""
    request = httpx.Request("POST", "https://api.groq.com/test")
    response = httpx.Response(status, request=request)
    return error_class("test error", response=response, body=None)


def test_returns_a_validated_object(script_llm):
    client = script_llm(GOOD)
    result = call_llm_json("system", "user", Ticket)
    assert result.name == "Rahul"
    assert client.calls == 1


def test_retries_when_json_is_broken(script_llm):
    client = script_llm("this is not json", GOOD)
    assert call_llm_json("system", "user", Ticket).name == "Rahul"
    assert client.calls == 2


def test_retries_when_a_field_is_missing(script_llm):
    client = script_llm('{"name": "Rahul"}', GOOD)     # no email: validation fails
    assert call_llm_json("system", "user", Ticket).email == "rahul@example.com"
    assert client.calls == 2


def test_retries_on_rate_limit(script_llm):
    client = script_llm(api_error(RateLimitError, 429), GOOD)
    assert call_llm_json("system", "user", Ticket).name == "Rahul"
    assert client.calls == 2


def test_gives_up_with_a_clear_error(script_llm):
    client = script_llm("bad", "bad", "bad", "bad")
    with pytest.raises(LLMError):
        call_llm_json("system", "user", Ticket, retries=4)
    assert client.calls == 4


def test_a_bad_request_is_not_retried(script_llm):
    # A 400 means OUR request is wrong, so retrying can never help
    client = script_llm(api_error(BadRequestError, 400), GOOD)
    with pytest.raises(BadRequestError):
        call_llm_json("system", "user", Ticket)
    assert client.calls == 1


def test_request_contains_the_word_json_and_temperature_zero(script_llm):
    # Regression test for the Groq 400 error we hit in Segment 1
    client = script_llm(GOOD)
    call_llm_json("system", "user", Ticket)
    text = " ".join(m["content"] for m in client.last_kwargs["messages"]).lower()
    assert "json" in text
    assert client.last_kwargs["temperature"] == 0