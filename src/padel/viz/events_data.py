"""The per-clip event data the demo page and video show: src/demo/data/<clip>/events.json.

Built from C2's rally logs (padel.io.event_log format, validated here). The
logs themselves are kept as they are (source frames), for the page's "JSON
event log" view. Beside them, `rows` holds one display row per event with:
- the clip frame (0 = the clip's first frame) and the source frame;
- a short badge: one line of the video's event panel ("Bounce · IN 0.94",
  "Wall · glass", "Hit · team_A_left", "Bounce · abstained, leans IN 1.00"),
  and its kind (bounce, hit, wall, serve, point or other) for the line's
  coloured marker. "Uncalibrated" is said once in the panel's header, not on
  every line, so the lines stay short;
- each call's full text (with "uncalibrated"), its leaning and whether it is
  calibrated, for the page's table.
Beside the rows, `rally_stats` holds each rally's running counts (racket
hits per team, floor bounces per half) after every event that changes them,
for the line at the top of the event panel ("Rally 1 · 0:12 · hits A 4, B 3
· bounces 4 near, 2 far"). They are counted once, here, from the same rally
log as the rows, so the page and the video cannot disagree; only the clock
is computed when drawing.

Until calibration, every call abstains by design. A call's `p` still says
which way it leans (the probability of the first-named answer: in, yes,
legal; for a rally outcome, of the stated winner), so the leaning is shown
beside "abstained", marked uncalibrated.
"""

from __future__ import annotations

import json

from padel.io.event_log import ABSTAIN, Call, Event, RallyLog

# The two answers of each yes/no call, first-named first (p is the first one's probability).
CALL_ANSWERS = {
    "in_out": ("in", "out"), "lands_in_box": ("yes", "no"), "below_waist": ("yes", "no"),
    "bounce_behind_line": ("yes", "no"), "server_behind_line": ("yes", "no"), "serve": ("legal", "fault"),
}
WALL_SURFACES = ("glass", "mesh")
# The words the badge starts with, by contact surface.
SURFACE_WORDS = {"floor": "Bounce", "glass": "Wall", "mesh": "Wall", "net": "Net", "racket": "Hit",
                 "player": "Body", "other": "Contact"}
# The badge's kind (its marker colour in the event panel), by contact surface; any other surface is "other".
SURFACE_KINDS = {"floor": "bounce", "glass": "wall", "mesh": "wall", "racket": "hit"}
# rally meta "calibration" says "not calibrated (...)" until after_review.py fits it on dev.
NOT_CALIBRATED_PREFIX = "not calibrated"


def is_calibrated(meta: dict) -> bool:
    """True once the rally log's calls come from a calibration fitted on dev rallies."""
    return not str(meta.get("calibration", NOT_CALIBRATED_PREFIX)).startswith(NOT_CALIBRATED_PREFIX)


def is_no_call(call: Call) -> bool:
    """True for a call made without evidence (calls version 1.1, padel.events.calls_v1_1): no leaning to show."""
    return bool(call.evidence.get("no_call"))


def no_call_reason(call: Call) -> str:
    """A no-call's reason without its "no call: " prefix."""
    return call.reason.removeprefix("no call: ")


def leaning(call: Call) -> tuple[str | None, float]:
    """(the answer the call leans to, that answer's probability); (None, p) for an unknown kind or a no-call."""
    if is_no_call(call):
        return None, call.p
    if call.kind == "rally_outcome":
        return f"{call.evidence.get('winner_if_called', '?')} wins", call.p
    answers = CALL_ANSWERS.get(call.kind)
    # p = 0.5 on a two-way call is what the rules write when they saw nothing
    # (e.g. "serve bounce not seen"): there is no leaning to show.
    if answers is None or call.p == 0.5:
        return None, call.p
    return (answers[0], call.p) if call.p > 0.5 else (answers[1], 1.0 - call.p)


def call_text(call: Call, calibrated: bool) -> str:
    """"IN 0.94" for a decision (its confidence); for an abstention its logged confidence and its leaning,
    "abstained (confidence 0.38; leans IN, 1.00 if the bounce is real)"; "uncalibrated" before calibration."""
    mark = "" if calibrated else ", uncalibrated"
    if is_no_call(call):
        return f"no call: {no_call_reason(call)}"
    if call.decision != ABSTAIN:
        return f"{call.decision.upper()} {call.confidence:.2f}" + ("" if calibrated else " (uncalibrated)")
    answer, p = leaning(call)
    if answer is None:
        return f"abstained (confidence {call.confidence:.2f}, no leaning{mark})"
    return f"abstained (confidence {call.confidence:.2f}; leans {answer.upper()}, {p:.2f} if the event is real{mark})"


def badge_call_text(call: Call) -> str:
    """A call in a few words for the event panel: "IN 0.94" (a decision) or "abstained 0.38, leans IN".

    The number is the logged confidence, the one the abstain threshold reads
    (the call's own confidence times its event's p), so a viewer sees why it
    abstained. The page's table also gives the leaning's p if the event is real.
    """
    if is_no_call(call):
        return f"no call ({no_call_reason(call)})"
    if call.decision != ABSTAIN:
        return f"{call.decision.upper()} {call.confidence:.2f}"
    answer, _ = leaning(call)
    if answer is None:
        return f"abstained {call.confidence:.2f}"
    return f"abstained {call.confidence:.2f}, leans {answer.upper()}"


def who(slot: str | None, names: dict[str, str]) -> str | None:
    """A player's display name: C2's identity for the slot, else the slot in words ("near left")."""
    if slot is None:
        return None
    return names.get(slot, slot.replace("_", " "))


def badge_kind(event: Event) -> str:
    """The badge's kind for its marker colour: bounce, hit, wall, serve or other."""
    if event.type == "serve":
        return "serve"
    if event.type == "contact":
        return SURFACE_KINDS.get(event.surface, "other")
    return "other"


def badge_text(event: Event, names: dict[str, str], mid_rally: bool = False) -> str | None:
    """The event panel's line for a contact, the serve, or a rally start with no serve seen; None otherwise.

    mid_rally: the rally log says no serve was seen (meta "starts_mid_rally").
    """
    if event.type == "rally_start":
        return "Rally start · no serve seen" if mid_rally else None
    if event.type == "serve":
        verdict = event.call("serve")
        return "Serve · " + (badge_call_text(verdict) if verdict else "no verdict")
    if event.type != "contact":
        return None
    word = SURFACE_WORDS.get(event.surface, "Contact")
    if event.surface == "floor":
        in_out = event.call("in_out")
        return f"{word} · " + (badge_call_text(in_out) if in_out else "no in/out call")
    if event.surface in WALL_SURFACES:
        return f"{word} · {event.surface}"
    if event.surface in ("racket", "player"):
        return f"{word} · {who(event.player_slot, names) or 'unknown player'}"
    return word if event.surface == "net" else f"{word} · {event.surface}"


def minimap_class(event: Event) -> str | None:
    """For a floor contact: "in", "out" or "abstain" (the minimap colour); None otherwise."""
    if event.type != "contact" or event.surface != "floor":
        return None
    in_out = event.call("in_out")
    return in_out.decision if in_out is not None else ABSTAIN


def call_entry(call: Call, calibrated: bool) -> dict:
    """One call for the page's table: kind, decision, p, confidence, leaning, text and reason."""
    answer, p_lean = leaning(call)
    # point_source (C3): an in/out call's landing point came from the "flight" fit or the "homography".
    return {"kind": call.kind, "decision": call.decision, "p": round(call.p, 4),
            "confidence": round(call.confidence, 4), "leaning": answer, "leaning_p": round(p_lean, 4),
            "text": call_text(call, calibrated), "reason": call.reason,
            "point_source": call.evidence.get("point_source")}


def event_row(event: Event, source_start: int, names: dict[str, str], calibrated: bool,
              mid_rally: bool = False) -> dict:
    """One display row for an event: clip and source frame, what happened, badge and calls."""
    return {"frame": event.frame - source_start, "source_frame": event.frame, "time_s": event.time_s,
            "event": event.type, "surface": event.surface, "side": event.side,
            "who": who(event.player_slot, names), "position_px": event.position_px, "court_m": event.court_m,
            "event_p": round(event.p, 4), "badge": badge_text(event, names, mid_rally), "kind": badge_kind(event),
            "minimap": minimap_class(event), "calls": [call_entry(c, calibrated) for c in event.calls]}


def outcome_frame(log: RallyLog) -> int:
    """Where the outcome is shown: the rally's last frame, when the point is over for the viewer.

    Not the rules' deciding frame: C2's rules can decide early and be
    overruled because play goes on (shot 80 decided at clip frame 211 of
    683), and a "Point" badge in mid-rally misleads. The deciding frame stays
    in the call's evidence and reason.
    """
    return log.end_frame - 1


def outcome_badge(outcome: Call) -> str:
    """The point's tag: its call, then the rule it rests on when version 1.1 names one
    ("Point · abstained 0.31, leans FAR WINS · double bounce, near side")."""
    rule = outcome.evidence.get("rule")
    return "Point · " + badge_call_text(outcome) + (f" · {rule}" if rule else "")


def outcome_row(log: RallyLog, source_start: int, fps: float, calibrated: bool) -> dict:
    """The rally outcome as a display row, at outcome_frame."""
    frame = outcome_frame(log)
    return {"frame": frame - source_start, "source_frame": frame, "time_s": round(frame / fps, 3),
            "event": "outcome", "surface": None, "side": None, "who": None,
            "position_px": log.outcome.evidence.get("contact_px"), "court_m": None, "event_p": None,
            "badge": outcome_badge(log.outcome), "kind": "point", "minimap": None,
            "calls": [call_entry(log.outcome, calibrated)]}


def rows_of_log(log: RallyLog, source_start: int, fps: float, names: dict[str, str]) -> list[dict]:
    """Every event of one rally log as display rows, then its outcome, in frame order."""
    calibrated = is_calibrated(log.meta)
    mid_rally = bool(log.meta.get("starts_mid_rally"))
    rows = [event_row(event, source_start, names, calibrated, mid_rally) for event in log.events]
    if log.outcome is not None:
        rows.append(outcome_row(log, source_start, fps, calibrated))
    # A stable sort keeps each frame's events in the log's order, with the outcome after them.
    return sorted(rows, key=lambda row: row["frame"])


def team_letter(slot: str | None, names: dict[str, str]) -> str:
    """"A" or "B" from the slot's identity (team_A_left -> "A"); "?" when the slot has no identity."""
    name = names.get(slot or "", "")
    return name[5] if name.startswith("team_") and len(name) > 5 else "?"


def rally_stats(log: RallyLog, number: int, source_start: int, names: dict[str, str]) -> dict:
    """One rally's running counts: after each racket hit or floor bounce in its log, the hits per team and
    the bounces per half so far. Frames are clip frames; end is exclusive."""
    hits, bounces, steps = {"A": 0, "B": 0, "?": 0}, {"near": 0, "far": 0}, []
    for event in sorted(log.contacts(), key=lambda e: e.frame):
        if event.surface == "racket":
            hits[team_letter(event.player_slot, names)] += 1
        elif event.surface == "floor" and event.side in bounces:
            bounces[event.side] += 1
        else:
            continue
        steps.append({"frame": event.frame - source_start, "hits": dict(hits), "bounces": dict(bounces)})
    return {"rally": number, "start": log.start_frame - source_start, "end": log.end_frame - source_start,
            "steps": steps}


def stats_line(stats: dict, frame: int) -> str | None:
    """The event panel's top line at a clip frame, or None outside every rally.

    stats: events.json's rally_stats ({"fps", "rallies"}). Only events the
    log has made by this frame count. Example: "Rally 1 · 0:12 · hits A 4, B 3
    · bounces 4 near, 2 far" (a "? n" joins the hits when a hitter's team is unknown).
    """
    rally = next((r for r in stats["rallies"] if r["start"] <= frame < r["end"]), None)
    if rally is None:
        return None
    done = [step for step in rally["steps"] if step["frame"] <= frame]
    hits = done[-1]["hits"] if done else {"A": 0, "B": 0, "?": 0}
    bounces = done[-1]["bounces"] if done else {"near": 0, "far": 0}
    seconds = int((frame - rally["start"]) / stats["fps"])
    teams = f"hits A {hits['A']}, B {hits['B']}" + (f", ? {hits['?']}" if hits["?"] else "")
    return (f"Rally {rally['rally']} · {seconds // 60}:{seconds % 60:02d} · {teams} · "
            f"bounces {bounces['near']} near, {bounces['far']} far")


def parse_logs(data: dict) -> list[RallyLog]:
    """Rally logs from one rally file: a single log (C2's layout) or {"rallies": [...]}."""
    raw = data["rallies"] if "rallies" in data else [data]
    return [RallyLog.from_json(json.dumps(r)) for r in raw]


def build_events(logs: list[RallyLog] | None, source_start: int, fps: float, names: dict[str, str]) -> dict:
    """events.json: status "ready" with the valid logs and their rows, or "pending" without logs.

    source_start: the clip's first source frame; fps: the source frame rate.
    A log that fails event_log validation is left out and its problems listed.
    """
    if logs is None:
        return {"status": "pending", "calibrated": False, "rallies": [], "rows": [], "invalid": [],
                "rally_stats": {"fps": fps, "rallies": []}}
    valid, invalid = [], []
    for log in logs:
        problems = log.validate()
        if problems:
            invalid.append({"rally_id": log.rally_id, "problems": problems})
        else:
            valid.append(log)
    rows = [row for log in valid for row in rows_of_log(log, source_start, fps, names)]
    in_order = sorted(valid, key=lambda log: log.start_frame)
    stats = {"fps": fps, "rallies": [rally_stats(log, k + 1, source_start, names) for k, log in enumerate(in_order)]}
    return {"status": "ready", "calibrated": bool(valid) and all(is_calibrated(log.meta) for log in valid),
            "rallies": [json.loads(log.to_json()) for log in valid], "rows": rows, "invalid": invalid,
            "rally_stats": stats}
