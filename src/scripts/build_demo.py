"""Build the demo page's data: choose the clips, cut them, and write each clip's overlay, events and scouting.

Reads the pipeline's outputs under --data (default: this repo's data/) and
never writes there. Writes only inside src/demo/:
- src/demo/media/shot_NNN.mp4: the 720p clips (gitignored);
- src/demo/data/clips.json: the clip list, the choice rule and the cut checks;
- src/demo/data/shot_NNN/{overlay,events,scouting}.json.

Without --with-c3 it uses C2's outputs only (ball track, rally logs, camera,
identities, scouting). With --with-c3 it also uses C3's flight-filled ball
track and fitted flights, where they exist.

Another video (src/scripts/run_video.py): --demo-out puts everything in another
folder instead of src/demo/, --prefix keeps its clip ids apart from Rotterdam's,
and --unseen drops the dev-only rule and judges the court fit by its own check
(padel.viz.clips). The defaults build today's page.

Usage:
    python src/scripts/build_demo.py [--data /path/to/data] [--with-c3] [--recut]
                                 [--demo-out DIR] [--prefix kuwait_] [--unseen]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from padel import paths
from padel.court.model import model_lines
import numpy as np

from padel.io.derived import (ball_model_name, candidate_live_shot_ids, load_cameras, load_court_samples,
                              load_players, nearest_sample, set_derived_dir, shot_name, shots_file, source_video,
                              video_fps)
from padel.io.labels import save_json_atomic
from padel.io.meta import make_meta
from padel.viz import overlay_data as od
from padel.viz.ball_track import display_ball
from padel.viz.tags import mark_tags
from padel.viz.side_view import hit_heights, side_view
from padel.viz.view3d import view3d_block
from padel.viz.clips import (EVERY_RALLY_TEXT, RULE_TEXT, SPLIT_LABELS, choose_clips, eligible_shots,
                             every_rally_shots, not_a_point, read_court_verdicts, self_check_verdicts)
from padel.viz.events_data import build_events, parse_logs
from padel.viz.inputs import InputLog, read_ball, read_json, read_names
from padel.viz.media import check_first_frame, cut_clip, probe_clip

REPO = paths.ROOT
DEMO = paths.DEMO
SOURCE_SIZE_PX = (1920, 1080)       # overlay coordinates stay in source pixels (CLAUDE.md)
CLIP_SIZE_PX = (1280, 720)          # the cut clips' size
MAX_FILE_BYTES = 25 * 1000 * 1000   # a free static host's per-file limit (Cloudflare Pages: 25 MiB)
SHOT_LABELS = paths.LABELS / "shots_rotterdam.json"


def clip_entry(shot: dict, rank: int, fps, prefix: str = "", label: str | None = None) -> dict:
    """One clips.json entry: what the page needs to play a clip and line up its overlay.
    label: how the clip's split is named (padel.viz.clips.SPLIT_LABELS by default)."""
    clip_id = prefix + shot_name(shot["shot_id"], "")
    label = label or SPLIT_LABELS[shot["split"]]
    return {
        "id": clip_id,
        "title": f"{label} · rally {rank} · shot {shot['shot_id']:03d} ({shot['seconds']:.1f} s)",
        "split_label": label,
        "video": f"media/{clip_id}.mp4",
        "fps": float(fps),
        "fps_fraction": f"{fps.numerator}/{fps.denominator}",
        "width": SOURCE_SIZE_PX[0],
        "height": SOURCE_SIZE_PX[1],
        "video_width": CLIP_SIZE_PX[0],
        "video_height": CLIP_SIZE_PX[1],
        "source_start_frame": shot["start_frame"],
        "n_frames": shot["end_frame"] - shot["start_frame"],
        "shot_id": shot["shot_id"],
        "split": shot["split"],
        "synthetic": False,
    }


def cut_and_check(video: Path, clip: dict, fps, recut: bool, demo: Path = DEMO) -> dict:
    """Cut the clip into the demo folder if needed, then check it: ffprobe facts and the first-frame pixels."""
    out = demo / clip["video"]
    if recut or not out.exists():
        cut_clip(video, clip["source_start_frame"], clip["source_start_frame"] + clip["n_frames"], fps, out)
    probe = probe_clip(out)
    first = check_first_frame(out, video, clip["source_start_frame"])
    ok = (probe["r_frame_rate"] == clip["fps_fraction"] and probe["frames"] == clip["n_frames"]
          and probe["start_time_s"] == 0.0 and first["best_offset"] == 0 and probe["size_bytes"] < MAX_FILE_BYTES)
    if not ok:
        raise RuntimeError(f"{out}: the cut check failed: {probe} {first}")
    return {"ffprobe": probe, "first_frame": first}


def build_overlay(clip: dict, derived: Path, names: dict[str, str], with_c3: bool, log: InputLog) -> dict:
    """overlay.json for one clip (see padel.viz.overlay_data); names: {slot: identity}."""
    shot_id, start, n = clip["shot_id"], clip["source_start_frame"], clip["n_frames"]
    events_dir = derived / "events"
    court_frames, homographies = load_court_samples(shot_id)
    cam_frames, cameras = load_cameras(shot_id)
    ball_source, ball = read_ball(derived, ball_model_name(), shot_id, with_c3, log)
    ball_points = (od.ball_from_track(ball, start, n) if ball_source == "track"
                   else od.ball_from_candidates(ball, start, n) if ball_source else [])
    flights = read_json(events_dir / "flights" / shot_name(shot_id, ".json"), log) if with_c3 else None
    # Every court sample's ok flag, not only the ok ones: the minimap hides players where the sample is not ok.
    ok_flags = od.court_ok_flags(read_json(derived / "court" / shot_name(shot_id, ".json"), log))
    players = od.player_frames(load_players(shot_id), names, start, n, ok_flags)
    for path in (events_dir / "camera" / shot_name(shot_id, ".json"), derived / "players" / shot_name(shot_id, ".jsonl")):
        if path.exists():
            log.note(path)
    return {
        "fps": clip["fps"], "source_start_frame": start, "n_frames": n, "width": clip["width"],
        "height": clip["height"], "court_line_names": list(model_lines()),
        "court": od.court_samples(court_frames, homographies, start, n),
        "walls": od.wall_samples(cam_frames, cameras, start, n),
        "ball_source": ball_source, "ball_min_score": od.RAW_BALL_MIN_SCORE if ball_source == "raw_detections" else None,
        "ball": ball_points,
        "players": players,
        "minimap_counts": od.minimap_counts(players),
        "flights": od.flight_curves(flights, cam_frames, cameras, start, clip["fps"]) if flights else [],
        "landings": od.fitted_landings(flights, cam_frames, cameras, start) if flights else [],
    }


def reviewed_not_a_point(data: Path) -> set[int]:
    """Shots the review marked as not a live point (padel.viz.clips.not_a_point), from <data>/review/answers.json
    and docs/labels/shots_rotterdam.json; empty for a video nobody reviewed."""
    answers_path = data / "review" / "answers.json"
    answers = json.loads(answers_path.read_text())["answers"] if answers_path.exists() else {}
    shots = json.loads(SHOT_LABELS.read_text())["shots"] if SHOT_LABELS.exists() else []
    return not_a_point(answers, shots)


def build_scouting(derived: Path, log: InputLog) -> dict:
    """scouting.json: C2's match-wide scouting with its trust flags, or "pending" without it."""
    data = read_json(derived / "events" / "scouting.json", log)
    if data is None:
        return {"status": "pending", "players": {}}
    scope = ("all live shots of the highlights package (dev and eval), not only this clip; "
             "highlights show a selection of points, not the whole match")
    return {"status": "ready", "scope": scope, **data}


def build_side_view(clip: dict, overlay: dict, events: dict, names: dict[str, str]) -> dict:
    """Session G's side-view block (padel.viz.side_view): each flight's physics checks and the inferred arcs.
    The camera's centre is the median over the clip's camera samples; hits are lifted to the wrist's height."""
    start, n = clip["source_start_frame"], clip["n_frames"]
    cam_frames, cameras = load_cameras(clip["shot_id"])
    inside = [cam for frame, cam in zip(cam_frames, cameras) if start <= frame < start + n]
    centre = np.median([cam.centre_m for cam in inside], axis=0) if inside else None
    heights = hit_heights(events["rows"], names, load_players(clip["shot_id"]),
                          lambda frame: nearest_sample(frame, cam_frames, cameras))
    spans = [(r["start"], r["end"]) for r in (events.get("rally_stats") or {"rallies": []})["rallies"]]
    return side_view(overlay, events["rows"], spans, heights, centre, clip["fps"])


def build_clip(clip: dict, derived: Path, with_c3: bool, demo: Path = DEMO) -> dict:
    """Write one clip's three JSON files into the demo folder; returns the inputs it read (path -> modification time)."""
    log = InputLog(derived.parent)
    names = read_names(derived / "events", clip["shot_id"], log)
    overlay = build_overlay(clip, derived, names, with_c3, log)
    rally_file = read_json(derived / "events" / "rallies" / shot_name(clip["shot_id"], ".json"), log)
    events = build_events(parse_logs(rally_file) if rally_file else None, clip["source_start_frame"],
                          clip["fps"], names)
    # The ball the page and the video draw by default, in padel.viz.ball_track.BALL_MODE's drawing (session H3's
    # "track", or sessions G and H's "strict"). Display only; the raw track stays.
    overlay["ball_clean"] = display_ball(overlay, events["rows"], *load_court_samples(clip["shot_id"]))
    overlay["side_view"] = build_side_view(clip, overlay, events, names)
    overlay["view3d"] = view3d_block(clip)          # session I: the 3D view's court and cameras (display only)
    # Session H3: which rows get a tag on the page and the video (padel.viz.tags.TAGS; display only).
    events["tag_counts"] = mark_tags(events["rows"])
    scouting = build_scouting(derived, log)
    out = demo / "data" / clip["id"]
    meta = make_meta(inputs=log.files, with_c3=with_c3)
    save_json_atomic(out / "overlay.json", {"meta": meta, **overlay})
    save_json_atomic(out / "events.json", {"meta": meta, "source_start_frame": clip["source_start_frame"],
                                           "fps": clip["fps"], **events})
    save_json_atomic(out / "scouting.json", {"meta": meta, **scouting})
    print(f"{clip['id']}: minimap {overlay['minimap_counts']}")
    return log.files


def rally_shot_ids(derived: Path) -> set[int]:
    """The shot ids with a rally log (derived/events/rallies/shot_NNN.json)."""
    return {int(path.stem.split("_")[1]) for path in (derived / "events" / "rallies").glob("shot_*.json")}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data", type=Path, default=REPO / "data", help="the pipeline's data folder (read only)")
    parser.add_argument("--with-c3", action="store_true", help="also use C3's flight-filled track and flights")
    parser.add_argument("--recut", action="store_true", help="cut the clips again even if they exist")
    parser.add_argument("--demo-out", type=Path, default=DEMO, help="where clips.json, data/ and media/ go")
    parser.add_argument("--prefix", default="", help="clip id prefix, e.g. kuwait_ (another video)")
    parser.add_argument("--unseen", action="store_true",
                        help="another match: no split rule, court fits judged by their own check")
    parser.add_argument("--label", help="how another match's clips are named, e.g. 'Kuwait 2026: another match, "
                                        "never tuned on'")
    parser.add_argument("--every-rally", action="store_true",
                        help="with --unseen: a clip for every shot with a rally log (the web app's runs, session S)")
    args = parser.parse_args()
    derived = args.data / "derived"
    set_derived_dir(derived)

    fps = video_fps()
    summary = derived / "court" / "summary.csv"
    verdicts = self_check_verdicts(summary) if args.unseen else read_court_verdicts(summary)
    # Eval first: nothing was tuned on eval shots, so they are the honest demo and the page opens on one.
    splits = ["unseen"] if args.unseen else ["eval", "dev"]
    left_out = set() if args.unseen else reviewed_not_a_point(args.data)
    main_clips, spares, eligible = [], [], []
    clips = []
    for split in splits:
        found = eligible_shots(shots_file()["shots"], set(candidate_live_shot_ids()), verdicts, fps, args.unseen,
                               split, left_out)
        chosen, spare = choose_clips(found)
        if args.every_rally:          # session S: every rally of an app run gets its page (no spares)
            chosen, spare = every_rally_shots(shots_file()["shots"], rally_shot_ids(derived), verdicts, fps), []
        main_clips, spares, eligible = main_clips + chosen, spares + spare, eligible + found
        clips += [clip_entry(shot, rank, fps, args.prefix, args.label) for rank, shot in enumerate(chosen, start=1)]
    inputs = {}
    for clip in clips:
        clip["media_check"] = cut_and_check(source_video(), clip, fps, args.recut, args.demo_out)
        inputs[clip["id"]] = build_clip(clip, derived, args.with_c3, args.demo_out)
        print(f"{clip['id']}: {clip['media_check']['ffprobe']['size_bytes'] / 1e6:.1f} MB, "
              f"first frame offset {clip['media_check']['first_frame']['best_offset']}")
    meta = make_meta(rule=EVERY_RALLY_TEXT if args.every_rally else RULE_TEXT, chosen=main_clips, spares=spares, eligible_count=len(eligible),
                     left_out_not_a_point=sorted(left_out), with_c3=args.with_c3, inputs=inputs)
    save_json_atomic(args.demo_out / "data" / "clips.json", {"meta": meta, "clips": clips})
    print("clips:", [c["id"] for c in clips], "spares:", [s["shot_id"] for s in spares])


if __name__ == "__main__":
    main()
