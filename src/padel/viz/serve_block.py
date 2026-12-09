"""The serve's details and the line before the serve, for the demo page (session K2). Display only.

Everything comes from the rally log's serve event, with the calls the page shows (calls version 1.1):
- who served (team and side);
- the server's own bounce before the hit: its frame is the bounce_behind_line call's evidence frame, which can
  fall before the rally log's start, so the page also gets it as its own row ("Server's bounce");
- the server behind the line, the hit below the waist and the serve landing in the box;
- the verdict, as version 1.1 gives it.
Each check gives its p (the probability of the line's statement if the event is real) and "called" or "no call"
from the call's logged confidence against the abstain threshold; a check nobody saw says "not seen".
Nothing here calls anything new or changes a rally log, and nothing is scored.

Before the first tag, the page shows one line from what the clip's sheet (src/demo/qa/k2/before_first_tag_<clip>.jpg)
shows there, so the panel is not empty for the seconds before the serve.
"""

from __future__ import annotations

from padel.io.event_log import ABSTAIN, Call, Event, RallyLog
from padel.viz.events_data import badge_call_text, call_entry, is_calibrated, who

# The serve's checks after the server's bounce, in the block's order, with each line's words.
CHECK_WORDS = (("server_behind_line", "Server behind the line"), ("below_waist", "Hit below the waist"),
               ("lands_in_box", "Lands in the box"))
# What each demo clip shows before its first tag, read by eye on its sheet (session K2): None where the sheet
# shows no contact before the first tag, else what it shows. A clip not listed gets no line.
BEFORE_FIRST_TAG = {
    "shot_020": "the previous point, then the ball passed to the server",
    "shot_018": "the ball passed to the server",
    "shot_067": "play (the rally was under way at the cut)",
    "kuwait_shot_003": "the ball passed to the server",
    "kuwait_shot_015": None,
    "shot_032": None,
    "shot_080": None,
    "shot_030": None,
}
READY_TEXT = "Before the serve: players getting ready"


def find_serve(logs: list[RallyLog]) -> tuple[RallyLog, Event] | None:
    """The first serve event of a clip's rally logs, with its log; None when no log has one."""
    for log in sorted(logs, key=lambda lg: lg.start_frame):
        serve = next((e for e in log.events if e.type == "serve"), None)
        if serve is not None:
            return log, serve
    return None


def seen(call: Call | None) -> bool:
    """False for a check nobody saw: missing, version 1.1's no-call, or evidence saying "seen": False."""
    return call is not None and not call.evidence.get("no_call") and call.evidence.get("seen", True) is not False


def check_text(call: Call, threshold: float) -> str:
    """"p 1.00, no call (0.43 < 0.90)" or "p 0.97, called YES (0.93 >= 0.90)": the logged confidence decides."""
    if call.decision == ABSTAIN:
        return f"p {call.p:.2f}, no call ({call.confidence:.2f} < {threshold:.2f})"
    return f"p {call.p:.2f}, called {call.decision.upper()} ({call.confidence:.2f} >= {threshold:.2f})"


def check_line(words: str, call: Call | None, threshold: float) -> dict:
    """One check's line: {"text", "called"}; "not seen" when nobody saw it."""
    if not seen(call):
        return {"text": f"{words}: not seen", "called": False}
    return {"text": f"{words}: {check_text(call, threshold)}", "called": call.decision != ABSTAIN}


def bounce_line(call: Call | None, source_start: int, fps: float, threshold: float) -> dict:
    """The server's bounce before the hit: its clip time and frame and whether it was behind the line."""
    if not seen(call) or call.evidence.get("frame") is None:
        return {"text": "Server's bounce: not seen", "called": False}
    frame = call.evidence["frame"] - source_start
    return {"text": f"Server's bounce at {frame / fps:.2f} s (frame {frame}), behind the line: "
                    f"{check_text(call, threshold)}", "called": call.decision != ABSTAIN}


def serve_block(logs: list[RallyLog], source_start: int, fps: float, names: dict[str, str],
                threshold: float) -> dict | None:
    """The serve's block: {"frame" (clip frame), "lines" (who, bounce, three checks), "verdict"}; None when
    no log has a serve. Lines are {"text", "called"}."""
    found = find_serve(logs)
    if found is None:
        return None
    return serve_event_block(found[1], source_start, fps, names, threshold)


def serve_event_block(serve: Event, source_start: int, fps: float, names: dict[str, str], threshold: float) -> dict:
    """The block of one serve event (the log's, or one session L builds the same way): see serve_block."""
    side = serve.player_slot.split("_")[0] if serve.player_slot else "unknown"
    lines = [{"text": f"Server: {who(serve.player_slot, names) or 'unknown player'}, {side} side", "called": False},
             bounce_line(serve.call("bounce_behind_line"), source_start, fps, threshold)]
    lines += [check_line(words, serve.call(kind), threshold) for kind, words in CHECK_WORDS]
    verdict = serve.call("serve")
    return {"frame": serve.frame - source_start, "lines": lines,
            "verdict": {"text": "Verdict (calls version 1.1): " + (badge_call_text(verdict) if verdict else "none"),
                        "called": verdict is not None and verdict.decision != ABSTAIN}}


def server_bounce_row(logs: list[RallyLog], source_start: int, fps: float, ball_px: dict[int, list[float]],
                      threshold: float) -> dict | None:
    """The server's bounce as a display row like events_data.event_row's (event "server_bounce", kind "serve"),
    at its evidence frame; None when there is no serve or its bounce was not seen. ball_px: clip frame ->
    the page's ball point (source pixels), for the tag's ring."""
    found = find_serve(logs)
    call = found[1].call("bounce_behind_line") if found else None
    if not seen(call) or call.evidence.get("frame") is None:
        return None
    log, serve = found
    source_frame = call.evidence["frame"]
    frame = source_frame - source_start
    return {"frame": frame, "source_frame": source_frame, "time_s": round(source_frame / fps, 3),
            "event": "server_bounce", "surface": "floor", "side": serve.player_slot.split("_")[0], "who": None,
            "position_px": ball_px.get(frame), "court_m": call.evidence.get("court_m"), "event_p": round(serve.p, 4),
            "badge": f"Server's bounce · behind the line, p {call.p:.2f}", "kind": "serve", "minimap": None,
            "calls": [call_entry(call, is_calibrated(log.meta))], "tag": "shown",
            "from": "the serve's evidence (bounce_behind_line); not a row of the rally log"}


def before_first_tag(clip_id: str, rows: list[dict], fps: float) -> dict | None:
    """The panel's line before the clip's first tag: {"until" (clip frame of the first tag), "text"}; None for a
    clip whose sheet was not read or a clip with no tag."""
    tagged = [row["frame"] for row in rows if row.get("badge") and row.get("tag", "shown") == "shown"]
    if clip_id not in BEFORE_FIRST_TAG or not tagged:
        return None
    until, what = min(tagged), BEFORE_FIRST_TAG[clip_id]
    return {"until": until, "text": READY_TEXT if what is None else f"Not logged before {until / fps:.2f} s: {what}"}
