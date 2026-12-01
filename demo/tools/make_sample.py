"""Write SYNTHETIC sample data for the demo page: demo/data/sample/{events,overlay,scouting}.json.

Nothing here comes from a model. A made-up rally (serve, bounces, a return,
a glass contact, a double bounce) and made-up player tracks are pushed
through the real rules engine (padel.events) and scouting code
(padel.scouting), so the page shows exactly the formats the pipeline will
write. The page labels this clip as synthetic.

The matching video is a 5 s ffmpeg test pattern (not committed):
    ffmpeg -f lavfi -i "testsrc=size=1920x1080:rate=30000/1001" -t 5 -pix_fmt yuv420p demo/media/sample.mp4

Usage:
    python demo/tools/make_sample.py
"""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np

from padel.events import in_out, rally, serve
from padel.io.event_log import Call, Event, RallyLog
from padel.scouting.report import load_scouting_config, scouting_report
from padel.scouting.tracks import Segment, moving_average

OUT = Path(__file__).resolve().parents[1] / "data" / "sample"
FPS = 30000 / 1001
N_FRAMES = 150                       # 5 s
THRESHOLD = 0.9
# A broadcast-like view: where the main camera puts the court's corners (1080p).
COURT_TO_IMAGE = cv2.getPerspectiveTransform(np.float32([[0, 0], [10, 0], [0, 20], [10, 20]]),
                                             np.float32([[223, 926], [1697, 926], [591, 300], [1346, 300]]))
IMAGE_TO_COURT = np.linalg.inv(COURT_TO_IMAGE)
SERVE_CFG = {"ball_sigma_px": 4.0, "hip_sigma_px": 8.0, "min_keypoint_score": 0.3,
             "foot_forward_margin_m": 0.15, "foot_sigma_m": 0.10}
# (frame, surface, side, court point of the ball on the floor or the hitter, detection p, player slot).
# The bounce at frame 70 lands 3 cm inside the side line, so its in/out call abstains.
CONTACTS = [(10, "racket", "near", (7.5, 1.2), 0.97, "near_right"), (32, "floor", "far", (2.4, 14.1), 0.93, None),
            (44, "racket", "far", (2.0, 17.5), 0.95, "far_left"), (70, "floor", "near", (9.97, 4.5), 0.99, None),
            (82, "glass", "near", (8.0, 0.0), 0.99, None), (101, "floor", "near", (7.2, 2.0), 0.99, None)]


def to_image(point_m) -> list[float]:
    """Court metres -> image pixels with the synthetic camera."""
    x, y = cv2.perspectiveTransform(np.array([[point_m]], dtype=float), COURT_TO_IMAGE)[0, 0]
    return [round(float(x), 1), round(float(y), 1)]


def player_court_positions(frame: int) -> dict[str, tuple[float, float]]:
    """Made-up court positions (m) of the four players at a frame: gentle side-to-side drifts."""
    t = frame / FPS
    return {"near_left": (2.5 + 0.8 * np.sin(t), 2.0 + 0.5 * t / 5), "near_right": (7.5 + 0.6 * np.cos(1.3 * t), 1.5),
            "far_left": (2.2 + 0.7 * np.sin(0.9 * t), 17.5 - 1.5 * t / 5), "far_right": (7.0, 16.0 + 0.4 * np.sin(t))}


def player_box(slot: str, court_xy) -> list[float]:
    """A box standing on the foot point; far players are drawn smaller, as the camera sees them."""
    foot = to_image(court_xy)
    height = 230 if slot.startswith("near") else 120
    return [foot[0] - height * 0.22, foot[1] - height, foot[0] + height * 0.22, foot[1]]


def ball_position(frame: int) -> list[float] | None:
    """Ball in the image: straight lines between contacts, lifted into arcs; hidden after the last contact."""
    frames = [c[0] for c in CONTACTS]
    if not frames[0] <= frame <= frames[-1]:
        return None
    k = max(i for i, f in enumerate(frames) if f <= frame)
    if k == len(frames) - 1:
        return to_image(CONTACTS[k][3])
    f0, p0 = CONTACTS[k][0], CONTACTS[k][3]
    f1, p1 = CONTACTS[k + 1][0], CONTACTS[k + 1][3]
    s = (frame - f0) / (f1 - f0)
    a, b = np.array(to_image(p0)), np.array(to_image(p1))
    x, y = a + s * (b - a)
    return [round(float(x), 1), round(float(y - 260 * s * (1 - s)), 1)]


def overlay() -> dict:
    """Per-frame ball and players for the canvas overlay, and court lines for the minimap."""
    frames = []
    for frame in range(N_FRAMES):
        players = [{"slot": slot, "box": [round(v, 1) for v in player_box(slot, xy)],
                    "court_m": [round(float(xy[0]), 2), round(float(xy[1]), 2)]}
                   for slot, xy in player_court_positions(frame).items()]
        frames.append({"frame": frame, "ball": ball_position(frame), "players": players})
    return {"synthetic": True, "fps": FPS, "frames": frames}


def serve_event() -> Event:
    """The serve at frame 10 with its four checks and verdict, from the real serve rules."""
    ball_px = to_image((7.5, 1.2))
    hips = [[0.0, 0.0, 0.0]] * 17
    hips[11], hips[12] = [ball_px[0] - 20, ball_px[1] - 150, 0.9], [ball_px[0] + 15, ball_px[1] - 148, 0.9]
    checks = {"below_waist": serve.below_waist_call(10, tuple(ball_px), hips, SERVE_CFG, THRESHOLD),
              "bounce_behind_line": serve.bounce_behind_line_call(10, (7.6, 1.0), 0.08, "near", THRESHOLD),
              "server_behind_line": serve.server_behind_line_call(10, (7.5, 1.1), "near", SERVE_CFG, THRESHOLD),
              "lands_in_box": serve.lands_in_box_call(32, tuple(to_image((2.4, 14.1))), IMAGE_TO_COURT, 4.0,
                                                      "near_right", THRESHOLD)}
    verdict = serve.serve_verdict(10, checks, touched_net=False, mesh_after_bounce=False)
    return Event("e01", "serve", 10, round(10 / FPS, 3), 0.97, None, "near", ball_px, None,
                 list(checks.values()) + [verdict], "near_right")


def contact_events() -> list[Event]:
    """One event per contact; floor contacts carry an in/out call from the real in/out rule."""
    events = []
    for i, (frame, surface, side, point_m, p, slot) in enumerate(CONTACTS, start=2):
        px = to_image(point_m)
        calls = [in_out.in_out_call(frame, tuple(px), IMAGE_TO_COURT, 4.0, THRESHOLD)] if surface == "floor" else []
        court = [round(float(v), 3) for v in point_m] if surface == "floor" else None
        events.append(Event(f"e{i:02d}", "contact", frame, round(frame / FPS, 3), p, surface, side, px, court,
                            calls, slot))
    return events


def rally_log() -> RallyLog:
    """The synthetic rally as the pipeline would log it."""
    contacts = [{"frame": f, "type": s, "side": side, "p": p, "x": to_image(m)[0], "y": to_image(m)[1]}
                for f, s, side, m, p, _ in CONTACTS]
    outcome = rally.rally_outcome(contacts, THRESHOLD, True)
    events = [Event("e00", "rally_start", 10, round(10 / FPS, 3)), serve_event(), *contact_events(),
              Event("e08", "rally_end", 101, round(101 / FPS, 3))]
    meta = {"code_commit": "synthetic sample (demo/tools/make_sample.py)", "synthetic": True,
            "models": [], "abstain_threshold": THRESHOLD, "fps": "30000/1001"}
    return RallyLog(meta, "r000010", 0, 10, 102, round(10 / FPS, 3), round(102 / FPS, 3),
                    sorted(events, key=lambda e: e.frame), outcome)


def scouting() -> dict:
    """The scouting panel for the made-up tracks (5 s of play, so every metric is flagged)."""
    frames = np.arange(N_FRAMES)
    segments = []
    for slot in ("near_left", "near_right", "far_left", "far_right"):
        xy = np.array([player_court_positions(f)[slot] for f in frames], dtype=float)
        segments.append(Segment(0, slot, frames, xy, moving_average(xy, 9)))
    rallies = [{"shot_id": 0, "contacts": [{"type": s, "player_slot": slot} for _, s, _, _, _, slot in CONTACTS],
                "point_won_by": "far", "end_reason": "double_bounce", "serve": {"server_slot": "near_right"}}]
    return {"synthetic": True, **scouting_report(segments, rallies, FPS, load_scouting_config())}


def main() -> None:
    log = rally_log()
    problems = log.validate()
    if problems:
        raise ValueError(problems)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "events.json").write_text(json.dumps({"synthetic": True, "rallies": [json.loads(log.to_json())]}, indent=1))
    (OUT / "overlay.json").write_text(json.dumps(overlay()))
    (OUT / "scouting.json").write_text(json.dumps(scouting(), indent=1))
    print(f"wrote {OUT}/events.json, overlay.json, scouting.json; outcome: {log.outcome.decision} "
          f"({log.outcome.confidence:.2f}); serve: {log.serve().call('serve').decision}")


if __name__ == "__main__":
    main()
