"""Render the demo video: each demo clip with the pipeline's overlays, and a reel of the eval clips with title cards.

Reads src/demo/data/clips.json and each clip's overlay.json and events.json (run
src/scripts/build_demo.py first), and draws on the source video's own frames at
their native 1920x1080 (session G), not on the page's 720p cuts. Each file is
drawn once into a lossless file, then encoded at the lowest x264 CRF from 18
to 23 that keeps it under a static host's 25 MB file limit. Writes:
- data/demo_rendered/shot_NNN.mp4: one rendered clip per demo clip (gitignored, not served);
- src/demo/media/demo_reel_<k>.mp4: the reel, one file per eval clip (never tuned on), each after a 1 s title card;
- src/demo/qa/g/<clip>_<k>.jpg: 3 stills per clip, to check the drawing by eye;
- data/demo_rendered/encoding.json: each file's CRF and size.

Usage:
    python src/scripts/render_demo_video.py [--clips shot_030 ...]
"""

from __future__ import annotations

import argparse
import json
import time
from fractions import Fraction
from pathlib import Path

import cv2

from padel import paths
from padel.io.derived import source_video
from padel.io.video import iter_frames
from padel.viz.render import (BALL_WORDS, NET_Y, OUTPUT_SIZE_PX, TITLE_CARD_FRAMES, VideoWriter, draw_frame,
                              encode, index_overlay, title_card)

REPO = paths.ROOT
DEMO = paths.DEMO
QA = DEMO / "qa" / "g"
# The reel shows only eval clips: footage nothing was tuned on.
REEL_SPLITS = ("eval",)
# The rendered clips are for watching one by one, not for the page (it draws its own overlay on the plain
# clips), so they stay out of src/demo/: the page's folder must stay under a static host's 100 MB.
RENDERED = REPO / "data" / "demo_rendered"
LOSSLESS = RENDERED / "lossless"           # deleted once each file is encoded
REELS = DEMO / "media"
# Session G's brief: the lowest CRF from 18 (visually lossless) to 23 (x264's default) under the file limit.
CRF_RANGE = range(18, 24)
# A busier picture (the Kuwait clips) is still over the limit at CRF 23. The file limit wins: such a file steps
# on up to CRF 28 (session E's reel setting), and encoding.json marks it as outside the brief's range.
FALLBACK_CRF_RANGE = range(24, 29)
MAX_FILE_BYTES = 25 * 1000 * 1000          # a free static host's per-file limit (Cloudflare Pages: 25 MiB)
# Clips of another match carry its id prefix; their source video is the one its run_video.py run read.
OTHER_RUNS = {"kuwait_": REPO / "data" / "runs" / "kuwait_2026"}


def clip_source(clip: dict) -> Path:
    """The full-resolution video a clip was cut from: another run's video for a prefixed id, else Rotterdam's."""
    for prefix, run in OTHER_RUNS.items():
        if clip["id"].startswith(prefix):
            return Path(json.loads((run / "run_video.json").read_text())["video"])
    return source_video()


def strip_text(clip: dict, frame: int) -> str:
    """The top strip: shot, split label ("eval: never tuned on"), source frame (and clip frame)."""
    source = clip["source_start_frame"] + frame
    return (f"Shot {clip['shot_id']:03d} · {clip.get('split_label', clip['split'])} · frame {source} "
            f"(clip {frame}) · ball: {BALL_WORDS} · scores in docs/results/eval.md")


def still_frames(rows: list[dict], n_frames: int) -> list[int]:
    """Three frames to look at: the first far-half floor bounce (else the first bounce), the middle, and the
    last racket hit (else quarter points)."""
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
             f"Frozen pipeline output, precomputed on a laptop. The ball: {BALL_WORDS}.",
             "Confidences calibrated on dev; a call under 0.90 abstains (most do)."])


def render_clip(clip: dict, rank: int, total: int, reel: VideoWriter | None, fps: Fraction) -> tuple[int, float]:
    """Draw one clip into its lossless file and, unless reel is None, append it (after its title card) to the
    reel's. Returns (frames rendered, seconds spent decoding, drawing and writing)."""
    overlay = json.loads((DEMO / "data" / clip["id"] / "overlay.json").read_text())
    events = json.loads((DEMO / "data" / clip["id"] / "events.json").read_text())
    index = index_overlay(overlay)
    stills = still_frames(events["rows"], clip["n_frames"])
    # Stills of an earlier render may be at other frames. Only <clip>_<4-digit frame>.jpg: the QA scripts' sheets
    # and before/after stills share the folder.
    for old in QA.glob(f"{clip['id']}_[0-9][0-9][0-9][0-9].jpg"):
        old.unlink()
    if reel is not None:
        title, lines = title_lines(clip, rank, total)
        card = title_card(OUTPUT_SIZE_PX, title, lines)
        for _ in range(TITLE_CARD_FRAMES):
            reel.write(card)
    started = time.perf_counter()
    writer = VideoWriter(LOSSLESS / f"{clip['id']}.mkv", OUTPUT_SIZE_PX, fps)
    start, count = clip["source_start_frame"], 0
    for source_frame, image in iter_frames(clip_source(clip), start, start + clip["n_frames"]):
        frame = source_frame - start
        draw_frame(image, index, events, frame, strip_text(clip, frame), clip["fps"])
        writer.write(image)
        if reel is not None:
            reel.write(image)
        if frame in stills:
            cv2.imwrite(str(QA / f"{clip['id']}_{frame:04d}.jpg"), image, [cv2.IMWRITE_JPEG_QUALITY, 92])
        count += 1
    writer.close()
    if count != clip["n_frames"]:
        raise RuntimeError(f"{clip['id']}: rendered {count} frames, the clip should have {clip['n_frames']}")
    return count, time.perf_counter() - started


def encode_under_limit(lossless: Path, out: Path, start_crf: int = CRF_RANGE[0]) -> dict:
    """Encode at the lowest CRF in CRF_RANGE (then FALLBACK_CRF_RANGE) whose file is under MAX_FILE_BYTES, then
    delete the lossless file. Returns the CRF, the size, whether the CRF left the brief's range, and whether even
    the last CRF was over the limit.

    start_crf: where to start looking (the CRF this file needed last time). A higher CRF never makes a larger
    file, so the search steps up from there while the file is too big, or down while it still fits, and ends
    with the same CRF as a search from 18, in about two encodes instead of up to eleven.
    """
    crfs = [*CRF_RANGE, *FALLBACK_CRF_RANGE]
    tried = {}                                         # CRF -> (its file, its size in bytes)

    def size_at(crf: int) -> int:
        if crf not in tried:
            path = out.with_name(f"{out.stem}.crf{crf}{out.suffix}")
            tried[crf] = (path, encode(lossless, path, crf))
        return tried[crf][1]

    k = crfs.index(start_crf) if start_crf in crfs else 0
    while size_at(crfs[k]) >= MAX_FILE_BYTES and k + 1 < len(crfs):   # too big: a higher CRF
        k += 1
    while k > 0 and size_at(crfs[k - 1]) < MAX_FILE_BYTES:            # fits: does a lower CRF fit too?
        k -= 1
    crf = crfs[k]
    for other, (path, _) in tried.items():
        if other == crf:
            path.replace(out)
        else:
            path.unlink()
    lossless.unlink()
    size = tried[crf][1]
    return {"crf": crf, "megabytes": round(size / 1e6, 1), "outside_brief_range": crf not in CRF_RANGE,
            "over_limit": size >= MAX_FILE_BYTES}


def last_crf(report: dict, name: str) -> int:
    """The CRF a file needed at its last render (encoding.json), where the search starts; else the range's start."""
    return report.get(name, {}).get("crf", CRF_RANGE[0])


def main() -> None:
    global RENDERED, LOSSLESS, REELS, QA        # session H renders beside the old files, then swaps them in
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--clips", nargs="*", help="render only these clip ids (no reel)")
    parser.add_argument("--rendered", type=Path, default=RENDERED, help="where the clips and encoding.json go")
    parser.add_argument("--reels", type=Path, default=REELS, help="where the reel files go")
    parser.add_argument("--qa", type=Path, default=QA, help="where the stills go")
    args = parser.parse_args()
    RENDERED, LOSSLESS, REELS, QA = args.rendered, args.rendered / "lossless", args.reels, args.qa
    LOSSLESS.mkdir(parents=True, exist_ok=True)
    REELS.mkdir(parents=True, exist_ok=True)
    clips = json.loads((DEMO / "data" / "clips.json").read_text())["clips"]
    fps = Fraction(clips[0]["fps_fraction"])
    QA.mkdir(parents=True, exist_ok=True)
    report_path = RENDERED / "encoding.json"
    report = json.loads(report_path.read_text()) if report_path.exists() else {}
    in_reel = [] if args.clips else [clip for clip in clips if clip["split"] in REEL_SPLITS]
    for clip in clips:
        if args.clips and clip["id"] not in args.clips:
            continue
        rank = in_reel.index(clip) + 1 if clip in in_reel else 0
        # At 1080p and CRF 23 the three eval clips together come to about 60 MB, so the reel is one file per
        # clip (its title card, then the clip), each under the 25 MB limit.
        part = VideoWriter(LOSSLESS / f"demo_reel_{rank}.mkv", OUTPUT_SIZE_PX, fps) if rank else None
        frames, seconds = render_clip(clip, rank, len(in_reel), part, fps)
        report[clip["id"]] = encode_under_limit(LOSSLESS / f"{clip['id']}.mkv", RENDERED / f"{clip['id']}.mp4",
                                                last_crf(report, clip["id"]))
        print(f"{clip['id']}: {frames} frames drawn in {seconds:.1f} s ({frames / seconds:.1f} fps); "
              f"{report[clip['id']]}", flush=True)
        if part is not None:
            part.close()
            name = f"demo_reel_{rank}"
            report[name] = encode_under_limit(LOSSLESS / f"{name}.mkv", REELS / f"{name}.mp4",
                                              last_crf(report, name))
            print(f"{name}: {report[name]}", flush=True)
    report_path.write_text(json.dumps(report, indent=1) + "\n")


if __name__ == "__main__":
    main()
