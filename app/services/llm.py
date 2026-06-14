"""
LLM provider abstraction (Execution PRD ADR-004).

One small seam -- `LLMProvider.complete(system, user)` -- with two implementations:
  - AnthropicProvider: the real model (default). Temperature 0 for determinism (ADR-006).
  - ReplayProvider: returns checked-in golden responses keyed by a hash of the prompt, so the
    demo can run fully offline (DEMO_MODE=replay, section 14.3).

Structured output is requested in the prompt and parsed plainly (section 9.5) -- no SDK
tool-use / forced schema -- so the mechanism is "ask for JSON, parse it, validate the shape,
retry once". That whole story fits in three sentences, which is the point (section 2.4).
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
from pathlib import Path
from typing import Type, TypeVar

from pydantic import BaseModel, ValidationError

from app.config import settings

log = logging.getLogger("ore.llm")

FIXTURES_DIR = settings.data_dir / "fixtures"


class LLMUnavailableError(RuntimeError):
    """Raised when the provider cannot be reached / is misconfigured (-> 503)."""


class StructuredOutputError(RuntimeError):
    """Raised when the model could not produce valid JSON for the requested shape."""


# --------------------------------------------------------------------------- #
# Providers
# --------------------------------------------------------------------------- #
class LLMProvider:
    async def complete(self, system: str, user: str, temperature: float = 0.0) -> str:
        raise NotImplementedError


class AnthropicProvider(LLMProvider):
    def __init__(self) -> None:
        if not settings.anthropic_api_key:
            raise LLMUnavailableError(
                "ANTHROPIC_API_KEY is not set. Set it in .env, or run with DEMO_MODE=replay."
            )
        import anthropic

        self._client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
        self._model = settings.llm_model

    async def complete(self, system: str, user: str, temperature: float = 0.0) -> str:
        # The SDK call is synchronous; run it off the event loop so we don't block.
        def _call() -> str:
            try:
                resp = self._client.messages.create(
                    model=self._model,
                    max_tokens=1500,
                    temperature=temperature,
                    system=system,
                    messages=[{"role": "user", "content": user}],
                )
                return resp.content[0].text
            except Exception as exc:  # noqa: BLE001 - surface as a typed, friendly error
                raise LLMUnavailableError(f"Anthropic call failed: {exc}") from exc

        return await asyncio.to_thread(_call)


class ReplayProvider(LLMProvider):
    """Returns a saved response for a known prompt hash (offline demo / backup video)."""

    async def complete(self, system: str, user: str, temperature: float = 0.0) -> str:
        key = _prompt_hash(system, user)
        path = FIXTURES_DIR / f"{key}.txt"
        if not path.exists():
            raise LLMUnavailableError(
                f"No replay fixture for this prompt ({key}). Generate fixtures with "
                f"`make fixtures` while running in live mode, or switch to DEMO_MODE=live."
            )
        return path.read_text()


def _prompt_hash(system: str, user: str) -> str:
    return hashlib.sha256((system + "\n" + user).encode()).hexdigest()[:16]


_provider: LLMProvider | None = None


def get_provider() -> LLMProvider:
    global _provider
    if _provider is None:
        _provider = ReplayProvider() if settings.is_replay else AnthropicProvider()
    return _provider


def save_fixture(system: str, user: str, response: str) -> None:
    """Used by the fixtures generator to record a live response for replay mode."""
    FIXTURES_DIR.mkdir(parents=True, exist_ok=True)
    (FIXTURES_DIR / f"{_prompt_hash(system, user)}.txt").write_text(response)


# --------------------------------------------------------------------------- #
# Structured output: ask for JSON -> parse -> validate -> retry once
# --------------------------------------------------------------------------- #
T = TypeVar("T", bound=BaseModel)


def _extract_json(raw: str) -> str:
    """Strip a ```json ... ``` fence if the model wrapped its reply in one."""
    text = raw.strip()
    if text.startswith("```"):
        text = text.split("```", 2)[1]
        if text.startswith("json"):
            text = text[4:]
    return text.strip().strip("`").strip()


async def complete_structured(system: str, user: str, model_cls: Type[T],
                              retries: int = 1) -> T:
    """
    Get a validated instance of `model_cls` from the LLM (section 9.5).

    Tries once, and on a parse/validation error retries up to `retries` more times with the
    error fed back in. Raises StructuredOutputError if it still fails; the caller decides the
    degraded fallback.
    """
    provider = get_provider()
    attempt_user = user
    last_error = ""
    for attempt in range(retries + 1):
        raw = await provider.complete(system, attempt_user, temperature=0.0)
        try:
            data = json.loads(_extract_json(raw))
            return model_cls.model_validate(data)
        except (json.JSONDecodeError, ValidationError) as exc:
            last_error = str(exc)
            log.warning("Structured-output parse failed (attempt %d): %s", attempt + 1, last_error)
            attempt_user = (
                f"{user}\n\nYour previous reply was not valid JSON for this shape: "
                f"{last_error}. Reply with ONLY the JSON object and nothing else."
            )
    raise StructuredOutputError(last_error)
