"""Session L (display only): the serve checked by its own bounce, and the play before the rally log's start.

For each demo clip, from the frozen pipeline's own data (read only) and session K's fits:
- the serve block of the logged serve gets one line from padel.viz.serve_bounce's test on its bounce ("Server's
  own bounce: seen (...)", "not seen: the ball came over the net ...", or "not tracked"), and where the ball came
  over the net, K2's "Server's bounce" tag reads "Bounce (came over the net, not the server's own)";
- a serve the log does not have is shown where it falls: found by its own bounce (the test), with a serve block
  built the way the pipeline builds the logged one; or, where its own bounce is not tracked, found where it lands
  (serve_bounce.serve_at_first_frame and serve_before_return), with a shorter block;
- the contact candidates before the first rally's start, with the type and hitter the type stage gave them, as
  rows like the log's, under a header line that says what the serve check found (events.json "before_log").
The rally logs, the scores and the labels do not change; nothing here is scored.
"""

from __future__ import annotations

import json
from pathlib import Path

from padel.events import serve_calls as sc
from padel.events.calls_v1_1 import no_call_if_no_evidence, point_call, rule_contact
from padel.events.decision import default_threshold, load_events_config
from padel.events.rally_builder import RULE_TYPES, contact_event, serve_event
from padel.events.shot_contacts import contacts_path, load_calibration, track_path
from padel.events.write_rallies import shot_context
from padel.io.ball_tracks import read_track
from padel.io.derived import (REPO_ROOT, ball_model_name, load_court_samples, load_players, nearest_sample,
                              set_derived_dir)
from padel.io.event_log import Event
from padel.viz import serve_bounce as sb
from padel.viz.events_data import badge_call_text, call_entry, event_row, is_calibrated, who
from padel.viz.serve_block import serve_event_block
from padel.viz.tags import mark_tags

FITS = REPO_ROOT / "data" / "demo_v2"
FIT_FLOOR_HEIGHT_M = 0.3        # a fit knot this low is a floor bounce candidate
SAME_BOUNCE_FRAMES = 3          # a candidate this close to the server's bounce row is that bounce
OVER_BADGE = "Bounce (came over the net, not the server's own)"
FOUND_BY_BOUNCE = "Serve (found by its own bounce, not in the rally log)"
FOUND_BY_LANDING = "Serve (found where it lands, its own bounce not seen; not in the rally log)"
NOT_SCORED = "not in the rally log, not scored"


def load_fit(clip_id: str, fits_dir: Path = FITS) -> dict | None:
    """Session K's fit of a demo clip (the later full run where it solved as many chains), else None.
    fits_dir: where the fits are (an app run keeps its own, session M)."""
    fits = [json.loads(p.read_text()) for p in (fits_dir / f"{clip_id}.full.json", fits_dir / f"{clip_id}.json")
            if p.exists()]
    return max(fits, key=lambda fit: len(fit["chains"])) if fits else None


def fit_points_and_floor(fit: dict | None, source_start: int) -> tuple[dict, list[dict]]:
    """{source frame: [x, y, z]} over the fit's flights, and its knots within FIT_FLOOR_HEIGHT_M of the floor."""
    points, floor = {}, []
    for chain in (fit or {}).get("chains", []):
        for flight in chain["flights"]:
            for k, point in enumerate(flight["points_m"]):
                points[flight["first"] + k + source_start] = point
    for chain in (fit or {}).get("chains", []):
        for knot in chain["knots"]:
            frame = knot["frame"] + source_start
            if frame in points and points[frame][2] <= FIT_FLOOR_HEIGHT_M:
                floor.append({"frame": frame, "ball_px": None, "source": f"fit knot ({knot['source']})"})
    return points, floor


def load_shot(shot_id: int, derived: Path, clip_id: str | None, source_start: int, fps: float,
              fits_dir: Path = FITS) -> dict:
    """Everything the serve test reads about one shot (source frames), from the derived folder (read only)."""
    set_derived_dir(derived)
    track = read_track(track_path(shot_id, ball_model_name()))
    court = load_court_samples(shot_id)
    points, floor = fit_points_and_floor(load_fit(clip_id, fits_dir) if clip_id else None, source_start)
    seen = {int(f): xy for f, xy in zip(track["frame"], track["xy"]) if xy[0] == xy[0]}
    floor = [dict(k, ball_px=[float(v) for v in seen[k["frame"]]]) for k in floor if k["frame"] in seen]
    return {"track": track, "players": load_players(shot_id), "H_at": lambda f: nearest_sample(f, *court),
            "contacts": json.loads(contacts_path(shot_id).read_text())["contacts"], "fit_points": points,
            "fit_floor": floor, "fps": fps}


def logged_serve_test(shot: dict, serve: Event) -> dict | None:
    """The test on the logged serve's own bounce (its bounce_behind_line evidence frame) with the logged server."""
    bounce = serve.call("bounce_behind_line")
    frame = bounce.evidence.get("frame") if bounce else None
    player = next((p for p in shot["players"].get(frame, []) if p.get("slot") == serve.player_slot), None)
    if frame is None or player is None:
        return None
    return sb.test_bounce({"frame": frame, "ball_px": None, "source": "logged serve's bounce"}, player, shot)


def bounce_line(test: dict | None) -> dict:
    """The serve block's new line: what the test says about the server's own bounce."""
    if test is None or test["verdict"] in (sb.NOT_TRACKED, sb.NO_HIT):
        return {"text": "Server's own bounce: not tracked", "called": False}
    if test["verdict"] == sb.OVER:
        return {"text": "Server's own bounce: not seen: the ball came over the net just before this hit, so it "
                        "looks like a return, not a serve", "called": False}
    if test["verdict"] == sb.ARRIVED:
        return {"text": "Server's own bounce: not seen: the ball arrived beside the server, it was not dropped",
                "called": False}
    return {"text": f"Server's own bounce: seen (dropped about {test['drop_m']:.1f} m beside their feet, "
                    f"{test['sideways_cm']} cm sideways)", "called": False}


def found_serve_event(shot: dict, row: dict, ctx: dict) -> Event | None:
    """A serve the test found, as the pipeline builds a logged serve's event (padel.events.rally_builder.
    serve_event, then calls version 1.1's no-calls); None when its heights or its bounce contact are missing."""
    hit = next(c for c in shot["contacts"] if c["frame"] == row["hit_frame"])
    bounce = next((c for c in shot["contacts"] if c["frame"] == row["bounce_frame"]), None)
    server = sc.player_in_slot(shot["players"].get(hit["frame"], []), row["slot"])
    camera = nearest_sample(hit["frame"], *ctx["cameras"])
    height, hips = sc.hit_height(hit, server, camera), sc.hip_height_m(server, camera)
    if bounce is None or height is None or hips is None:
        return None
    serve = {**hit, "player_slot": row["slot"], "self_bounce": bounce, "hit_height_m": round(height, 3),
             "hip_height_m": round(hips, 3), "flight_height_m": sc.flight_height(hit)}
    event = serve_event(serve, shot["contacts"], ctx, f"found_{hit['frame']}")
    event.calls = [no_call_if_no_evidence(call) for call in event.calls]
    return event


def serve_row(frame: int, source_start: int, fps: float, badge: str, block: dict, ball_px: dict,
              before_log: bool, slot: str) -> dict:
    """A display row for a serve the log does not have, with its own serve block and the server's slot."""
    return {"frame": frame - source_start, "source_frame": frame, "time_s": round(frame / fps, 3),
            "event": "found_serve", "surface": None, "side": slot.split("_")[0], "who": None, "slot": slot,
            "position_px": ball_px.get(frame - source_start), "court_m": None, "event_p": None, "badge": badge,
            "kind": "serve", "minimap": None, "calls": [], "tag": "shown", "serve_block": block,
            "before_log": before_log, "from": f"session L's serve check; {NOT_SCORED}"}


def landing_block(found: dict, names: dict, at_first_frame: bool, source_start: int, fps: float) -> dict:
    """The short block of a serve found where it lands: server, own bounce not tracked, where it lands."""
    end = found["slot"].split("_")[0]
    why = " (before the clip's first frame)" if at_first_frame else ""
    landing = (found["landing_frame"] - source_start) / fps
    box = found["box"].replace("_", " ")
    return {"lines": [{"text": f"Server: {who(found['slot'], names)}, {end} side", "called": False},
                      {"text": f"Server's own bounce: not tracked{why}", "called": False},
                      {"text": f"Lands in the box: its first bounce, at {landing:.2f} s, is in the {box} service "
                               "box (floor homography; not a call)", "called": False}],
            "verdict": {"text": "Not in the rally log, not scored", "called": False}}


def pre_log_rows(shot: dict, log, ctx: dict, source_start: int, names: dict, skip_frames: list[int]) -> list[dict]:
    """The contact candidates before the log's start as display rows, built as the log's own contacts are
    (rally_builder.contact_event: floor contacts carry their in/out call), each marked before_log. Candidates
    within SAME_BOUNCE_FRAMES of a frame in skip_frames (the server's bounce row) are that row, so left out."""
    rows = []
    for k, c in enumerate(c for c in shot["contacts"] if c["frame"] < log.start_frame):
        if any(abs(c["frame"] - f) <= SAME_BOUNCE_FRAMES for f in skip_frames):
            continue
        H = nearest_sample(c["frame"], *ctx["court"])
        if H is None:
            continue
        event = contact_event(c, f"before_c{k:02d}", ctx["fps"], H, ctx["sigma_px"], ctx["threshold"],
                              ctx.get("sigma_multiplier", 1.0))
        event.calls = [no_call_if_no_evidence(call) for call in event.calls]
        row = event_row(event, source_start, names, is_calibrated(log.meta))
        rows.append(row | {"before_log": True, "from": f"contact stage, before the rally log's start; {NOT_SCORED}"})
    return rows


def pre_log_point_row(rows: list[dict], log, source_start: int, fps: float) -> dict | None:
    """Version 1.1's point rule on the contacts before the log; a row only where it finds the point's end."""
    events = [Event(f"p{k}", "contact", r["source_frame"], r["time_s"], p=r["event_p"], surface=r["surface"],
                    side=r["side"], position_px=r["position_px"]) for k, r in enumerate(rows)]
    contacts = [rule_contact(e) for e in events if e.surface in RULE_TYPES]
    mesh_ends_point = load_events_config()["rules"]["mesh_after_bounce_ends_point"]
    call = point_call(contacts, default_threshold(), mesh_ends_point)
    if call.evidence.get("no_call") or "frame" not in call.evidence:
        return None
    frame = call.evidence["frame"]
    return {"frame": frame - source_start, "source_frame": frame, "time_s": round(frame / fps, 3),
            "event": "outcome", "surface": None, "side": None, "who": None, "position_px": None, "court_m": None,
            "event_p": None, "badge": f"Point ({NOT_SCORED}) · {badge_call_text(call)}", "kind": "point",
            "minimap": None, "calls": [call_entry(call, is_calibrated(log.meta))], "tag": "shown",
            "before_log": True}


def header(log, start_serve_s: float | None, shown_rows: int, source_start: int, fps: float) -> str | None:
    """The header line over the play before the log (the brief's cases); None where nothing before it shows."""
    log_s = (log.start_frame - source_start) / fps
    if start_serve_s is not None:
        return (f"Start of this point, before the log picks it up at {log_s:.2f} s: serve at {start_serve_s:.2f} s "
                f"({NOT_SCORED})")
    if not shown_rows:
        return None
    if log.meta.get("starts_mid_rally"):
        return f"Rally under way when the clip starts: its serve is before the first frame ({NOT_SCORED})"
    return "Before the serve: play not in the rally log (not scored)"


def found_serve_rows(shot: dict, rows: list[dict], logged_hit: int | None, ctx: dict, clip: dict, names: dict,
                     ball_px: dict, log_start: int) -> list[dict]:
    """A row per serve the bounce test finds that the log does not have, with its serve block (K2's lines from the
    serve's calls, built the pipeline's way, then the new line)."""
    out, start, fps = [], clip["source_start_frame"], clip["fps"]
    for row in rows:
        if not sb.is_serve(row) or (logged_hit is not None and abs(row["hit_frame"] - logged_hit) <= SAME_BOUNCE_FRAMES):
            continue
        event = found_serve_event(shot, row, ctx)
        block = serve_event_block(event, start, fps, names, default_threshold()) if event else {"lines": [],
                                                                                                "verdict": None}
        block["lines"].append(bounce_line(row))
        out.append(serve_row(row["hit_frame"], start, fps, FOUND_BY_BOUNCE, block, ball_px,
                             row["hit_frame"] < log_start, row["slot"]))
    return out


def landing_serve_rows(shot: dict, test: dict | None, clip: dict, names: dict, ball_px: dict) -> list[dict]:
    """A row for a serve found where it lands: at the clip's first frame, or the hit a logged "serve" returned."""
    start, fps, out = clip["source_start_frame"], clip["fps"], []
    for found, at_first in ((sb.serve_at_first_frame(shot, start), True), (sb.serve_before_return(shot, test), False)):
        if found is not None:
            block = landing_block(found, names, at_first, start, fps)
            out.append(serve_row(found["hit_frame"], start, fps, FOUND_BY_LANDING, block, ball_px, True,
                                 found["slot"]))
    return out


def add_before_log(clip: dict, events: dict, logs: list, names: dict, overlay: dict, derived: Path,
                   fits_dir: Path = FITS) -> dict:
    """Add session L's display data to a clip's events.json (in place): the serve block's new line, the server's
    bounce tag where the ball came over the net, the serves the log does not have, the rows before the log and
    their header. Returns the serve check's numbers for the QA. fits_dir: where session K's fits are."""
    start, fps = clip["source_start_frame"], clip["fps"]
    shot = load_shot(clip["shot_id"], derived, clip["id"], start, fps, fits_dir)
    ctx = shot_context(clip["shot_id"], load_calibration())
    ball_px = {frame: [x, y] for frame, x, y, _kind in overlay["ball"]}
    first_log = min(logs, key=lambda lg: lg.start_frame)
    logged = next((e for lg in sorted(logs, key=lambda lg: lg.start_frame) for e in lg.events if e.type == "serve"),
                  None)
    test = logged_serve_test(shot, logged) if logged else None
    if events.get("serve_block"):
        events["serve_block"]["lines"].append(bounce_line(test))
    bounce_rows = [r for r in events["rows"] if r["event"] == "server_bounce"]
    for row in bounce_rows:
        if test and test["verdict"] == sb.OVER:
            row["badge"] = OVER_BADGE
    tested = sb.test_clip(shot)
    found = found_serve_rows(shot, tested, logged.frame if logged else None, ctx, clip, names, ball_px,
                             first_log.start_frame)
    landing = landing_serve_rows(shot, test, clip, names, ball_px)
    before = pre_log_rows(shot, first_log, ctx, start, names, [r["source_frame"] for r in bounce_rows])
    counts = mark_tags(before)
    shown = [r for r in before + landing if r.get("badge") and r["tag"] == "shown"]
    serve_s = (landing[0]["frame"] / fps) if landing else None
    point = None if serve_s is not None else pre_log_point_row(before, first_log, start, fps)
    events["rows"] = sorted(events["rows"] + before + landing + found + ([point] if point else []),
                            key=lambda r: r["frame"])
    text = header(first_log, serve_s, len(shown), start, fps)
    events["before_log"] = {"until": first_log.start_frame - start, "text": text} if text else None
    events["before_log_tag_counts"] = counts
    return {"logged_serve_test": test, "found": [r["frame"] for r in found], "landing": [r["frame"] for r in landing],
            "before_rows": len(before), "before_shown": len(shown), "header": text}

