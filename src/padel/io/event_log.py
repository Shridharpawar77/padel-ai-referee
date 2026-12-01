"""The JSON event log: one RallyLog per rally, holding Events, each with its Calls.

A Call is one officiating decision (in or out, a serve check, a rally
outcome) with its probability, its confidence and the evidence behind it,
or an abstention. An Event is something that happened at a frame: a ball
contact, the serve, the rally's start or end. Example:
docs/examples/event_log_example.json.

Units: frames are 0-based source frames (end_frame exclusive), times in
seconds, positions in 1920x1080 source pixels and court metres.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field

ABSTAIN = "abstain"
EVENT_TYPES = ("rally_start", "rally_end", "contact", "serve")
SURFACES = ("floor", "glass", "mesh", "net", "racket", "player", "other")
SIDES = ("near", "far")


@dataclass
class Call:
    """One decision.

    kind:       what is decided, e.g. "in_out", "lands_in_box", "below_waist", "serve", "rally_outcome"
    decision:   the answer ("in", "out", "yes", "no", "legal", "near", ...) or "abstain"
    p:          probability of the first-named answer (in, yes, legal); for a rally
                outcome, of the stated winner
    confidence: probability that the leading answer is right
    evidence:   what the call rests on: frame, contact_px [x, y], court_m [x, y], sigma_m...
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


@dataclass
class Event:
    """Something that happened at one frame, with the calls made about it.

    surface:     for contacts, what the ball touched (SURFACES); None otherwise.
    p:           calibrated probability that the event itself was detected correctly.
    calls:       in_out for floor contacts; the four checks and the verdict for the serve.
    player_slot: for racket and player contacts (and the serve), who touched the ball.
    """

    event_id: str
    type: str
    frame: int
    time_s: float
    p: float = 1.0
    surface: str | None = None
    side: str | None = None
    position_px: list[float] | None = None
    court_m: list[float] | None = None
    calls: list[Call] = field(default_factory=list)
    player_slot: str | None = None

    def call(self, kind: str) -> Call | None:
        """The call of one kind on this event, if any."""
        return next((c for c in self.calls if c.kind == kind), None)

    @classmethod
    def from_dict(cls, data: dict) -> "Event":
        """Inverse of asdict, rebuilding the Calls."""
        return cls(**{**data, "calls": [Call.from_dict(c) for c in data.get("calls", [])]})


@dataclass
class RallyLog:
    """One rally: its span, its events in frame order, and the outcome call."""

    meta: dict
    rally_id: str
    shot_id: int
    start_frame: int
    end_frame: int
    start_s: float
    end_s: float
    events: list[Event] = field(default_factory=list)
    outcome: Call | None = None

    def contacts(self) -> list[Event]:
        """The contact events, in frame order."""
        return sorted((e for e in self.events if e.type == "contact"), key=lambda e: e.frame)

    def serve(self) -> Event | None:
        """The serve event, if one was detected."""
        return next((e for e in self.events if e.type == "serve"), None)

    def to_json(self) -> str:
        """The log as indented JSON."""
        return json.dumps(asdict(self), indent=1) + "\n"

    @classmethod
    def from_json(cls, text: str) -> "RallyLog":
        """Parse a log written by to_json."""
        data = json.loads(text)
        data["events"] = [Event.from_dict(e) for e in data.get("events", [])]
        data["outcome"] = Call.from_dict(data["outcome"]) if data.get("outcome") else None
        return cls(**data)

    def validate(self) -> list[str]:
        """Problems with the log (empty when it is fine): span, event order, types, probabilities."""
        problems = [] if isinstance(self.meta, dict) and "code_commit" in self.meta else ["meta: needs code_commit"]
        if not 0 <= self.start_frame < self.end_frame:
            problems.append(f"bad span {self.start_frame}..{self.end_frame}")
        frames = [e.frame for e in self.events]
        if frames != sorted(frames):
            problems.append("events are not in frame order")
        for event in self.events:
            problems += event_problems(event, self.start_frame, self.end_frame)
        if self.outcome is not None:
            problems += call_problems("outcome", self.outcome)
        return problems


def event_problems(event: Event, start: int, end: int) -> list[str]:
    """Problems with one event inside a rally spanning [start, end)."""
    where = f"event {event.event_id}"
    problems = []
    if event.type not in EVENT_TYPES:
        problems.append(f"{where}: type {event.type!r} is not one of {EVENT_TYPES}")
    if not start <= event.frame < end:
        problems.append(f"{where}: frame {event.frame} is outside the rally")
    if event.type == "contact" and event.surface not in SURFACES:
        problems.append(f"{where}: contact surface {event.surface!r} is not one of {SURFACES}")
    if event.side is not None and event.side not in SIDES:
        problems.append(f"{where}: side {event.side!r}")
    if not 0.0 <= event.p <= 1.0:
        problems.append(f"{where}: p {event.p} is not a probability")
    for call in event.calls:
        problems += call_problems(where, call)
    return problems


def call_problems(where: str, call: Call) -> list[str]:
    """A call needs probabilities in [0, 1] and, unless it abstains, a frame in its evidence."""
    problems = []
    if not (0.0 <= call.p <= 1.0 and 0.0 <= call.confidence <= 1.0):
        problems.append(f"{where}: {call.kind} p or confidence outside [0, 1]")
    if call.decision != ABSTAIN and "frame" not in call.evidence:
        problems.append(f"{where}: {call.kind} call has no evidence frame")
    return problems
