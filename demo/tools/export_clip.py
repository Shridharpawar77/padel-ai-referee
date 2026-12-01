"""Export a stretch of the source video as a demo clip: a browser-friendly mp4 plus its page data.

Writes demo/media/<id>.mp4 (H.264, yuv420p, faststart, scaled to 1280 px
wide, which keeps a minute under Cloudflare Pages' 25 MiB file limit) and
demo/data/<id>/{overlay,events,scouting}.json, and adds the clip to
demo/data/clips.json.

- Ball: the rank-1 candidate of --ball-model when its score is at or above
  --threshold (use the threshold the bake-off picked).
- Players: session A's players/shot_<id>.jsonl, when it exists.
- Events and scouting: empty until the pipeline writes rally logs; the page
  then shows no calls rather than made-up ones.

Overlay coordinates stay in 1920x1080 source pixels; the page scales the
canvas with the video, so the smaller video still lines up.

Usage:
    python demo/tools/export_clip.py --id shot012 --shot-id 12 --start 2365 --end 2485
"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

from padel.evaluation.ball import read_candidates
from padel.io.labels import save_json_atomic
from padel.labelling.overlays import shot_file
from padel.splits import split_for_span

DEMO = Path(__file__).resolve().parents[1]
FPS = 30000 / 1001
SOURCE_SIZE = (1920, 1080)
CLIP_WIDTH_PX = 1280
CRF = 23                      # x264 quality: visually clean at 1280 px, about 2-3 Mb/s for this footage


def cut_clip(video: Path, start: int, end: int, out: Path) -> None:
    """Re-encode source frames start..end-1 for browsers.

    Seeks to half a frame before `start`: ffmpeg keeps frames whose time is at
    or after the seek point, so frame `start` is the first one kept even if
    the seconds value rounds up slightly.
    """
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{(start - 0.5) / FPS:.6f}", "-i", str(video),
                    "-frames:v", str(end - start), "-vf", f"scale={CLIP_WIDTH_PX}:-2", "-an",
                    "-c:v", "libx264", "-crf", str(CRF), "-preset", "medium", "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart", str(out)], check=True)


def read_players(path: Path | None) -> dict[int, list]:
    """{frame: players} from a players jsonl, or {} without one."""
    if path is None:
        return {}
    entries = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    return {entry["frame"]: entry["players"] for entry in entries}


def overlay_frames(candidates: dict[int, list], players: dict[int, list], start: int, end: int,
                   threshold: float) -> list[dict]:
    """One overlay entry per source frame: the ball if detected, and the players with a slot."""
    frames = []
    for frame in range(start, end):
        peaks = candidates.get(frame, [])
        ball = [peaks[0]["x"], peaks[0]["y"]] if peaks and peaks[0]["score"] >= threshold else None
        shown = [{"slot": p.get("slot"), "box": p["box"], "court_m": p.get("foot_m")} for p in players.get(frame, [])]
        frames.append({"frame": frame, "ball": ball, "players": shown})
    return frames


def add_clip(clips_path: Path, entry: dict) -> None:
    """Add or replace a clip in clips.json, keeping the others."""
    clips = json.loads(clips_path.read_text())["clips"] if clips_path.exists() else []
    clips = [clip for clip in clips if clip["id"] != entry["id"]] + [entry]
    save_json_atomic(clips_path, {"clips": clips})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--id", required=True, help="clip id: folder name under demo/data/")
    parser.add_argument("--shot-id", type=int, required=True)
    parser.add_argument("--start", type=int, required=True, help="first source frame")
    parser.add_argument("--end", type=int, required=True, help="source frame after the last one")
    parser.add_argument("--video", type=Path, default=Path("data/raw/MO6ZyevAtdU.mp4"))
    parser.add_argument("--derived", type=Path, default=Path("data/derived"))
    parser.add_argument("--ball-model", default="wasb_tennis")
    parser.add_argument("--threshold", type=float, default=0.5)
    args = parser.parse_args()

    ball_csv = shot_file(args.derived / "ball" / args.ball_model, ".csv", args.shot_id)
    candidates = read_candidates([ball_csv]) if ball_csv else {}
    players = read_players(shot_file(args.derived / "players", ".jsonl", args.shot_id))
    cut_clip(args.video, args.start, args.end, DEMO / "media" / f"{args.id}.mp4")
    out = DEMO / "data" / args.id
    save_json_atomic(out / "overlay.json", {"fps": FPS, "ball_model": args.ball_model, "threshold": args.threshold,
                                            "frames": overlay_frames(candidates, players, args.start, args.end,
                                                                     args.threshold)})
    save_json_atomic(out / "events.json", {"rallies": []})
    save_json_atomic(out / "scouting.json", {"players": {}, "sides": {
        "value": {"points": 0}, "trust": "unreliable", "reason": "no rally logs for this clip yet"}})
    split = split_for_span(args.start, args.end)
    add_clip(DEMO / "data" / "clips.json", {
        "id": args.id, "title": f"Shot {args.shot_id}, frames {args.start}-{args.end - 1} ({split}): "
                                f"{args.ball_model} ball candidates", "video": f"media/{args.id}.mp4",
        "fps": FPS, "width": SOURCE_SIZE[0], "height": SOURCE_SIZE[1], "first_source_frame": args.start,
        "synthetic": False})
    print(f"wrote demo/media/{args.id}.mp4 and demo/data/{args.id}/; ball file: {ball_csv}; "
          f"players: {'yes' if players else 'none yet'}")


if __name__ == "__main__":
    main()
