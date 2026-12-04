"""Session G's QA of the clean ball: the ball overlay before (every track point ringed) against after (padel.viz.ball_pieces).

Per demo clip, from the page's data (before: the copy kept in
data/demo_data_before_g/; after: demo/data/):
- ring appearances per rally: how many times a ring comes up inside the
  rally log's span (a run of frames with a ring is one appearance);
- the share of the clip's frames with a ring (each clip is one live-play shot).
Before, the overlay drew a ring on every frame with a track point; after, only
where padel.viz.ball_pieces puts one.

For --sheets clips, it also writes crop sheets to demo/qa/g/: every k-th frame
with a ring, a crop around the ring from the source frame, numbered, for
judging by eye whether the ring is on the ball; and two before/after stills
per clip (the middle frame, and the first frame of the longest hidden piece),
from the rendered videos before (data/demo_rendered_before_g/, 720p) and after
(data/demo_rendered/, 1080p). The by-eye judgements are written by hand into
the report; nothing here scores anything.

Session H compares its own version against G's with the folder options
(G's data and renders were kept in data/demo_data_before_h/ and
data/demo_rendered_before_h/).

Usage:
    python scripts/qa_clean_ball.py [--sheets shot_020 shot_018 shot_067]
    python scripts/qa_clean_ball.py --before data/demo_data_before_h --render-before data/demo_rendered_before_h \
        --qa demo/qa/h [--sheets ...] [--stills shot_067:285 ...]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np

from padel.io.video import read_frames
from padel.viz.render import RING_RADIUS_PX

REPO = Path(__file__).resolve().parents[1]
BEFORE = REPO / "data" / "demo_data_before_g"
AFTER = REPO / "demo" / "data"
RENDER_BEFORE = REPO / "data" / "demo_rendered_before_g"
RENDER_AFTER = REPO / "data" / "demo_rendered"
QA = REPO / "demo" / "qa" / "g"
SHEET_CROPS = 40                 # crops per sheet: enough to judge, few enough to look at each one
CROP_PX = 96                     # crop side in source pixels around the ring's centre...
TILE_PX = 192                    # ...shown at twice the size
SHEET_COLUMNS = 8


def runs(frames: list[int]) -> list[tuple[int, int]]:
    """Consecutive runs [(first, last), ...] of a sorted list of frames."""
    out = []
    for f in frames:
        if out and f == out[-1][1] + 1:
            out[-1] = (out[-1][0], f)
        else:
            out.append((f, f))
    return out


def ring_positions(clip: str) -> tuple[dict, dict]:
    """{clip frame: (x, y, strength)} of the ring before (every track point, strength 1) and after (the clean
    ball's ring: 1 where a detection is on the curve, less where it is dimmed or fading)."""
    before = json.loads((BEFORE / clip / "overlay.json").read_text())
    after = json.loads((AFTER / clip / "overlay.json").read_text())
    if "ball_clean" in before:                       # session H's "before" is G's clean ball, not F's raw track
        return ({f: (x, y, alpha) for f, x, y, alpha in before["ball_clean"]["ring"] if alpha > 0},
                {f: (x, y, alpha) for f, x, y, alpha in after["ball_clean"]["ring"] if alpha > 0})
    return ({f: (x, y, 1.0) for f, x, y, _ in before["ball"]},
            {f: (x, y, alpha) for f, x, y, alpha in after["ball_clean"]["ring"] if alpha > 0})


def rally_spans(clip: str) -> list[tuple[int, int]]:
    """[start, end) clip frames of each rally in the clip's events.json."""
    stats = json.loads((AFTER / clip / "events.json").read_text()).get("rally_stats") or {"rallies": []}
    return [(r["start"], r["end"]) for r in stats["rallies"]]


def clip_numbers(clip: str, n_frames: int) -> dict:
    """Before and after: ring appearances per rally, and the share of the clip's frames with a ring."""
    out = {}
    for name, rings in zip(("before", "after"), ring_positions(clip)):
        per_rally = [len(runs(sorted(f for f in rings if start <= f < end))) for start, end in rally_spans(clip)]
        out[name] = {"appearances_per_rally": per_rally, "ring_share": round(len(rings) / n_frames, 3),
                     "ring_frames": len(rings)}
    counts = json.loads((AFTER / clip / "overlay.json").read_text())["ball_clean"]["counts"]
    out["after"]["pieces_shown"], out["after"]["pieces"] = counts["shown"], counts["pieces"]
    return out


def crop(image: np.ndarray, centre) -> np.ndarray:
    """A CROP_PX square of a source frame around a point, padded at the edges, with a thin ring at the point,
    scaled to TILE_PX."""
    half = CROP_PX // 2
    padded = cv2.copyMakeBorder(image, half, half, half, half, cv2.BORDER_CONSTANT)
    # A fitted curve can leave the picture (a lob over the top edge); crop at the nearest edge then.
    x = min(max(int(round(centre[0])), 0), image.shape[1] - 1)
    y = min(max(int(round(centre[1])), 0), image.shape[0] - 1)
    tile = padded[y:y + CROP_PX, x:x + CROP_PX].copy()
    tile = cv2.resize(tile, (TILE_PX, TILE_PX), interpolation=cv2.INTER_CUBIC)
    scale = TILE_PX / CROP_PX
    cv2.circle(tile, (TILE_PX // 2, TILE_PX // 2), int(RING_RADIUS_PX * scale), (0, 230, 255), 1, cv2.LINE_AA)
    return tile


def crop_sheet(clip: dict, rings: dict, name: str, source: Path) -> list[int]:
    """Write demo/qa/g/<clip>_ring_<name>.jpg: numbered crops at every k-th ring frame; returns those frames."""
    frames = sorted(rings)
    step = max(1, int(np.ceil(len(frames) / SHEET_CROPS)))
    chosen = frames[::step][:SHEET_CROPS]
    images = read_frames(source, [clip["source_start_frame"] + f for f in chosen])
    tiles = []
    for i, f in enumerate(chosen):
        tile = crop(images[clip["source_start_frame"] + f], rings[f][:2])
        strength = "" if rings[f][2] >= 1 else " dim"          # dimmed or fading: no detection on the curve
        cv2.putText(tile, f"{i + 1}: {f}{strength}", (4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1,
                    cv2.LINE_AA)
        tiles.append(tile)
    tiles += [np.zeros_like(tiles[0])] * (-len(tiles) % SHEET_COLUMNS)
    rows = [np.hstack(tiles[i:i + SHEET_COLUMNS]) for i in range(0, len(tiles), SHEET_COLUMNS)]
    cv2.imwrite(str(QA / f"{clip['id']}_ring_{name}.jpg"), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 90])
    return chosen


def video_frame(path: Path, frame: int) -> np.ndarray:
    """One clip frame of a rendered video, scaled to 1080p."""
    image = read_frames(path, [frame])[frame]
    return cv2.resize(image, (1920, 1080), interpolation=cv2.INTER_CUBIC) if image.shape[0] != 1080 else image


def before_after_stills(clip: dict) -> list[str]:
    """Two stills per clip, the rendered frame before (top) and after (bottom): the middle frame, and the
    first frame of the longest hidden piece (a detection the clean ball no longer rings)."""
    pieces = json.loads((AFTER / clip["id"] / "overlay.json").read_text())["ball_clean"]["pieces"]
    hidden = [p for p in pieces if not p["shown"]]
    longest = max(hidden, key=lambda p: p["detected"]) if hidden else None
    frames = [clip["n_frames"] // 2] + ([longest["first"]] if longest else [])
    names = []
    for f in frames:
        pair = np.vstack([video_frame(RENDER_BEFORE / f"{clip['id']}.mp4", f),
                          video_frame(RENDER_AFTER / f"{clip['id']}.mp4", f)])
        name = f"{clip['id']}_before_after_{f:04d}.jpg"
        cv2.imwrite(str(QA / name), cv2.resize(pair, (960, 1080), interpolation=cv2.INTER_AREA),
                    [cv2.IMWRITE_JPEG_QUALITY, 90])
        names.append(name)
    return names


def stills_at(clip: dict, frames: list[int]) -> list[str]:
    """Before (top) and after (bottom) stills of the rendered clip at chosen clip frames (session H)."""
    names = []
    for f in frames:
        pair = np.vstack([video_frame(RENDER_BEFORE / f"{clip['id']}.mp4", f),
                          video_frame(RENDER_AFTER / f"{clip['id']}.mp4", f)])
        name = f"{clip['id']}_before_after_{f:04d}.jpg"
        cv2.imwrite(str(QA / name), cv2.resize(pair, (960, 1080), interpolation=cv2.INTER_AREA),
                    [cv2.IMWRITE_JPEG_QUALITY, 90])
        names.append(name)
    return names


def main() -> None:
    global BEFORE, RENDER_BEFORE, RENDER_AFTER, QA     # session H points G's script at other folders
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--sheets", nargs="*", default=[], help="clip ids to make crop sheets and stills for")
    parser.add_argument("--before", type=Path, default=BEFORE, help="the page data to compare against")
    parser.add_argument("--render-before", type=Path, default=RENDER_BEFORE)
    parser.add_argument("--render-after", type=Path, default=RENDER_AFTER)
    parser.add_argument("--qa", type=Path, default=QA, help="where the sheets, stills and numbers go")
    parser.add_argument("--stills", nargs="*", default=[], help="clip:frame pairs for before/after stills")
    args = parser.parse_args()
    BEFORE, RENDER_BEFORE, RENDER_AFTER, QA = args.before, args.render_before, args.render_after, args.qa
    from padel.io.derived import source_video
    clips = json.loads((AFTER / "clips.json").read_text())["clips"]
    QA.mkdir(parents=True, exist_ok=True)
    report = {}
    for clip in clips:
        report[clip["id"]] = clip_numbers(clip["id"], clip["n_frames"])
        if clip["id"] in args.sheets:
            before, after = ring_positions(clip["id"])
            report[clip["id"]]["sheets"] = {name: crop_sheet(clip, rings, name, source_video())
                                            for name, rings in (("before", before), ("after", after))}
            if (RENDER_AFTER / f"{clip['id']}.mp4").exists():      # the renders may come later (session H)
                report[clip["id"]]["stills"] = before_after_stills(clip)
        chosen = [int(s.split(":")[1]) for s in args.stills if s.split(":")[0] == clip["id"]]
        if chosen:
            report[clip["id"]]["chosen_stills"] = stills_at(clip, chosen)
        print(clip["id"], json.dumps({k: v for k, v in report[clip["id"]].items() if k != "sheets"}))
    (QA / "clean_ball_qa.json").write_text(json.dumps(report, indent=1) + "\n")


if __name__ == "__main__":
    main()
