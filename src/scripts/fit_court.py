"""Fit the image-to-court homography for every candidate live shot, every 10 frames.

Per shot, never across a cut: each sample frame is refined from the
previous good sample's H (following pans and zooms). When that fails, or
at the shot's first frame, the references are tried too:
  - an automatic reference: the best automatic fit on the middle frames of
    the top main-camera dev shots (the main camera barely moves between shots);
  - clicked references, if docs/labels/dev/court_points.json exists (written by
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

--court-fallback (the web app's runs only, sessions N and P; off by default,
so the frozen run is unchanged): after the frozen fit, every shot's passed
samples are checked again line by line (recheck: each painted line on paint,
not only their pooled median), and a sample that fails counts as not ok
(session P: before, only the shots the frozen fit missed were checked). A
shot whose samples then pass on fewer than MIN_SELF_CHECK_OK_SHARE is fitted
again (fallback_samples); the result is kept only if more samples pass, under
the same bound. The shot's file then has a "line_check" record when a sample
failed the check, and a "fallback" record when the fallback ran.

Usage:
    python src/scripts/fit_court.py [--court-fallback]
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import cv2
import numpy as np

from padel import paths
from padel.court import fallback, fit, jumps
from padel.court.model import model_lines, sample_segment
from padel.io.derived import add_data_argument, derived_dir, qa_dir, set_data_dir
from padel.io.meta import make_meta
from padel.io.video import iter_frames, read_frame
from padel.splits import split_for_frame
from padel.viz.clips import MIN_SELF_CHECK_OK_SHARE

REPO_ROOT = paths.ROOT
CLICKS = paths.LABELS / "dev" / "court_points.json"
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
    """One H per clicked frame in docs/labels/dev/court_points.json (empty if the file does not exist)."""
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


def ok_share(samples: list[dict]) -> float:
    """Share of a shot's samples whose fit passed its own check (0 for no samples)."""
    return sum(s["ok"] for s in samples) / len(samples) if samples else 0.0


def needs_fallback(samples: list[dict]) -> bool:
    """Did the frozen fit find no court on this shot, by the web app's and the page's rule (padel.viz.clips:
    its own check passed on at least MIN_SELF_CHECK_OK_SHARE of the samples)?"""
    return ok_share(samples) < MIN_SELF_CHECK_OK_SHARE


def refit_failed(video: Path, samples: list[dict], references: list[tuple[str, np.ndarray]],
                 backwards: bool) -> list[dict]:
    """One pass over a shot's samples, forward or backward in time, with padel.court.fallback.fit_frame. A sample
    that passed is kept and its H carried to the next sample in the pass; one that failed is fitted again from the
    carried H (the camera barely moves between samples 10 frames apart), the references and the fallback's own
    floor guesses, and replaced only if it now passes: the frozen bound (fit.OK_LINE_ERROR_PX) with every painted
    line on paint (fallback.fit_frame refuses anything else)."""
    out, carried = [dict(s) for s in samples], None
    for k in (range(len(out) - 1, -1, -1) if backwards else range(len(out))):
        if out[k]["ok"]:
            carried = np.array(out[k]["H"])
            continue
        starts = ([("next" if backwards else "previous", carried)] if carried is not None else []) + references
        H, error, won = fallback.fit_frame(read_frame(video, out[k]["frame"]), [h for _, h in starts])
        if H is not None and error < fit.OK_LINE_ERROR_PX:
            start = starts[won][0] if won < len(starts) else "near_half"
            out[k] = {"frame": out[k]["frame"], "H": np.round(H, 9).tolist(), "line_err_px": round(error, 3),
                      "ok": True, "start": f"fallback_{start}"}
            carried = H
    return out


def recheck(video: Path, samples: list[dict]) -> list[dict]:
    """The samples with each passed sample checked again by padel.court.fallback.lines_on_paint (each painted line
    on paint, not only their pooled median): one that fails is marked not ok ("failed_line_check"), so the fallback
    neither keeps nor carries it; the others are returned as they were (the same objects). The shot's frames are read
    once, in order (session P: it now runs on every shot, and one seek per sample decoded up to a keyframe's worth
    of frames each)."""
    passed = {s["frame"]: np.array(s["H"]) for s in samples if s["ok"]}
    if not passed:
        return list(samples)
    failed = {index for index, frame in iter_frames(video, min(passed), max(passed) + 1)
              if index in passed and not fallback.lines_on_paint(frame, passed[index])}
    return [dict(s, ok=False, failed_line_check=True) if s["frame"] in failed else s for s in samples]


def fallback_samples(video: Path, checked: list[dict], references: list[tuple[str, np.ndarray]]) -> list[dict]:
    """The web app's second try on a shot (session N), from its samples after recheck: the failed ones fitted
    again forward, then backward (so the samples before the shot's first good fit start from it), then the jump
    check again."""
    forward = refit_failed(video, checked, references, backwards=False)
    return check_jumps(video, refit_failed(video, forward, references, backwards=True))


def line_check_record(samples: list[dict], checked: list[dict]) -> dict:
    """What recheck refused on a shot: how many passed samples failed it, and the shot's ok share before and after."""
    return {"failed": sum(before["ok"] and not after["ok"] for before, after in zip(samples, checked)),
            "ok_share_frozen": round(ok_share(samples), 3), "ok_share_checked": round(ok_share(checked), 3),
            "min_line_points": fallback.MIN_LINE_POINTS}


def apply_fallback(video: Path, shot: dict, doc: dict, references: list[tuple[str, np.ndarray]]) -> dict:
    """The shot's court file after the web app's line check and fallback. Every passed sample is checked line by
    line (recheck, session P: on every shot, so a frozen fit that passes the pooled bound with one line off paint,
    as on Madrid, is never drawn); one that fails counts as not ok. A shot still at MIN_SELF_CHECK_OK_SHARE keeps
    its checked samples; one under it gets the fallback, whose samples replace the checked ones only when more of
    them pass (else it stays under, and is refused). Records "line_check" when a sample failed the check and
    "fallback" when the fallback ran. A shot whose every sample passes the check, with no fallback needed, is
    returned unchanged (the same object, so its file is not rewritten)."""
    if "fallback" in doc:
        return doc
    checked = recheck(video, doc["samples"])
    line_check = {} if checked == doc["samples"] else {"line_check": line_check_record(doc["samples"], checked)}
    if not needs_fallback(checked):
        if not line_check:
            return doc
        return doc | {"samples": checked, "method": shot_method(checked)} | line_check
    samples = fallback_samples(video, checked, references)
    used = ok_share(samples) > ok_share(checked)
    record = {"used": used, "ok_share_frozen": round(ok_share(doc["samples"]), 3),
              "ok_share_line_check": round(ok_share(checked), 3),
              "ok_share_fallback": round(ok_share(samples), 3), "hue_half_width": fallback.HUE_HALF_WIDTH,
              "floor_box_rows": fallback.FLOOR_BOX_ROWS, "floor_box_columns": fallback.FLOOR_BOX_COLUMNS,
              "min_floor_share_in_box": fallback.MIN_FLOOR_SHARE_IN_BOX, "dim_value_share": fallback.DIM_VALUE_SHARE,
              "close_kernel_px": fallback.CLOSE_KERNEL_PX, "min_line_points": fallback.MIN_LINE_POINTS}
    print(f"shot {shot['shot_id']}: fallback {'used' if used else 'not used'}, ok {record['ok_share_frozen']:.0%} "
          f"-> {record['ok_share_line_check']:.0%} after the line check -> {record['ok_share_fallback']:.0%}",
          flush=True)
    kept = samples if used else checked
    return doc | {"samples": kept, "method": shot_method(kept), "fallback": record} | line_check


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


def run_fallback(video: Path, shot: dict, references: list[tuple[str, np.ndarray]]) -> dict:
    """apply_fallback on one shot's court file, written back (with its QA image) when it changed; returns the shot's
    summary row, its note saying how many samples the line check refused and whether the fallback was used."""
    path = court_dir() / f"shot_{shot['shot_id']:03d}.json"
    doc = json.loads(path.read_text())
    after = apply_fallback(video, shot, doc, references)
    if after is not doc:
        path.write_text(json.dumps(after) + "\n")
        cv2.imwrite(str(qa_dir() / "court" / f"shot_{shot['shot_id']:03d}.jpg"), qa_image(video, shot, after["samples"]))
    row = summary_row(shot, after["samples"], after["method"])
    notes = [row["note"]]
    if "line_check" in after:
        notes.append(f"line check refused {after['line_check']['failed']} samples")
    if "fallback" in after:
        notes.append("court fallback " + ("used" if after["fallback"]["used"] else "tried, not used"))
    row["note"] = "; ".join(filter(None, notes))
    return row


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    # The clicked references are frames of the Rotterdam video: another video must not use them.
    parser.add_argument("--no-click-references", action="store_true",
                        help="ignore docs/labels/dev/court_points.json (for any video but the Rotterdam one)")
    parser.add_argument("--court-fallback", action="store_true",
                        help="the web app's second try on shots the frozen fit found no court on (session N)")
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
    if args.court_fallback:
        rows = [run_fallback(video, shot, references) for shot in shots]
    with (court_dir() / "summary.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(sorted(rows, key=lambda r: r["shot_id"]))
    write_montage(sorted(s["shot_id"] for s in shots))
    save_click_frames(video, shots, "dev", qa_dir() / "court_ref_frames")
    save_click_frames(video, shots, "eval", qa_dir() / "court_eval_frames")


if __name__ == "__main__":
    main()
