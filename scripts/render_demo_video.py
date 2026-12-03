"""Render the demo video: each demo clip with the pipeline's overlays, and a reel of all of them with title cards.

Reads demo/data/clips.json, each clip's overlay.json and events.json, and the
720p clips in demo/media/ (run scripts/build_demo.py first). Writes:
- data/demo_rendered/shot_NNN.mp4: one rendered clip per demo clip (gitignored, not served);
- demo/media/demo_reel.mp4: the eval clips (never tuned on), each after a 1 s title card;
- demo/qa/f/shot_NNN_<k>.jpg: 3 stills per clip, to check the drawing by eye
  (session F's; E's stay in demo/qa/e/, D's and D2's in demo/qa/ and demo/qa/d2/).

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
QA = DEMO / "qa" / "f"
# The reel shows only eval clips: footage nothing was tuned on. Another match's clip (split "unseen")
# would take the reel over 25 MB at the same quality, so it plays on the page only.
REEL_SPLITS = ("eval",)
# The rendered clips are for watching one by one, not for the page (it draws its own overlay on the plain
# clips), so they stay out of demo/: the page's folder must stay under a static host's 100 MB.
RENDERED = REPO / "data" / "demo_rendered"
# The three eval clips make a 105 s reel: at the clips' CRF 25 it is 31 MB, over a static host's 25 MB
# file limit. Three CRF steps cost about a third of the bitrate (about 22 MB); the clips keep CRF 25.
REEL_CRF = 28
VIDEO_SIZE_PX = (1280, 720)


def strip_text(clip: dict, frame: int) -> str:
    """The top strip: shot, split label ("eval: never tuned on"), source frame (and clip frame)."""
    source = clip["source_start_frame"] + frame
    return (f"Shot {clip['shot_id']:03d} · {clip.get('split_label', clip['split'])} · frame {source} "
            f"(clip {frame}) · pipeline output; scores in docs/results/eval.md")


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
    return (f"Rally {rank} of {total} · shot {clip['shot_id']:03d} · {clip.get('split_label', clip['split'])}",
            [f"source frames {clip['source_start_frame']}-{end} · {clip['n_frames'] / clip['fps']:.1f} s",
             "Frozen pipeline output, precomputed on a laptop.",
             "Confidences calibrated on dev; a call under 0.90 abstains (most do)."])


def render_clip(clip: dict, rank: int, total: int, reel: VideoWriter | None, fps: Fraction) -> tuple[int, float]:
    """Render one clip to data/demo_rendered/ and, unless reel is None, append it (after its title card) to the reel.

    Returns (frames rendered, seconds spent drawing, decoding and encoding).
    """
    overlay = json.loads((DEMO / "data" / clip["id"] / "overlay.json").read_text())
    events = json.loads((DEMO / "data" / clip["id"] / "events.json").read_text())
    index = index_overlay(overlay)
    stills = still_frames(events["rows"], clip["n_frames"])
    for old in QA.glob(f"{clip['id']}_*.jpg"):    # stills of an earlier render may be at other frames
        old.unlink()
    if reel is not None:
        title, lines = title_lines(clip, rank, total)
        card = title_card(VIDEO_SIZE_PX, title, lines)
        for _ in range(TITLE_CARD_FRAMES):
            reel.write(card)
    started = time.perf_counter()
    writer = VideoWriter(RENDERED / f"{clip['id']}.mp4", VIDEO_SIZE_PX, fps)
    count = 0
    for frame, image in iter_frames(DEMO / clip["video"]):
        draw_frame(image, index, events, frame, strip_text(clip, frame))
        writer.write(image)
        if reel is not None:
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
    reel = VideoWriter(DEMO / "media" / "demo_reel.mp4", VIDEO_SIZE_PX, fps, crf=REEL_CRF)
    total_frames, total_seconds = 0, 0.0
    in_reel = [clip for clip in clips if clip["split"] in REEL_SPLITS]
    for clip in clips:
        rank = in_reel.index(clip) + 1 if clip in in_reel else 0
        frames, seconds = render_clip(clip, rank, len(in_reel), reel if clip in in_reel else None, fps)
        total_frames, total_seconds = total_frames + frames, total_seconds + seconds
        print(f"{clip['id']}: {frames} frames in {seconds:.1f} s ({frames / seconds:.1f} fps)")
    reel.close()
    print(f"render speed: {total_frames / total_seconds:.1f} fps over {total_frames} frames "
          f"(decode, draw and two encodes: the clip and the reel)")


if __name__ == "__main__":
    main()
