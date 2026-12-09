"""QA (session L, item 1a): the serve, checked by its own bounce (padel.viz.serve_bounce), per demo clip and per
labelled dev rally. Display only: reads the frozen derived data, the rally logs (calls version 1.1) and session K's
fits (data/demo_v2/), writes nothing under data/derived/ and scores nothing.

Prints, per shot, every floor bounce beside a player's feet with the test's numbers and verdict, the logged serve
and what the test says about its bounce, and on the dev rallies the labelled serves and racket hits against it.
--json writes the rows to data/scratch_l/serve_bounce.json for the page step and the sheets.

Usage:
    python src/scripts/qa_serve_bounce.py [--json]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from padel import paths
from padel.events.calls_v1_1 import apply_calls_version
from padel.io.derived import shot_name
from padel.viz import before_log as bl
from padel.viz import serve_bounce as sb
from padel.viz.events_data import parse_logs

REPO = paths.ROOT
ROTTERDAM = REPO / "data" / "derived"
KUWAIT = REPO / "data" / "runs" / "kuwait_2026" / "derived"
DEV_LABELS = paths.LABELS / "dev" / "rallies.json"
FPS = 30000 / 1001              # both sources' frame rate (shots.json "30000/1001")
LABEL_MATCH_FRAMES = 3          # a test row's hit matches a labelled hit this close
# The shots looked at: the demo clips (with session K's fit) and the dev rallies with labels (no fit).
DEV_RALLY_SHOTS = (7, 30, 34, 50, 80)


def demo_clips() -> list[dict]:
    """The demo page's clips (src/demo/data/clips.json)."""
    return json.loads((paths.DEMO / "data" / "clips.json").read_text())["clips"]


def load_shot(shot_id: int, derived: Path, clip_id: str | None, source_start: int) -> dict:
    """Everything the test reads about one shot, in source frames (padel.viz.before_log.load_shot), plus its logs."""
    shot = bl.load_shot(shot_id, derived, clip_id, source_start, FPS)
    return shot | {"logs": rally_logs(shot_id, derived)}


def rally_logs(shot_id: int, derived: Path) -> list:
    """The shot's rally logs with calls version 1.1, as the page shows them."""
    path = derived / "events" / "rallies" / shot_name(shot_id, ".json")
    return [apply_calls_version(log, "1.1") for log in parse_logs(json.loads(path.read_text()))]


def logged_serve(logs: list) -> dict | None:
    """The first logged serve: its hit frame, slot and its bounce's frame (the bounce_behind_line evidence)."""
    for log in sorted(logs, key=lambda lg: lg.start_frame):
        serve = next((e for e in log.events if e.type == "serve"), None)
        if serve is not None:
            bounce = serve.call("bounce_behind_line")
            return {"frame": serve.frame, "slot": serve.player_slot, "rally_start": log.start_frame,
                    "bounce_frame": bounce.evidence.get("frame") if bounce else None}
    return None


def logged_serve_verdict(rows: list[dict], serve: dict | None, shot: dict) -> dict | None:
    """The test on the logged serve's own bounce with the logged server (whether or not the test's own pass
    picked that bounce)."""
    if serve is None or serve["bounce_frame"] is None:
        return None
    frame = serve["bounce_frame"]
    player = next((p for p in shot["players"].get(frame, []) if p.get("slot") == serve["slot"]), None)
    if player is None:
        return {"verdict": "server not tracked at the bounce"}
    bounce = {"frame": frame, "ball_px": None, "source": "logged serve's bounce"}
    return sb.test_bounce(bounce, player, shot)


def print_rows(name: str, rows: list[dict], start: int, fps: float) -> None:
    """One line per tested bounce, in clip seconds."""
    for r in rows:
        hit = f"hit {(r['hit_frame'] - start) / fps:6.2f}" if r.get("hit_frame") else "no hit      "
        print(f"  {name} bounce {(r['bounce_frame'] - start) / fps:6.2f} s ({r['bounce_frame']}) {r['slot']:10s} "
              f"{hit} feet {r.get('feet_distance_m')} m | pts {r.get('points_before')}/{r.get('points_between')} "
              f"outside {r.get('outside_body')} side {r.get('sideways_box')} vert {r.get('vertical_box')} "
              f"drop {r.get('drop_m')} over {r.get('came_over')} after {r.get('crossing_after')} "
              f"-> {r['verdict']}{' + SERVE' if sb.is_serve(r) else ''}  [{r['bounce_source']}]")


def dev_check(shot_id: int, rows: list[dict], labels: list[dict]) -> list[dict]:
    """Each labelled serve and each labelled non-serve racket hit of the shot, with the test's verdict there."""
    out = []
    for rally in (r for r in labels if r["shot_id"] == shot_id):
        serve_frame = rally["serve"]["hit_frame"]
        for c in rally["contacts"]:
            if c["type"] != "racket":
                continue
            match = [r for r in rows if r.get("hit_frame") and abs(r["hit_frame"] - c["frame"]) <= LABEL_MATCH_FRAMES]
            verdicts = sorted({r["verdict"] for r in match})
            out.append({"shot": shot_id, "frame": c["frame"], "serve": c["frame"] == serve_frame,
                        "verdicts": verdicts})
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    labels = json.loads(DEV_LABELS.read_text())["rallies"]
    shots = [(c["id"], c["shot_id"], KUWAIT if c["id"].startswith("kuwait_") else ROTTERDAM, c["source_start_frame"])
             for c in demo_clips()]
    shots += [(f"dev_{s:03d}", s, ROTTERDAM, None) for s in DEV_RALLY_SHOTS if f"shot_{s:03d}" not in
              [c["id"] for c in demo_clips()]]
    out, checks = {}, []
    for name, shot_id, derived, start in shots:
        shot = load_shot(shot_id, derived, name if start is not None else None, start or 0)
        first = start if start is not None else int(shot["track"]["frame"][0])
        rows = sb.test_clip(shot)
        serve = logged_serve(shot["logs"])
        on_serve = logged_serve_verdict(rows, serve, shot)
        at_cut = sb.serve_at_first_frame(shot, first)
        before_return = sb.serve_before_return(shot, on_serve)
        print(f"{name}: serve at the first frame: {at_cut}; serve before the logged one: {before_return}")
        print(f"{name} (shot {shot_id}): logged serve {serve and (serve['frame'] - first) / shot['fps']:.2f} s "
              f"{serve and serve['slot']} its bounce: {on_serve and on_serve['verdict']}" if serve else
              f"{name} (shot {shot_id}): no logged serve")
        print_rows(name, rows, first, shot["fps"])
        if on_serve and "bounce_frame" in on_serve:
            print_rows(name + " LOGGED", [on_serve], first, shot["fps"])
        if derived == ROTTERDAM and shot_id in DEV_RALLY_SHOTS:
            checks += dev_check(shot_id, rows, labels)
        out[name] = {"shot_id": shot_id, "source_start": first, "rows": rows, "logged_serve": serve,
                     "logged_serve_test": on_serve, "serve_at_first_frame": at_cut,
                     "serve_before_logged": before_return}
    print("\nDev: labelled racket hits and the test's verdicts there")
    for c in checks:
        print(" ", c)
    if args.json:
        (REPO / "data" / "scratch_l" / "serve_bounce.json").write_text(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()
