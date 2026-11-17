import anthropic
import httpx
import pytest

from app.services.llm import _friendly


def _error(
    cls: type[anthropic.APIStatusError], status: int, message: str
) -> anthropic.APIStatusError:
    response = httpx.Response(
        status, request=httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    )
    body = {"type": "error", "error": {"type": "invalid_request_error", "message": message}}
    return cls(message, response=response, body=body)


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (
            _error(
                anthropic.BadRequestError,
                400,
                "Your credit balance is too low to access the Anthropic API.",
            ),
            "no credit left",
        ),
        (_error(anthropic.NotFoundError, 404, "model: claude-nope"), "model wasn't found"),
        (_error(anthropic.AuthenticationError, 401, "invalid x-api-key"), "rejected the API key"),
        (_error(anthropic.RateLimitError, 429, "rate limited"), "busy"),
        (
            _error(anthropic.BadRequestError, 400, "max_tokens: too large"),
            "couldn't answer: max_tokens: too large",
        ),
    ],
)
def test_provider_errors_become_clear_messages(error: Exception, expected: str) -> None:
    assert expected in _friendly(error)


def test_openai_provider_can_target_compatible_servers() -> None:
    from app.services.llm import OpenAIProvider

    groq = OpenAIProvider(
        "gsk_test", "llama-3.3-70b-versatile", 512, "https://api.groq.com/openai/v1"
    )
    openai_default = OpenAIProvider("sk-test", "gpt-5-mini", 512)

    assert str(groq.client.base_url).startswith("https://api.groq.com/openai/v1")
    assert groq.token_param == "max_tokens"
    assert "api.openai.com" in str(openai_default.client.base_url)
    assert openai_default.token_param == "max_completion_tokens"
