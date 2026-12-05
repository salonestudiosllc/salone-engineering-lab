"""Factory configuration: which model runs each station, and the hard limits.

Model routing follows the SALONE rule: least expensive capable model per job.
Writing code is the hardest, most expensive-to-get-wrong step, so Build and Fix
get the strongest model. Spec, Plan and Review get the mid-tier model.
Change any line here; nothing else in the factory hard-codes a model.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Station:
    model: str
    effort: str  # low | medium | high | xhigh | max
    max_tokens: int


# USD per 1M tokens: (input, output, cache_read, cache_write_5m)
PRICES: dict[str, tuple[float, float, float, float]] = {
    "claude-opus-5-5": (4.00, 20.00, 0.20, 5.00),
    "claude-sonnet-5-5": (2.00, 10.00, 0.10, 2.50),
    "claude-haiku-5-5": (0.10, 0.50, 0.01, 0.125),
}

# Models that accept the server-side refusal fallback (`fallbacks: "default"`).
FALLBACK_MODELS = {"claude-opus-5-5", "claude-sonnet-5-5"}


def default_stations() -> dict[str, Station]:
    return {
        "spec": Station("claude-sonnet-5-5", "medium", 16_000),
        "plan": Station("claude-sonnet-5-5", "high", 16_000),
        "build": Station("claude-opus-5-5", "high", 64_000),
        "fix": Station("claude-opus-5-5", "high", 64_000),
        "review": Station("claude-sonnet-5-5", "medium", 16_000),
    }


@dataclass
class FactoryConfig:
    stations: dict[str, Station] = field(default_factory=default_stations)
    budget_usd: float = float(os.environ.get("FACTORY_BUDGET_USD", "5.00"))
    max_fix_rounds: int = 3
    test_timeout_s: int = 180
    max_files: int = 40
    max_file_bytes: int = 200_000
    allowed_suffixes: tuple[str, ...] = (".py", ".md", ".txt", ".json", ".toml", ".cfg", ".ini", ".csv", ".html", ".css")
