"""Fit the image-to-court homography for every candidate live shot, every 10 frames.

Per shot, never across a cut: each sample frame is refined from the
previous good sample's H (following pans and zooms). When that fails, or
at the shot's first frame, the references are tried too:
  - an automatic reference: the best automatic fit on the middle frames of
    the top main-camera dev shots (the main camera barely moves between shots);
  - clicked references, if labels/dev/court_points.json exists (written by
    session B's label_court tool), each fitted with RANSAC.
padel.court.fit also always tries a fresh guess from the lit near half.

Outputs (gitignored):
    data/derived/court/shot_<id>.json   {meta, shot_id, method, samples: [{frame, H, line_err_px, ok, start}]}
    data/derived/court/summary.csv      shot_id, method, median line error, ok share, visual verdict, note
    data/qa/court/shot_<id>.jpg         720p frame with the projected court (middle sample)
    data/qa/court_montage.jpg           all shots' QA images, small
    data/qa/court_ref_frames/frame_<i>.jpg  6 full-size frames for clicking landmarks

method is "auto" if the shot's first good sample started from an automatic
guess, "ref" if from a clicked reference, "none" if no sample is good.

Usage:
    python scripts/fit_court.py
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import cv2
import numpy as np

from padel.court import fit, jumps
from padel.court.model import model_lines, sample_segment
from padel.io.derived import add_data_argument, derived_dir, qa_dir, set_data_dir
from padel.io.meta import make_meta
from padel.io.video import iter_frames, read_frame
from padel.splits import split_for_frame

REPO_ROOT = Path(__file__).resolve().parents[1]
CLICKS = REPO_ROOT / "labels" / "dev" / "court_points.json"
SAMPLE_STEP = 10              # plan: a homography sample every 10 frames
LIVE_MIN_P = 0.3              # same candidate live shots as the ball and player runs
N_REFERENCE_SHOTS = 8         # dev main-camera shots tried for the automatic reference
N_CLICK_FRAMES = 6            # full-size frames saved for clicking
QA_SIZE = (1280, 720)
MONTAGE_TILE = (320, 180)
MONTAGE_COLUMNS = 6


def court_dir() -> Path:
    """data/derived/court (or under --data): the court samples and summary.csv."""
    return derived_dir() / "court"


def candidate_shots() -> list[dict]:
    """Candidate live shots (pre-label live or p_live >= 0.3), highest p_live first, with main_camera."""
    shots = {s["shot_id"]: s for s in json.loads((derived_dir() / "shots.json").read_text())["shots"]}
    prelabels = json.loads((derived_dir() / "shot_prelabels.json").read_text())["shots"]
    live = [p for p in prelabels if p["prelabel"] == "live" or p["p_live"] >= LIVE_MIN_P]
    return [dict(shots[p["shot_id"]], main_camera=p["main_camera"], p_live=p["p_live"])
            for p in sorted(live, key=lambda p: -p["p_live"])]


def middle_frame(shot: dict) -> int:
    """The middle frame index of a shot."""
    return (shot["start_frame"] + shot["end_frame"] - 1) // 2


def automatic_reference(video: Path, shots: list[dict]) -> tuple[np.ndarray | None, int | None]:
    """The lowest-error automatic fit on the middle frame of the top dev main-camera shots."""
    dev_main = [s for s in shots if s["main_camera"] and split_for_frame(middle_frame(s)) == "dev"]
    best, best_error, best_frame = None, float("inf"), None
    for shot in dev_main[:N_REFERENCE_SHOTS]:
        H, error, _ = fit.fit_frame(read_frame(video, middle_frame(shot)), [])
        if H is not None and error < best_error:
            best, best_error, best_frame = H, error, middle_frame(shot)
    print(f"automatic reference: frame {best_frame}, line error {best_error:.2f} px", flush=True)
    return best, best_frame


def click_references() -> list[np.ndarray]:
    """One H per clicked frame in labels/dev/court_points.json (empty if the file does not exist)."""
    if not CLICKS.exists():
        return []
    frames = json.loads(CLICKS.read_text())["frames"]
    return [fit.fit_from_points(f["points"]) for f in frames if len(f["points"]) >= 4]


def fit_shot(video: Path, shot: dict, references: list[tuple[str, np.ndarray]]) -> list[dict]:
    """Samples every SAMPLE_STEP frames: {frame, H, line_err_px, ok, start}."""
    samples, previous = [], None
    for index, frame in iter_frames(video, shot["start_frame"], shot["end_frame"]):
        if (index - shot["start_frame"]) % SAMPLE_STEP:
            continue
        H, error, start = None, float("inf"), None
        if previous is not None:
            H, error, won = fit.fit_frame(frame, [previous])
            start = "previous" if won == 0 else "near_half"
        if H is None or error >= fit.OK_LINE_ERROR_PX:
            H, error, won = fit.fit_frame(frame, [h for _, h in references])
            start = references[won][0] if 0 <= won < len(references) else ("near_half" if won >= 0 else None)
        ok = H is not None and error < fit.OK_LINE_ERROR_PX
        samples.append({"frame": index, "H": None if H is None else np.round(H, 9).tolist(),
                        "line_err_px": None if H is None else round(error, 3), "ok": ok, "start": start})
        previous = H if ok else previous   # only a good fit is carried forward
    return samples


def check_jumps(video: Path, samples: list[dict]) -> list[dict]:
    """The samples after padel.court.jumps: a fit whose lines jump while the picture stays still falls
    back to the last consistent sample's H and is flagged (session C4). Reads the ok samples' frames."""
    wanted = {s["frame"] for s in samples if s["ok"]}
    if not wanted:
        return samples
    frames = {index: frame for index, frame in iter_frames(video, min(wanted), max(wanted) + 1) if index in wanted}
    return jumps.check_samples(samples, frames)


def jump_constants() -> dict:
    """The jump check's thresholds, for the court files' meta."""
    return {"still_px": jumps.STILL_PX, "jump_px": jumps.JUMP_PX, "measure": "median landmark move"}


def shot_method(samples: list[dict]) -> str:
    """auto, ref (first good sample came from a clicked reference) or none."""
    good = [s for s in samples if s["ok"]]
    if not good:
        return "none"
    return "ref" if good[0]["start"] == "click_reference" else "auto"


def draw_court(frame: np.ndarray, H: np.ndarray, caption: str) -> np.ndarray:
    """720p copy of the frame with the projected model lines and a caption."""
    image = frame.copy()
    for start, end in model_lines().values():
        points = fit.court_to_image(H, sample_segment(start, end, 0.1)).round().astype(np.int32)
        cv2.polylines(image, [points.reshape(-1, 1, 2)], False, (0, 255, 255), 2)
    image = cv2.resize(image, QA_SIZE, interpolation=cv2.INTER_AREA)
    cv2.putText(image, caption, (12, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)
    return image


def qa_image(video: Path, shot: dict, samples: list[dict]) -> np.ndarray:
    """QA image of the shot's middle sample: projected lines if it has an H, else the bare frame."""
    sample = samples[len(samples) // 2]
    frame = read_frame(video, sample["frame"])
    caption = f"shot {shot['shot_id']} f{sample['frame']} "
    if sample["H"] is None:
        image = cv2.resize(frame, QA_SIZE, interpolation=cv2.INTER_AREA)
        cv2.putText(image, caption + "NO FIT", (12, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
        return image
    caption += f"err {sample['line_err_px']:.1f}px {'ok' if sample['ok'] else 'NOT ok'}"
    return draw_court(frame, np.array(sample["H"]), caption)


def write_montage(shot_ids: list[int]) -> None:
    """All shots' QA images as one montage, data/qa/court_montage.jpg."""
    tiles = [cv2.resize(cv2.imread(str(qa_dir() / "court" / f"shot_{i:03d}.jpg")), MONTAGE_TILE) for i in shot_ids]
    while len(tiles) % MONTAGE_COLUMNS:
        tiles.append(np.zeros_like(tiles[0]))
    rows = [np.hstack(tiles[i:i + MONTAGE_COLUMNS]) for i in range(0, len(tiles), MONTAGE_COLUMNS)]
    cv2.imwrite(str(qa_dir() / "court_montage.jpg"), np.vstack(rows))


def save_click_frames(video: Path, shots: list[dict], split: str, out: Path) -> None:
    """N_CLICK_FRAMES full-size middle frames of main-camera shots in one split, spread over time.

    Dev frames are for clicked reference fits (label_court --purpose ref);
    eval frames are for measuring the automatic fit's error (--purpose eval).
    """
    in_split = sorted([s for s in shots if s["main_camera"] and split_for_frame(middle_frame(s)) == split],
                      key=lambda s: s["start_frame"])
    if not in_split:       # a short video can lie wholly inside one split's blocks (session G's app): nothing to save
        return
    picks =[in_split[int(i)] for i in np.linspace(0, len(in_split) - 1, N_CLICK_FRAMES).round()]
    out.mkdir(parents=True, exist_ok=True)
    for shot in picks:
        index = middle_frame(shot)
        cv2.imwrite(str(out / f"frame_{index:05d}.jpg"), read_frame(video, index), [cv2.IMWRITE_JPEG_QUALITY, 95])


def summary_row(shot: dict, samples: list[dict], method: str) -> dict:
    """One summary.csv row; the visual verdict and note are filled in by hand after looking."""
    errors = [s["line_err_px"] for s in samples if s["line_err_px"] is not None]
    return {"shot_id": shot["shot_id"], "method": method,
            "median_line_err_px": round(float(np.median(errors)), 2) if errors else "",
            "ok_share": round(sum(s["ok"] for s in samples) / len(samples), 3),
            "visual_verdict": "", "note": "" if shot["main_camera"] else "not main camera (pre-label)"}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    # The clicked references are frames of the Rotterdam video: another video must not use them.
    parser.add_argument("--no-click-references", action="store_true",
                        help="ignore labels/dev/court_points.json (for any video but the Rotterdam one)")
    add_data_argument(parser)
    args = parser.parse_args()
    set_data_dir(args.data)
    video = REPO_ROOT / json.loads((derived_dir() / "shots.json").read_text())["video"]
    shots = candidate_shots()
    automatic, reference_frame = automatic_reference(video, shots)
    clicked = [] if args.no_click_references else click_references()
    references = ([("auto_reference", automatic)] if automatic is not None else []) + \
                 [("click_reference", H) for H in clicked]
    (qa_dir() / "court").mkdir(parents=True, exist_ok=True)
    court_dir().mkdir(parents=True, exist_ok=True)
    rows = []
    for shot in shots:
        path = court_dir() / f"shot_{shot['shot_id']:03d}.json"
        if path.exists():   # resumable: keep finished shots
            doc = json.loads(path.read_text())
            rows.append(summary_row(shot, doc["samples"], doc["method"]))
            continue
        samples = check_jumps(video, fit_shot(video, shot, references))
        method = shot_method(samples)
        meta = make_meta(sample_step=SAMPLE_STEP, ok_line_error_px=fit.OK_LINE_ERROR_PX, jump_check=jump_constants(),
                         automatic_reference_frame=reference_frame,
                         n_click_references=sum(name == "click_reference" for name, _ in references))
        doc = {"meta": meta, "shot_id": shot["shot_id"], "method": method, "samples": samples}
        path.write_text(json.dumps(doc) + "\n")
        cv2.imwrite(str(qa_dir() / "court" / f"shot_{shot['shot_id']:03d}.jpg"), qa_image(video, shot, samples))
        rows.append(summary_row(shot, samples, method))
        print(f"shot {shot['shot_id']}: {method}, ok {rows[-1]['ok_share']:.0%}, "
              f"median err {rows[-1]['median_line_err_px']} px", flush=True)
    with (court_dir() / "summary.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(sorted(rows, key=lambda r: r["shot_id"]))
    write_montage(sorted(s["shot_id"] for s in shots))
    save_click_frames(video, shots, "dev", qa_dir() / "court_ref_frames")
    save_click_frames(video, shots, "eval", qa_dir() / "court_eval_frames")


if __name__ == "__main__":
    main()
