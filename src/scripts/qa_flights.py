"""QA for the ball's flight in 3D, dev shots only: a 720p video and top and side views per shot.

For each shot (default: the 3 longest dev live shots, the same rule as C2's QA):
- data/qa/events/c3/flights_shot_NNN.mp4: the track's detections (green),
  points filled from a flight (cyan) or by C2's straight line (yellow ring),
  the fitted flight of the current segment as a curve (white: trusted in 3D;
  grey: fits the pixels only), rejected reflections (red cross), contacts
  with the type the pipeline uses (and "by fit" or "by rules") and, for floor
  bounces from a flight, the landing point (yellow disc).
- data/qa/events/c3/flights_views_shot_NNN.png: the trusted flights seen from
  above (court x, y) and from the side (court y, height), with their contacts.

The fits are recomputed with the same code and data as src/scripts/fit_flights.py.

Usage:
    python src/scripts/qa_flights.py [--shots 30 32 80]
"""

from __future__ import annotations

import argparse

import cv2
import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402  (the backend must be set first)

from padel.ball import flight as fl  # noqa: E402
from padel.ball import flight_shot as fs  # noqa: E402
from padel.ball.flight_run import load_shot, process_shot, type_by_fit  # noqa: E402
from padel.io.derived import (REPO_ROOT, ball_model_name, events_dir, load_shots, shot_name, source_video,  # noqa: E402
                              video_fps)
from padel.io.h264 import H264Writer  # noqa: E402
from padel.io.video import iter_frames  # noqa: E402
from padel.qa import CYAN, GREEN, QA_SIZE, RED, WHITE, YELLOW, caption, longest_dev_shots, to_qa  # noqa: E402
from padel.splits import split_for_span  # noqa: E402

QA_DIR = REPO_ROOT / "data" / "qa" / "events" / "c3"
GREY = (160, 160, 160)
SHOW_FRAMES = 15                    # a contact's label stays on the video for half a second
CURVE_SAMPLES_PER_FRAME = 2         # the flight curve is drawn through 2 points per frame
# Plot colours: the reference categorical palette's first three slots (dataviz skill), shape-coded too.
SURFACE, INK, MUTED = "#fcfcfb", "#0b0b0b", "#52514e"
TYPE_STYLE = {"floor": ("#2a78d6", "o"), "glass": ("#eb6834", "s"), "mesh": ("#eb6834", "s"),
              "racket": ("#1baf7a", "^"), "player": ("#1baf7a", "^"), "net": ("#1baf7a", "^")}


def segment_curves(result: fs.PassResult, data: fs.ShotData) -> list[dict]:
    """Per segment with a path: its frame span, its projected curve (px) and 3D positions, and whether 3D is trusted."""
    curves = []
    for s in result.segments:
        if s.path is None:
            continue
        span = [f for f in fs.path_span(s) if int(f) in data.P]
        if len(span) < 2:
            continue
        times = np.linspace(span[0], span[-1], CURVE_SAMPLES_PER_FRAME * (len(span) - 1) + 1)
        nearest = [data.P[min(span, key=lambda f: abs(f - t))] for t in times]
        positions = s.path.states_at(times, data.fps)[:, :3]
        pixels = fl.project(np.stack(nearest), positions)
        curves.append({"first": span[0], "last": span[-1], "pixels": pixels, "positions": positions,
                       "trusted": fs.trusted_3d(s, result.contacts)})
    return curves


def contact_marks(result: fs.PassResult, data: fs.ShotData) -> list[dict]:
    """Per contact: frame, pixel, label, and (for a good floor fit) the landing pixel."""
    marks = []
    for c in result.contacts.values():
        if c.good:
            frame = int(round(c.best.tau_frame))
            P = data.P.get(frame)
            pixel = fl.project(P[None], c.best.point_m[None])[0] if P is not None else c.described["ball_px"]
            kind = type_by_fit(c.best)
            marks.append({"frame": frame, "pixel": pixel, "label": f"{kind} by fit", "kind": kind,
                          "point": c.best.point_m, "landing": kind == "floor"})
        else:
            marks.append({"frame": c.frame, "pixel": c.described["ball_px"], "kind": c.described["type"],
                          "label": f"{c.described['type']} by rules", "point": None, "landing": False})
    return marks


def draw_frame(image: np.ndarray, frame: int, row: dict, curves, marks, reflections) -> None:
    """Everything of one frame on a 720p image."""
    for curve in curves:
        if curve["first"] <= frame <= curve["last"]:
            points = np.array([to_qa(p) for p in curve["pixels"]], dtype=np.int32)
            cv2.polylines(image, [points], False, WHITE if curve["trusted"] else GREY, 1, cv2.LINE_AA)
    if row["visible"]:
        point = to_qa((row["x"], row["y"]))
        if row["source"] == "detected":
            cv2.circle(image, point, 4, GREEN, -1)
        elif row["source"] == fs.FLIGHT:
            cv2.circle(image, point, 4, CYAN, -1)
        else:
            cv2.circle(image, point, 6, YELLOW, 1, cv2.LINE_AA)
    for r in reflections:
        if r["frame"] == frame:
            cv2.drawMarker(image, to_qa((r["x"], r["y"])), RED, cv2.MARKER_TILTED_CROSS, 16, 2)
            caption(image, "reflection", (to_qa((r["x"], r["y"]))[0] + 10, to_qa((r["x"], r["y"]))[1]), 0.45)
    for m in marks:
        if 0 <= frame - m["frame"] < SHOW_FRAMES:
            x, y = to_qa(m["pixel"])
            if m["landing"]:
                cv2.circle(image, (x, y), 7, YELLOW, -1)
            cv2.circle(image, (x, y), 13, WHITE, 1, cv2.LINE_AA)
            caption(image, f"{m['label']} {m['frame']}", (x + 15, y - 10), 0.5)


def write_video(shot: dict, rows: list[dict], curves, marks, reflections) -> None:
    """data/qa/events/c3/flights_shot_NNN.mp4."""
    by_frame = {r["frame"]: r for r in rows}
    writer = H264Writer(QA_DIR / f"flights_{shot_name(shot['shot_id'], '.mp4')}", QA_SIZE, video_fps())
    for frame, image in iter_frames(source_video(), shot["start_frame"], shot["end_frame"]):
        image = cv2.resize(image, QA_SIZE, interpolation=cv2.INTER_AREA)
        draw_frame(image, frame, by_frame[frame], curves, marks, reflections)
        caption(image, f"shot {shot['shot_id']} frame {frame}")
        caption(image, "green detected, cyan flight fill, yellow ring straight fill; curve: white trusted 3D, "
                       "grey pixels only", (10, 46), 0.45)
        writer.write(image)
    writer.close()


def court_lines(top, side) -> None:
    """The court outline, net and service lines (top view) and the net and glass heights (side view)."""
    top.plot([0, 10, 10, 0, 0], [0, 0, 20, 20, 0], color=MUTED, lw=1)
    for y in (3.05, 16.95):
        top.plot([0, 10], [y, y], color=MUTED, lw=0.6)
    top.plot([5, 5], [3.05, 16.95], color=MUTED, lw=0.6)
    top.plot([0, 10], [10, 10], color=MUTED, lw=1.5)
    side.plot([10, 10], [0, 0.88], color=MUTED, lw=1.5)
    side.plot([0, 0, 20, 20], [3, 0, 0, 3], color=MUTED, lw=1)


def views(shot_id: int, curves, marks) -> None:
    """data/qa/events/c3/flights_views_shot_NNN.png: trusted flights from above and from the side."""
    figure, (top, side) = plt.subplots(1, 2, figsize=(11, 6), gridspec_kw={"width_ratios": [1, 1.6]},
                                       facecolor=SURFACE)
    court_lines(top, side)
    for curve in (c for c in curves if c["trusted"]):
        p = curve["positions"]
        top.plot(p[:, 0], p[:, 1], color=INK, lw=1)
        side.plot(p[:, 1], p[:, 2], color=INK, lw=1)
    seen = set()
    for m in (m for m in marks if m["point"] is not None):
        colour, shape = TYPE_STYLE.get(m["kind"], (MUTED, "x"))
        label = None if m["kind"] in seen else m["kind"]
        seen.add(m["kind"])
        top.scatter(m["point"][0], m["point"][1], s=40, color=colour, marker=shape, label=label, zorder=3,
                    edgecolors=SURFACE, linewidths=1)
        side.scatter(m["point"][1], m["point"][2], s=40, color=colour, marker=shape, zorder=3,
                     edgecolors=SURFACE, linewidths=1)
    top.set(xlim=(-1, 11), ylim=(-1, 21), aspect="equal", xlabel="court x (m)", ylabel="court y (m, near to far)",
            title="From above")
    side.set(xlim=(-1, 21), ylim=(-0.2, 8), xlabel="court y (m, near to far)", ylabel="height (m)",
             title="From the side (net and 3 m glass in grey)")
    for axis in (top, side):
        axis.set_facecolor(SURFACE)
        axis.spines[["top", "right"]].set_visible(False)
    if seen:
        top.legend(title="contact by fit", frameon=False, loc="upper left", bbox_to_anchor=(1.0, 1.0))
    figure.suptitle(f"Shot {shot_id}: flights trusted in 3D (one camera; depth rests on the contact planes)")
    figure.tight_layout()
    figure.savefig(QA_DIR / f"flights_views_{shot_name(shot_id, '.png')}", dpi=110, facecolor=SURFACE)
    plt.close(figure)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--shots", type=int, nargs="*")
    args = parser.parse_args()
    shots = load_shots()
    available = sorted(int(p.stem.split("_")[1]) for p in (events_dir() / "flights").glob("shot_*.json"))
    for shot_id in args.shots or longest_dev_shots(available, 3):
        shot = shots[shot_id]
        if split_for_span(shot["start_frame"], shot["end_frame"]) != "dev":
            raise SystemExit(f"shot {shot_id} is not a dev shot; QA for tuning looks at dev shots only")
        data = load_shot(shot_id, ball_model_name())
        body, rows, second = process_shot(data)
        curves, marks = segment_curves(second, data), contact_marks(second, data)
        write_video(shot, rows, curves, marks, body["reflections"])
        views(shot_id, curves, marks)
        print(shot_id, f"{sum(c['trusted'] for c in curves)} trusted flights of {len(curves)},",
              f"{sum(m['point'] is not None for m in marks)} contacts by fit of {len(marks)}")


if __name__ == "__main__":
    main()
