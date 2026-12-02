"""Render the demo video: each demo clip with the pipeline's overlays, and a reel of all of them with title cards.

Reads demo/data/clips.json, each clip's overlay.json and events.json, and the
720p clips in demo/media/ (run scripts/build_demo.py first). Writes:
- demo/media/rendered/shot_NNN.mp4: one rendered clip per demo clip;
- demo/media/demo_reel.mp4: a 1 s title card before each rendered clip;
- demo/qa/d2/shot_NNN_<k>.jpg: 3 stills per clip, to check the drawing by eye
  (session D's stills stay in demo/qa/).

Usage:
    python scripts/render_demo_video.py
"""

from __future__ import annotations

import json
import time
from fractions import Fraction
from pathlib import Path

import cv2

from padel.io.video import iter_frames
from padel.viz.render import NET_Y, TITLE_CARD_FRAMES, VideoWriter, draw_frame, index_overlay, title_card

REPO = Path(__file__).resolve().parents[1]
DEMO = REPO / "demo"
QA = DEMO / "qa" / "d2"
VIDEO_SIZE_PX = (1280, 720)


def strip_text(clip: dict, frame: int) -> str:
    """The top strip: shot, split, source frame (and clip frame), and the calibration caveat."""
    source = clip["source_start_frame"] + frame
    return (f"Shot {clip['shot_id']:03d} · {clip['split']} · frame {source} (clip {frame}) · "
            "pipeline output, no accuracy claim · calls uncalibrated")


def still_frames(rows: list[dict], n_frames: int) -> list[int]:
    """Three frames to look at: the first far-half floor bounce (else the first bounce), the middle, and the
    last racket hit (else quarter points).

    The far bounce checks that the minimap shows bounces on the far half
    (session C4's work). The bounce and the hit are taken at their own frame,
    so the ring can be checked against the ball for being a frame early or late.
    """
    bounces = [r for r in rows if r.get("minimap")]
    far = [r["frame"] for r in bounces if r.get("court_m") and r["court_m"][1] >= NET_Y]
    hits = [r["frame"] for r in rows if r.get("surface") == "racket"]
    first = far[0] if far else (bounces[0]["frame"] if bounces else n_frames // 4)
    last = hits[-1] if hits else 3 * n_frames // 4
    return sorted({first, n_frames // 2, last})


def title_lines(clip: dict, rank: int, total: int) -> tuple[str, list[str]]:
    """Title card text for one clip."""
    end = clip["source_start_frame"] + clip["n_frames"] - 1
    return (f"Rally {rank} of {total} · shot {clip['shot_id']:03d}",
            [f"{clip['split']} shot · source frames {clip['source_start_frame']}-{end} · "
             f"{clip['n_frames'] / clip['fps']:.1f} s",
             "Pipeline output only: no accuracy claim.",
             "Every call abstains until calibration; the leanings shown are uncalibrated."])


def render_clip(clip: dict, rank: int, total: int, reel: VideoWriter, fps: Fraction) -> tuple[int, float]:
    """Render one clip to demo/media/rendered/ and append it (after its title card) to the reel.

    Returns (frames rendered, seconds spent drawing, decoding and encoding).
    """
    overlay = json.loads((DEMO / "data" / clip["id"] / "overlay.json").read_text())
    events = json.loads((DEMO / "data" / clip["id"] / "events.json").read_text())
    index = index_overlay(overlay)
    stills = still_frames(events["rows"], clip["n_frames"])
    for old in QA.glob(f"{clip['id']}_*.jpg"):    # stills of an earlier render may be at other frames
        old.unlink()
    title, lines = title_lines(clip, rank, total)
    card = title_card(VIDEO_SIZE_PX, title, lines)
    for _ in range(TITLE_CARD_FRAMES):
        reel.write(card)
    started = time.perf_counter()
    writer = VideoWriter(DEMO / "media" / "rendered" / f"{clip['id']}.mp4", VIDEO_SIZE_PX, fps)
    count = 0
    for frame, image in iter_frames(DEMO / clip["video"]):
        draw_frame(image, index, events, frame, strip_text(clip, frame))
        writer.write(image)
        reel.write(image)
        if frame in stills:
            cv2.imwrite(str(QA / f"{clip['id']}_{frame:04d}.jpg"), image)
        count += 1
    writer.close()
    if count != clip["n_frames"]:
        raise RuntimeError(f"{clip['id']}: rendered {count} frames, the clip should have {clip['n_frames']}")
    return count, time.perf_counter() - started


def main() -> None:
    clips = json.loads((DEMO / "data" / "clips.json").read_text())["clips"]
    fps = Fraction(clips[0]["fps_fraction"])
    QA.mkdir(parents=True, exist_ok=True)
    reel = VideoWriter(DEMO / "media" / "demo_reel.mp4", VIDEO_SIZE_PX, fps)
    total_frames, total_seconds = 0, 0.0
    for rank, clip in enumerate(clips, start=1):
        frames, seconds = render_clip(clip, rank, len(clips), reel, fps)
        total_frames, total_seconds = total_frames + frames, total_seconds + seconds
        print(f"{clip['id']}: {frames} frames in {seconds:.1f} s ({frames / seconds:.1f} fps)")
    reel.close()
    print(f"render speed: {total_frames / total_seconds:.1f} fps over {total_frames} frames "
          f"(decode, draw and two encodes: the clip and the reel)")


if __name__ == "__main__":
    main()
