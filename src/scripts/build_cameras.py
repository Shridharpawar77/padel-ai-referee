"""Recover a pinhole camera from every ok homography sample of every live shot, with QA drawings.

Writes, per live shot with a court fit:
- data/derived/events/camera/shot_NNN.json: one camera per court sample
  (every 10 frames): f_px, R, t, the camera centre in court metres, and the
  largest floor reprojection gap to H over a 1 m grid (px).
- data/qa/events/camera/shot_NNN.jpg: the middle sample's frame at 720p with
  the projected floor lines (white), net top (yellow), glass panels (cyan)
  and mesh panels (magenta); and data/qa/events/camera_montage.jpg.
- data/derived/events/camera_summary.csv: per-shot numbers and the visual
  verdict from src/configs/camera_visual_verdicts.yaml (filled in by eye).

Usage:
    python src/scripts/build_cameras.py [--shots 12 20] [--no-qa]
"""

from __future__ import annotations

import argparse
import csv
import json
import time

import cv2
import numpy as np
import yaml

from padel import paths
from padel.court import walls
from padel.court.camera import Camera, camera_from_homography, floor_reprojection_px
from padel.court.model import model_lines
from padel.io.derived import (add_data_argument, candidate_live_shot_ids, events_dir, load_court_samples,
                              load_shots, qa_dir, set_data_dir, shot_name, source_video)
from padel.io.meta import make_meta
from padel.io.video import read_frame
from padel.qa import CYAN, MAGENTA, QA_SIZE, WHITE, YELLOW, caption, montage, to_qa
from padel.splits import split_for_span

VERDICTS = paths.CONFIGS / "camera_visual_verdicts.yaml"
LINE_SAMPLES = 40          # points per projected segment, so long lines bend correctly near the frame edge
# A sample's camera is trusted for 3D work (wall contacts, ball height) only if
# it agrees with its own H on the floor and its focal length is close to the
# shot's median. Seen on dev shot 30 (frames 9071-9121, f 1,800-2,150 px against
# a median of 2,700) and shot 25 (frame 7669): the view changes, the floor
# still fits, but the projected net top lands 20-30 px below the tape. Zoomed-in
# views with f 10% above the median (shot 41) still lined up, hence 15%.
MAX_FLOOR_REPROJ_PX = 10.0
MAX_F_DEVIATION = 0.15
MONTAGE_TILE = (480, 270)
MONTAGE_COLUMNS = 6


def camera_dir() -> Path:
    """data/derived/events/camera (or under --data)."""
    return events_dir() / "camera"


def camera_qa_dir() -> Path:
    """data/qa/events/camera (or under --data)."""
    return qa_dir() / "events" / "camera"


def camera_record(frame: int, H: np.ndarray) -> dict | None:
    """One sample's camera as plain JSON values; None when no camera fits the sample's homography.

    A wrong court fit can be a homography that no pinhole camera with the
    principal point at the image centre produces (1/f^2 <= 0). It never
    happened on the Rotterdam video; on the Kuwait window it stopped the run
    (session E). Such a sample gets no camera, like a sample with no court fit.
    """
    try:
        camera = camera_from_homography(H)
    except ValueError:              # padel.court.camera.focal_length_px: no focal length fits this H
        return None
    return {"frame": frame, "f_px": round(camera.f_px, 2), "R": np.round(camera.R, 6).tolist(),
            "t": np.round(camera.t, 4).tolist(), "centre_m": np.round(camera.centre_m, 3).tolist(),
            "floor_reproj_max_px": round(floor_reprojection_px(camera, H), 2)}


def mark_ok(records: list[dict]) -> None:
    """Set each record's `ok`: floor reprojection and focal length within the bounds above."""
    median_f = float(np.median([r["f_px"] for r in records]))
    for r in records:
        r["ok"] = bool(r["floor_reproj_max_px"] <= MAX_FLOOR_REPROJ_PX
                       and abs(r["f_px"] / median_f - 1) <= MAX_F_DEVIATION)


def camera_of(record: dict) -> Camera:
    """Inverse of camera_record."""
    return Camera(record["f_px"], np.array(record["R"]), np.array(record["t"]))


def draw_polyline(image: np.ndarray, camera: Camera, points_m: np.ndarray, colour, thickness: int = 1) -> None:
    """A 3D polyline (court metres), densely sampled, projected and drawn at 720p."""
    dense = np.concatenate([np.linspace(a, b, LINE_SAMPLES) for a, b in zip(points_m[:-1], points_m[1:])])
    pixels = np.array([to_qa(p) for p in camera.project(dense)], dtype=np.int32)
    cv2.polylines(image, [pixels], False, colour, thickness, cv2.LINE_AA)


def draw_court(image: np.ndarray, camera: Camera) -> None:
    """Floor lines, net top and every wall panel outline on a 720p image."""
    for start, end in model_lines().values():
        draw_polyline(image, camera, np.array([[*start, 0.0], [*end, 0.0]]), WHITE)
    for panel in walls.panels():
        corners = walls.panel_corners(panel)
        draw_polyline(image, camera, np.vstack([corners, corners[:1]]), CYAN if panel.material == walls.GLASS else MAGENTA)
    draw_polyline(image, camera, walls.net_top_points(), YELLOW, 2)


def qa_image(shot: dict, record: dict) -> np.ndarray:
    """The sample's frame at 720p with the projected court; also saved to data/qa/events/camera/."""
    image = cv2.resize(read_frame(source_video(), record["frame"]), QA_SIZE, interpolation=cv2.INTER_AREA)
    draw_court(image, camera_of(record))
    caption(image, f"shot {shot['shot_id']} frame {record['frame']} f {record['f_px']:.0f}px  white floor, yellow net "
                   f"top, cyan glass, magenta mesh")
    cv2.imwrite(str(camera_qa_dir() / shot_name(shot["shot_id"], ".jpg")), image, [cv2.IMWRITE_JPEG_QUALITY, 85])
    return image


def summary_row(shot: dict, records: list[dict], verdicts: dict) -> dict:
    """camera_summary.csv row for one shot."""
    f = np.array([r["f_px"] for r in records])
    centres = np.array([r["centre_m"] for r in records])
    verdict = verdicts.get(shot["shot_id"], {})
    return {"shot_id": shot["shot_id"], "split": split_for_span(shot["start_frame"], shot["end_frame"]),
            "samples": len(records), "samples_ok": sum(r["ok"] for r in records),
            "f_median_px": round(float(np.median(f)), 1),
            "f_p10_px": round(float(np.percentile(f, 10)), 1), "f_p90_px": round(float(np.percentile(f, 90)), 1),
            "centre_median_m": " ".join(f"{v:.2f}" for v in np.median(centres, axis=0)),
            "floor_reproj_max_px_median": round(float(np.median([r["floor_reproj_max_px"] for r in records])), 2),
            "visual_verdict": verdict.get("verdict", "ok (montage)"), "note": verdict.get("note", "")}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--shots", type=int, nargs="*")
    parser.add_argument("--no-qa", action="store_true", help="skip the QA images (summary and cameras only)")
    # The verdicts are keyed by the Rotterdam video's shot ids: another video's shots have none.
    parser.add_argument("--no-verdicts", action="store_true", help="ignore src/configs/camera_visual_verdicts.yaml")
    add_data_argument(parser)
    args = parser.parse_args()
    set_data_dir(args.data)
    use_verdicts = VERDICTS.exists() and not args.no_verdicts
    shots, verdicts = load_shots(), yaml.safe_load(VERDICTS.read_text()) if use_verdicts else {}
    camera_dir().mkdir(parents=True, exist_ok=True)
    camera_qa_dir().mkdir(parents=True, exist_ok=True)
    rows, tiles, fit_seconds, frames_covered = [], [], 0.0, 0
    for shot_id in args.shots or candidate_live_shot_ids():
        frames, homographies = load_court_samples(shot_id)
        if not homographies:
            continue
        started = time.perf_counter()
        records = [r for r in (camera_record(int(frame), H) for frame, H in zip(frames, homographies)) if r]
        fit_seconds += time.perf_counter() - started
        if not records:
            continue
        frames_covered += shots[shot_id]["end_frame"] - shots[shot_id]["start_frame"]
        mark_ok(records)
        out = {"meta": make_meta(assumptions="square pixels, zero skew, principal point at the image centre, "
                                             "no lens distortion", max_floor_reproj_px=MAX_FLOOR_REPROJ_PX,
                                 max_f_deviation=MAX_F_DEVIATION),
               "shot_id": shot_id, "samples": records}
        (camera_dir() / shot_name(shot_id, ".json")).write_text(json.dumps(out, indent=1) + "\n")
        rows.append(summary_row(shots[shot_id], records, verdicts))
        if not args.no_qa:
            image = qa_image(shots[shot_id], records[len(records) // 2])
            tiles.append(cv2.resize(image, MONTAGE_TILE, interpolation=cv2.INTER_AREA))
    if tiles:
        cv2.imwrite(str(camera_qa_dir().parent / "camera_montage.jpg"), montage(tiles, MONTAGE_COLUMNS),
                    [cv2.IMWRITE_JPEG_QUALITY, 80])
    with (events_dir() / "camera_summary.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    run = {"meta": make_meta(), "device": "cpu", "frames": frames_covered, "seconds": round(fit_seconds, 2),
           "fps": round(frames_covered / fit_seconds, 1), "fps_note": "camera fits only (one per 10-frame court sample)"}
    (camera_dir() / "run.json").write_text(json.dumps(run, indent=1) + "\n")
    print(f"{len(rows)} shots; wrote {camera_dir()} and {events_dir() / 'camera_summary.csv'}")


if __name__ == "__main__":
    main()
