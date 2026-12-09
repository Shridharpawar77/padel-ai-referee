"""Ball models compared on the reviewed eval ball frames (Part 3 of the review), after the freeze.

Three sources at each reviewed frame: WASB's raw rank-1 peak, TrackNetV3's
raw rank-1 peak (both in data/derived/ball/<model>/), and the final ball
track the events stages use (padel.events.shot_contacts.track_path).

The truth per frame, from the reviewer's answer about the ring drawn at the
pipeline's tracked ball:
- on_ball (Y): the ball is at the ring;
- elsewhere (V): the ball is where the reviewer clicked;
- no_ball (H): no ball is visible;
- not_on_ball (N): the ring is not on the ball, and no click: the true
  position is unknown. Such a frame is left out of the position scores; a
  source whose point lies within the tolerance of that ring is counted wrong
  there, and the frames are reported.
Bias: the ring was the pipeline's own ball, which comes from WASB, so a "Y"
favours WASB within the tolerance.

The tolerance is src/padel/ball/scoring.py's first (15 px at 1080p); half
and double are reported too. Writes docs/results/ball_models.{json,md}.

Usage:
    python src/scripts/ball_models.py
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from padel.ball.scoring import WITHIN_PX_1080P
from padel.events.shot_contacts import track_path
from padel.io.ball_candidates import read_candidates
from padel.io.ball_tracks import read_track
from padel.io.derived import derived_dir, shot_name

TOLERANCE_PX = WITHIN_PX_1080P[0]
SOURCES = ("WASB rank 1", "TrackNetV3 rank 1", "final track")
RUNS = {"WASB rank 1": "wasb_tennis", "TrackNetV3 rank 1": "tracknetv3"}


def truth(entry: dict) -> tuple[float, float] | None | str:
    """The ball pixel, None (no ball), or "unknown" (ring not on the ball, no click)."""
    if entry["answer"] == "on_ball":
        return tuple(entry["tracked_px"])
    if entry["answer"] == "elsewhere":
        return (entry["x"], entry["y"])
    return None if entry["answer"] == "no_ball" else "unknown"


def source_points(shot_id: int, frame: int, cache: dict) -> dict[str, tuple[float, float] | None]:
    """Each source's ball pixel at a frame, or None where it has none."""
    if shot_id not in cache:
        cache[shot_id] = {name: read_candidates(derived_dir() / "ball" / run / shot_name(shot_id, ".csv"))
                          for name, run in RUNS.items()}
        path = track_path(shot_id, "wasb_tennis")
        # A shot the events stages never tracked (no rally log) has no final track: no point anywhere.
        cache[shot_id]["track"] = read_track(path) if path.exists() else {"frame": np.array([], int)}
    out = {name: (tuple(cache[shot_id][name][frame][0][:2]) if cache[shot_id][name].get(frame) else None)
           for name in RUNS}
    track = cache[shot_id]["track"]
    at = np.flatnonzero(track["frame"] == frame)
    xy = track["xy"][at[0]] if len(at) else None
    out["final track"] = None if xy is None or np.isnan(xy[0]) else (float(xy[0]), float(xy[1]))
    return out


def scores(rows: list[dict]) -> dict:
    """Per source: detections within half, one and double the tolerance on ball frames, misses, median error,
    false detections on no-ball frames, and frames where it sat on a ring the reviewer rejected."""
    out = {}
    visible = [r for r in rows if isinstance(r["truth"], tuple)]
    empty = [r for r in rows if r["truth"] is None]
    unknown = [r for r in rows if r["truth"] == "unknown"]
    for name in SOURCES:
        errors = [math.dist(r["points"][name], r["truth"]) for r in visible if r["points"][name] is not None]
        out[name] = {"ball_frames": len(visible),
                     **{f"within_{t:g}px": sum(e <= t for e in errors)
                        for t in (TOLERANCE_PX / 2, TOLERANCE_PX, TOLERANCE_PX * 2)},
                     "no_point_on_ball_frames": sum(r["points"][name] is None for r in visible),
                     "median_error_px": round(float(np.median(errors)), 1) if errors else None,
                     "no_ball_frames": len(empty),
                     "false_detections_on_no_ball_frames": sum(r["points"][name] is not None for r in empty),
                     "on_a_rejected_ring": sum(r["points"][name] is not None and r["ring"] is not None
                                               and math.dist(r["points"][name], r["ring"]) <= TOLERANCE_PX
                                               for r in unknown)}
    return out


def fps_of(run: str) -> float | None:
    """A ball model's end-to-end FPS on this Mac, from its run.json."""
    path = derived_dir() / "ball" / run / "run.json"
    return json.loads(path.read_text()).get("fps") if path.exists() else None


def markdown(result: dict) -> str:
    """docs/results/ball_models.md."""
    s, counts = result["scores"], result["answers"]
    t = TOLERANCE_PX
    head = "| Source | " + " | ".join(SOURCES) + " |"
    rule = "| --- " * (len(SOURCES) + 1) + "|"

    def row(label, key, total=None):
        return f"| {label} | " + " | ".join(
            f"{s[n][key]}" + (f" / {s[n][total]} ({100 * s[n][key] / s[n][total]:.0f}%)" if total else "")
            for n in SOURCES) + " |"
    lines = [
        "# Ball models compared on the reviewed eval frames", "",
        f"{result['frames']} random frames of eval live shots (Part 3 of the review: drawn by the plan's seed, "
        "before any output was looked at). The reviewer saw a ring at the pipeline's tracked ball and answered: "
        f"on the ball {counts.get('on_ball', 0)}, ball elsewhere (clicked) {counts.get('elsewhere', 0)}, no ball "
        f"visible {counts.get('no_ball', 0)}, ring not on the ball and no click {counts.get('not_on_ball', 0)}.", "",
        "**Bias:** the ring was the pipeline's own ball, which comes from WASB, so the test favours WASB within "
        "the tolerance: on the frames answered \"on the ball\" the truth is WASB's track point itself. The "
        f"\"not on the ball\" frames have no known position: they are left out of the position rows, and a "
        "source sitting on that rejected ring is counted in the last row.", "",
        f"Tolerance: {t:g} px at 1080p (`src/padel/ball/scoring.py`); half and double shown too.", "",
        head, rule,
        row(f"Within {t / 2:g} px, of ball frames", f"within_{t / 2:g}px", "ball_frames"),
        row(f"Within {t:g} px", f"within_{t:g}px", "ball_frames"),
        row(f"Within {2 * t:g} px", f"within_{2 * t:g}px", "ball_frames"),
        row("No point on a ball frame", "no_point_on_ball_frames", "ball_frames"),
        "| Median error on ball frames with a point (px) | " + " | ".join(str(s[n]["median_error_px"]) for n in SOURCES)
        + " |",
        row("False detections on no-ball frames", "false_detections_on_no_ball_frames", "no_ball_frames"),
        row("On a ring the reviewer rejected", "on_a_rejected_ring"),
        f"| FPS on this Mac (run.json) | {result['fps']['wasb_tennis']} | {result['fps']['tracknetv3']} | "
        "WASB plus the track and flight stages |", "",
        "Raw rank-1 peaks have no score threshold here: any peak counts as a detection, which is why both raw "
        "models \"detect\" on no-ball frames; the final track's Viterbi has a no-ball state.", "",
        f"Within {t:g} px, split by the answer (the bias lives in the first row):", "",
        "| Answer | Frames | " + " | ".join(SOURCES) + " |", "| --- " * (len(SOURCES) + 2) + "|",
        *[f"| {answer} | {sub['frames']} | " + " | ".join(str(sub[n]) for n in SOURCES) + " |"
          for answer, sub in result["by_answer"].items()], "",
        "## What it says", "",
        "TrackNetV3's raw rank 1 is on the ball more often than WASB's, even on the frames whose truth is the "
        "WASB-based ring, and far more often where the ring was wrong. WASB was chosen without a labelled "
        "bake-off (about 6 times faster on this Mac, and cleaner in session A's QA); this is the first "
        "labelled check, made after the freeze, so nothing changed. The final track's misses on frames with a "
        "visible ball are the only measure of true detection recall in the labelled set (the rally review "
        "added no missed contacts). Frames from shots without a rally log (47, 69, 89) are included: the "
        "frames were drawn from the pre-label rule's live eval shots before the review.", ""]
    return "\n".join(lines)


def figure(result: dict, path: Path) -> None:
    """Bars per source: share of ball frames within the tolerance, and share of no-ball frames with a point."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    s = result["scores"]
    within = [s[n][f"within_{TOLERANCE_PX:g}px"] / s[n]["ball_frames"] for n in SOURCES]
    false = [s[n]["false_detections_on_no_ball_frames"] / s[n]["no_ball_frames"] for n in SOURCES]
    fig, ax = plt.subplots(figsize=(7, 3.6), dpi=150)
    y = np.arange(len(SOURCES))
    ax.barh(y + 0.2, within, height=0.38, color="#2a78d6", label=f"ball frames with a point within {TOLERANCE_PX:g} px")
    ax.barh(y - 0.2, false, height=0.38, color="#eb6834", label="no-ball frames with a point (false)")
    for yi, a, b, n in zip(y, within, false, SOURCES):
        ax.text(a + 0.01, yi + 0.2, f"{a:.0%} of {s[n]['ball_frames']}", va="center", fontsize=8, color="#333333")
        ax.text(b + 0.01, yi - 0.2, f"{b:.0%} of {s[n]['no_ball_frames']}", va="center", fontsize=8, color="#333333")
    ax.set_yticks(y, [f"{n}\n({fps} fps)" for n, fps in zip(SOURCES, (result["fps"]["wasb_tennis"],
                                                                     result["fps"]["tracknetv3"], "WASB + track"))],
                  fontsize=8)
    ax.set_xlim(0, 1.25)
    ax.set_title(f"Ball sources on {result['frames']} reviewed eval frames (truth favours WASB)", fontsize=10,
                 loc="left")
    ax.grid(axis="x", color="#e5e5e5")
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.legend(frameon=False, fontsize=7, loc="upper center", bbox_to_anchor=(0.5, -0.08), ncol=2)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def by_answer(rows: list[dict]) -> dict:
    """Per answer with a known ball (on_ball, elsewhere): frames, and each source's count within the tolerance."""
    out = {}
    for answer in ("on_ball", "elsewhere"):
        group = [r for r in rows if r["answer"] == answer]
        out[answer] = {"frames": len(group), **{n: sum(r["points"][n] is not None and
                                                       math.dist(r["points"][n], r["truth"]) <= TOLERANCE_PX
                                                       for r in group) for n in SOURCES}}
    return out


def main() -> None:
    entries = json.loads(Path("docs/labels/eval/ball_review.json").read_text())["frames"]
    cache, rows = {}, []
    for e in entries:
        rows.append({"shot_id": e["shot_id"], "frame": e["frame"], "answer": e["answer"], "truth": truth(e),
                     "ring": tuple(e["tracked_px"]) if e.get("tracked_px") else None,
                     "points": source_points(e["shot_id"], e["frame"], cache)})
    counts = {a: sum(r["answer"] == a for r in rows) for a in ("on_ball", "elsewhere", "no_ball", "not_on_ball")}
    result = {"frames": len(rows), "answers": counts, "tolerance_px": TOLERANCE_PX, "scores": scores(rows),
              "by_answer": by_answer(rows),
              "fps": {run: fps_of(run) for run in RUNS.values()},
              "rows": [{k: v for k, v in r.items()} for r in rows]}
    Path("docs/results/ball_models.json").write_text(json.dumps(result, indent=1, default=list) + "\n")
    Path("docs/results/ball_models.md").write_text(markdown(result))
    figure(result, Path("docs/figures/ball_models.png"))
    print(markdown(result))


if __name__ == "__main__":
    main()
