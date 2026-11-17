"""LLM providers that stream answer text. Pick one with LLM_PROVIDER."""

import asyncio
import logging
from collections.abc import AsyncIterator
from functools import lru_cache
from typing import Protocol

from app.core.config import get_settings
from app.core.errors import AppError

logger = logging.getLogger(__name__)


class LLMNotConfiguredError(AppError):
    status_code = 503
    code = "llm_not_configured"


class LLMError(AppError):
    status_code = 502
    code = "llm_error"


ChatMessage = dict[str, str]  # {"role": "user" | "assistant", "content": "..."}


class LLMProvider(Protocol):
    def stream(self, system: str, messages: list[ChatMessage]) -> AsyncIterator[str]: ...


class AnthropicProvider:
    def __init__(self, api_key: str, model: str, max_tokens: int) -> None:
        from anthropic import AsyncAnthropic

        self.client = AsyncAnthropic(api_key=api_key)
        self.model = model
        self.max_tokens = max_tokens

    async def stream(self, system: str, messages: list[ChatMessage]) -> AsyncIterator[str]:
        import anthropic

        try:
            async with self.client.messages.stream(
                model=self.model,
                max_tokens=self.max_tokens,
                system=system,
                messages=messages,  # type: ignore[arg-type]
            ) as stream:
                async for text in stream.text_stream:
                    yield text
        except anthropic.APIError as exc:
            raise LLMError(_friendly(exc)) from exc


class OpenAIProvider:
    """OpenAI, or any server that speaks the same API (Groq, Gemini, OpenRouter, Ollama)."""

    def __init__(
        self, api_key: str, model: str, max_tokens: int, base_url: str | None = None
    ) -> None:
        from openai import AsyncOpenAI

        self.client = AsyncOpenAI(api_key=api_key, base_url=base_url or None)
        self.model = model
        self.max_tokens = max_tokens
        # OpenAI's newer models require `max_completion_tokens`; compatible servers
        # reliably understand the classic `max_tokens`.
        self.token_param = "max_tokens" if base_url else "max_completion_tokens"

    async def stream(self, system: str, messages: list[ChatMessage]) -> AsyncIterator[str]:
        import openai

        try:
            stream = await self.client.chat.completions.create(  # type: ignore[call-overload]
                model=self.model,
                stream=True,
                messages=[{"role": "system", "content": system}, *messages],
                **{self.token_param: self.max_tokens},
            )
            async for chunk in stream:
                if chunk.choices and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
        except openai.APIError as exc:
            raise LLMError(_friendly(exc)) from exc


class FakeProvider:
    """Offline stand-in for tests: cites the first source, streamed word by word."""

    async def stream(self, system: str, messages: list[ChatMessage]) -> AsyncIterator[str]:
        for word in ["Based", "on", "the", "documents,", "here", "is", "the", "answer", "[1]."]:
            await asyncio.sleep(0.03)  # look like a real stream in offline mode
            yield word + " "


def _provider_message(exc: Exception) -> str:
    """The provider's own error text, e.g. "Your credit balance is too low..."."""
    body = getattr(exc, "body", None)
    if isinstance(body, dict):
        error = body.get("error", body)
        if isinstance(error, dict) and error.get("message"):
            return str(error["message"])
    return str(getattr(exc, "message", "") or exc)


def _friendly(exc: Exception) -> str:
    """Log the real cause for the developer; return a clear message for the user."""
    status = getattr(exc, "status_code", None)
    detail = _provider_message(exc)
    logger.warning("LLM provider error (HTTP %s): %s", status, detail)
    lowered = detail.lower()
    if "credit balance" in lowered or "billing" in lowered or "quota" in lowered:
        return "The AI provider account has no credit left. Add credit in the provider's billing settings."
    if status == 401:
        return "The AI provider rejected the API key. Check the server configuration."
    if status == 403:
        return (
            "This API key isn't allowed to use the configured model. Check the key's permissions."
        )
    if status == 404 or (
        "model" in lowered and ("not found" in lowered or "does not exist" in lowered)
    ):
        return "The configured AI model wasn't found. Check ANTHROPIC_MODEL / OPENAI_MODEL."
    if status == 429:
        return "The AI provider is busy (rate limited). Please try again in a moment."
    if status in (500, 502, 503, 529):
        return "The AI provider is temporarily unavailable. Please try again in a moment."
    return (
        f"The AI provider couldn't answer: {detail}"
        if detail
        else "The AI provider had a problem answering. Please try again."
    )


@lru_cache
def get_llm() -> LLMProvider:
    s = get_settings()
    if s.llm_provider == "fake":
        return FakeProvider()
    if s.llm_provider == "openai":
        if not s.openai_api_key:
            raise LLMNotConfiguredError("AI answers aren't configured: set OPENAI_API_KEY.")
        return OpenAIProvider(s.openai_api_key, s.openai_model, s.llm_max_tokens, s.openai_base_url)
    if not s.anthropic_api_key:
        raise LLMNotConfiguredError("AI answers aren't configured: set ANTHROPIC_API_KEY.")
    return AnthropicProvider(s.anthropic_api_key, s.anthropic_model, s.llm_max_tokens)
