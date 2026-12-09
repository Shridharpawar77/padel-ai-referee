"""Run the flight stage on one shot and turn the result into the output files (src/scripts/fit_flights.py).

Reads C2's ball track and the raw top-3 candidates, the per-shot cameras,
court samples and players. Writes
- data/derived/events/flights/shot_NNN.json: segments, contacts, reflections;
- data/derived/events/flight_tracks/<model>/shot_NNN.csv: the ball track after
  reflections are removed, with gaps filled from flights (source "flight")
  where one fits well, and C2's straight-line fill ("interpolated") elsewhere.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import replace
from pathlib import Path

import numpy as np

from padel.ball import flight as fl
from padel.ball import flight_shot as fs
from padel.ball import gap_fill
from padel.ball import reflections as rf
from padel.ball import track as tr
from padel.court.camera_frames import projection_matrices
from padel.io.ball_candidates import read_candidates
from padel.io.ball_tracks import read_track
from padel.io.derived import (derived_dir, events_dir, load_cameras, load_court_samples, load_players, load_shots,
                              shot_name, video_fps)


def flights_path(shot_id: int) -> Path:
    """data/derived/events/flights/shot_NNN.json."""
    return events_dir() / "flights" / shot_name(shot_id, ".json")


def flight_track_path(shot_id: int, model: str) -> Path:
    """data/derived/events/flight_tracks/<model>/shot_NNN.csv."""
    return events_dir() / "flight_tracks" / model / shot_name(shot_id, ".csv")


def c2_track_path(shot_id: int, model: str) -> Path:
    """C2's track: data/derived/events/ball_tracks/<model>/shot_NNN.csv."""
    return events_dir() / "ball_tracks" / model / shot_name(shot_id, ".csv")


def raw_peaks(shot_id: int, model: str) -> dict:
    """A model's raw top-3 peaks for a shot ({frame: [(x, y, score)]}), empty if it never ran there."""
    path = derived_dir() / "ball" / model / shot_name(shot_id, ".csv")
    return read_candidates(path) if path.exists() else {}


def load_shot(shot_id: int, model: str,
              pipeline_version: str = gap_fill.DEFAULT_PIPELINE_VERSION) -> fs.ShotData | None:
    """Everything the flight fits need for one shot; None without a C2 track or a court fit.

    pipeline_version "1.4" also reads TrackNetV3's peaks, to fill the track's gaps (padel.ball.gap_fill)."""
    shot = load_shots()[shot_id]
    court = load_court_samples(shot_id)
    if not c2_track_path(shot_id, model).exists() or len(court[0]) == 0:
        return None
    fps = float(video_fps())
    cameras = load_cameras(shot_id)
    frames = list(range(shot["start_frame"], shot["end_frame"]))
    fill_peaks = raw_peaks(shot_id, gap_fill.FILL_MODEL) if pipeline_version == gap_fill.FILL_VERSION else None
    return fs.ShotData(shot_id, shot["start_frame"], shot["end_frame"], read_track(c2_track_path(shot_id, model)),
                       raw_peaks(shot_id, model), projection_matrices(frames, *cameras), load_players(shot_id),
                       court, cameras, fps, tr.max_step_px(np.median(np.stack(court[1]), axis=0), video_fps()),
                       fill_peaks)


def fill_candidates(first: fs.PassResult, data: fs.ShotData, rejected: list[dict]) -> dict:
    """Version 1.4: TrackNetV3's peaks that may fill the track's gaps. The first pass's reflection test runs on
    them as on WASB's, and a peak on a WASB candidate already rejected as a reflection is dropped too."""
    theirs = fs.path_reflections(first, replace(data, candidates=data.fill_peaks))
    return gap_fill.usable_peaks(data.fill_peaks, rejected + theirs)


def process_shot(data: fs.ShotData) -> tuple[dict, list[dict], fs.PassResult]:
    """Both passes on one shot: (the flights JSON body, the final track rows, the second pass).

    With TrackNetV3's peaks (version 1.4), the rebuilt track's gaps are filled from them before the second pass;
    every point of the rebuilt track stays."""
    first = fs.run_pass(data.track, data)
    rejected = fs.path_reflections(first, data) + fs.behind_wall_flights(first, data)
    cleaned = fs.without(data.candidates, rejected)
    rows = tr.build_track(data.start_frame, data.end_frame, cleaned, data.step_limit_px)
    if data.fill_peaks is not None:
        rows = gap_fill.fill_rows(rows, fill_candidates(first, data, rejected), data.step_limit_px)
    second = fs.run_pass(fs.rows_to_track(rows), data)
    final_rows = fs.flight_filled_rows(rows, second, data)
    body = {"shot_id": data.shot_id, "first_pass": pass_summary(first), "second_pass": pass_summary(second),
            "reflections": [rounded_reflection(r, data) for r in rejected],
            "segments": [segment_json(s) for s in second.segments],
            "contacts": [contact_json(c) for c in second.contacts.values()],
            "track_sources": dict(Counter(r["source"] or "none" for r in final_rows))}
    return body, final_rows, second


def pass_summary(result: fs.PassResult) -> dict:
    """Counts for one pass: cuts, segments, fitted and good flights, joint fits."""
    fitted = [s for s in result.segments if s.court is not None or s.anywhere is not None]
    return {"cuts": result.cuts, "segments": len(result.segments), "fitted": len(fitted),
            "good_single": sum(bool(s.court and s.court.good) for s in result.segments),
            "paths": dict(Counter(s.path_source or "none" for s in result.segments)),
            "joint_fits": sum(c.best is not None for c in result.contacts.values()),
            "joint_good": sum(c.good for c in result.contacts.values())}


def rounded_reflection(r: dict, data: fs.ShotData) -> dict:
    """A rejected candidate for the JSON, with the vanishing-point check where the ball's pixel is known."""
    out = {k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items()}
    if "ball_px" in r and r["frame"] in data.P:
        # The mirror test places the reflection on the line from the fitted ball to the vanishing point
        # by construction; the detected ball gives a check that does not lean on the fit.
        for key, ball in (("vanishing_line_angle_deg", r["ball_px"]),
                          ("vanishing_line_angle_detected_deg", r["detected_ball_px"])):
            angle = rf.line_angle_deg(data.P[r["frame"]], r["wall"], ball, (r["x"], r["y"]))
            out[key] = None if angle is None else round(angle, 2)
    return out


def segment_json(s: fs.SegmentFit) -> dict:
    """One segment for the JSON: frames, cuts, both fits, and the path used."""
    frames = s.segment.frames
    return {"first_frame": int(frames[0]), "last_frame": int(frames[-1]), "detected_frames": len(frames),
            "start_cut": s.start_cut, "end_cut": s.end_cut,
            "fit": s.court.summary() if s.court else None,
            "fit_anywhere": s.anywhere.summary() if (s.anywhere and s.anywhere is not s.court) else None,
            "path": s.path_source, "weak": bool(s.court.weak) if s.court else True,
            "answer": "flight" if s.path is not None else "c2"}


def joint_json(fit) -> dict:
    """One contact type's joint fit for the JSON."""
    return {"valid": fit.valid, "why_invalid": fit.why_invalid, "cost": round(fit.cost, 2),
            "score": round(fit.score(None), 2), "inlier_rms_px": round(min(fit.inlier_rms_px, 1e6), 2),
            "inlier_share": round(fit.inlier_share, 3), "tau_frame": round(fit.tau_frame, 3),
            "point_m": fl.rounded(fit.point_m)}


def type_by_fit(fit) -> str:
    """The surface a joint fit's type means: floor, glass or mesh (by the panel at the point), net, or racket."""
    if fit.kind in ("floor", "net"):
        return fit.kind
    if fit.kind == "free":
        return "racket"
    panel = rf.walls.panel_at(fit.kind, float(fit.point_m[rf.walls.WALL_PLANES[fit.kind][2]]), float(fit.point_m[2]))
    return panel.material if panel else "other"


def contact_json(c: fs.ContactFit) -> dict:
    """One contact for the JSON: C2's type, the type by fit, the refined time and point, and every type's cost."""
    out = {"candidate_frame": c.frame, "found_by": c.described.get("found_by", "c2_candidates"),
           "rule_type": c.described["type"], "prior_kind": c.prior_kind,
           "hitter_foot_m": None if c.hitter_foot is None else fl.rounded(c.hitter_foot), "good": c.good,
           "pixels_good": c.pixels_good, "weights": c.weights, "first_surface": c.first_surface,
           "decided_by": c.decided_by, "types": {f.kind: joint_json(f) for f in c.fits}}
    if c.best is not None:
        best = c.best
        out.update(kind=best.kind, type_by_fit=type_by_fit(best), weight=round(c.weight, 4),
                   tau_frame=round(best.tau_frame, 3), point_m=fl.rounded(best.point_m),
                   point_sigma_m=fl.rounded(best.point_sigma_m()),
                   point_cov_xy=[fl.rounded(row, 5) for row in best.point_covariance_xy()],
                   v_in_mps=fl.rounded(best.v_in, 2), v_out_mps=fl.rounded(best.v_out, 2),
                   speed_in_mps=round(float(np.linalg.norm(best.v_in)), 2),
                   speed_out_mps=round(float(np.linalg.norm(best.v_out)), 2),
                   inlier_rms_px=round(min(best.inlier_rms_px, 1e6), 2), frames=len(best.residuals_px))
    return out
