"""The JSON event log: one RallyLog per rally, holding Events, each with its Calls.

A Call is one officiating decision (in or out, a serve check, a rally
outcome) with its probability, its confidence and the evidence behind it,
or an abstention.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

ABSTAIN = "abstain"


@dataclass
class Call:
    """One decision.

    kind:       what is decided, e.g. "in_out", "serve_box", "below_waist", "rally_outcome"
    decision:   the answer ("in", "out", "yes", "no", "near", ...) or "abstain"
    p:          probability of the first-named answer (in, yes, legal...), 0 to 1
    confidence: probability that the leading answer is right, max(p, 1 - p) for two answers
    evidence:   what the call rests on: frame, contact_px [x, y], court_m [x, y], sigma_m [sx, sy]...
    reason:     a short human-readable why, especially for abstentions
    """

    kind: str
    decision: str
    p: float
    confidence: float
    evidence: dict = field(default_factory=dict)
    reason: str = ""

    def to_dict(self) -> dict:
        """Plain dict for JSON."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Call":
        """Inverse of to_dict."""
        return cls(**data)
