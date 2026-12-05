"""The only place the factory talks to a model.

Every station call is one structured-output request: the model must return JSON
that matches a Pydantic schema, or the call fails loudly. Cost is computed from
the usage the API reports, so the ledger reflects real spend.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Callable, Protocol, TypeVar

from pydantic import BaseModel

from .config import FALLBACK_MODELS, PRICES, Station

T = TypeVar("T", bound=BaseModel)


class LLMError(RuntimeError):
    """A model call that cannot be used (refusal, truncation, API failure)."""


@dataclass
class Usage:
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0

    def cost_usd(self) -> float:
        # Priced at the requested model's rates. If a refusal fallback served the
        # turn, the true bill can differ slightly; the API usage report is canonical.
        p_in, p_out, p_cr, p_cw = PRICES.get(self.model, (0.0, 0.0, 0.0, 0.0))
        return (
            self.input_tokens * p_in
            + self.output_tokens * p_out
            + self.cache_read_tokens * p_cr
            + self.cache_write_tokens * p_cw
        ) / 1_000_000


class LLM(Protocol):
    def structured(self, *, station_name: str, station: Station, system: str, prompt: str, schema: type[T]) -> tuple[T, Usage]: ...


def strict_schema(model: type[BaseModel]) -> dict:
    """Pydantic JSON schema -> strict schema (all fields required, no extras)."""
    schema = copy.deepcopy(model.model_json_schema())

    def walk(node):
        if isinstance(node, dict):
            if node.get("type") == "object" and "properties" in node:
                node["additionalProperties"] = False
                node["required"] = list(node["properties"].keys())
            node.pop("title", None)
            node.pop("default", None)
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(schema)
    return schema


class ClaudeLLM:
    """Real model calls through the official Anthropic SDK."""

    def __init__(self, client=None):
        import anthropic  # imported here so tests and the demo need no SDK/credentials

        self._anthropic = anthropic
        self.client = client or anthropic.Anthropic()

    def structured(self, *, station_name, station, system, prompt, schema):
        a = self._anthropic
        kwargs = dict(
            model=station.model,
            max_tokens=station.max_tokens,
            system=system,
            messages=[{"role": "user", "content": prompt}],
            output_config={
                "effort": station.effort,
                "format": {"type": "json_schema", "schema": strict_schema(schema)},
            },
        )
        if station.model in FALLBACK_MODELS:
            # If a safety classifier declines, the API re-runs on a recommended model.
            kwargs["betas"] = ["server-side-fallback-2026-07-01"]
            kwargs["fallbacks"] = "default"
        try:
            with self.client.beta.messages.stream(**kwargs) as stream:
                msg = stream.get_final_message()
        except a.AuthenticationError as e:
            raise LLMError("No valid Anthropic credentials. Set ANTHROPIC_API_KEY.") from e
        except a.RateLimitError as e:
            raise LLMError("Rate limited after SDK retries. Try again later.") from e
        except a.APIStatusError as e:
            raise LLMError(f"API error {e.status_code}: {e.message}") from e
        except a.APIConnectionError as e:
            raise LLMError("Network error reaching the Anthropic API.") from e

        if msg.stop_reason == "refusal":
            raise LLMError(f"{station_name}: model declined the request ({getattr(msg, 'stop_details', None)}).")
        if msg.stop_reason == "max_tokens":
            raise LLMError(f"{station_name}: output hit max_tokens ({station.max_tokens}); job is too big for one pass. Split the brief.")
        text = next((b.text for b in msg.content if b.type == "text"), None)
        if text is None:
            raise LLMError(f"{station_name}: no text block in response.")
        u = msg.usage
        usage = Usage(
            model=station.model,
            input_tokens=u.input_tokens or 0,
            output_tokens=u.output_tokens or 0,
            cache_read_tokens=getattr(u, "cache_read_input_tokens", 0) or 0,
            cache_write_tokens=getattr(u, "cache_creation_input_tokens", 0) or 0,
        )
        try:
            return schema.model_validate_json(text), usage
        except Exception as e:  # pydantic.ValidationError
            raise LLMError(f"{station_name}: output did not match schema: {e}") from e


class ScriptedLLM:
    """Offline stand-in: returns pre-written outputs per station, in order.

    Used by the tests and by `python -m factory demo`, so the whole pipeline
    (including real file writes and real pytest runs) can be proven at $0.
    """

    def __init__(self, script: dict[str, list[Callable[[str], BaseModel] | BaseModel]], fake_tokens: tuple[int, int] = (2_000, 1_000)):
        self.script = {k: list(v) for k, v in script.items()}
        self.calls: list[tuple[str, str]] = []
        self.fake_tokens = fake_tokens

    def structured(self, *, station_name, station, system, prompt, schema):
        self.calls.append((station_name, prompt))
        queue = self.script.get(station_name) or []
        if not queue:
            raise LLMError(f"ScriptedLLM has no more outputs for station '{station_name}'.")
        item = queue.pop(0)
        out = item(prompt) if callable(item) else item
        return out, Usage(model=station.model, input_tokens=self.fake_tokens[0], output_tokens=self.fake_tokens[1])
