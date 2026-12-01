"""Turn a probability into a call or an abstention, using the costs in configs/events.yaml."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml

from padel.io.event_log import ABSTAIN, Call

EVENTS_CONFIG = Path(__file__).resolve().parents[3] / "configs" / "events.yaml"


@lru_cache(maxsize=1)
def load_events_config() -> dict:
    """configs/events.yaml as a dict (read once)."""
    return yaml.safe_load(EVENTS_CONFIG.read_text())


def abstain_threshold(wrong_call_cost: float, abstain_cost: float) -> float:
    """Lowest confidence at which calling is cheaper than abstaining.

    Calling with confidence c costs (1 - c) * wrong_call_cost on average;
    abstaining costs abstain_cost. Call when (1 - c) * wrong <= abstain,
    that is c >= 1 - abstain / wrong.
    """
    return 1.0 - abstain_cost / wrong_call_cost


def default_threshold() -> float:
    """The abstain threshold from configs/events.yaml."""
    costs = load_events_config()["costs"]
    return abstain_threshold(costs["wrong_call"], costs["abstain"])


def binary_call(kind: str, p: float, answers: tuple[str, str], threshold: float,
                evidence: dict, reason: str = "") -> Call:
    """A two-answer call: answers[0] if p >= 0.5 else answers[1], or abstain below the threshold.

    p is the probability of answers[0]. The call keeps p even when it
    abstains, so the leaning is not lost.
    """
    confidence = max(p, 1.0 - p)
    if confidence < threshold:
        return Call(kind, ABSTAIN, p, confidence, evidence,
                    reason or f"confidence {confidence:.2f} below {threshold:.2f}")
    return Call(kind, answers[0] if p >= 0.5 else answers[1], p, confidence, evidence, reason)
