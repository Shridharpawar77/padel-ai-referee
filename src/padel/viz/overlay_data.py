"""The per-clip overlay data the demo page and the demo video draw: src/demo/data/<clip>/overlay.json.

Every frame number in the output counts from the clip's first frame (clip
frame k is source frame source_start_frame + k). Every pixel is in source
video pixels (1920x1080, CLAUDE.md); the page scales its canvas with the
video, and the renderer scales by 2/3 for 720p.

Inputs (all read only):
- court lines: the shot's court samples (image px -> court m homographies,
  every 10 frames, `ok` ones only), inverted to put the floor lines of
  src/configs/court.yaml into the image;
- ball: C2's (or C3's flight-filled) track CSV, else WASB's raw rank-1 peaks;
- players: session A's players file, named by C2's identities when present,
  each with its minimap status (shown, or why it is hidden);
- walls and net top: C2's per-sample cameras, when present;
- flights and fitted landing points: C3's flights file, when present.
"""

from __future__ import annotations

import csv
from pathlib import Path

import numpy as np

from padel.ball.flight import Flight
from padel.court.camera import Camera
from padel.court.camera_frames import projection_matrices
from padel.court.model import apply_homography, model_lines
from padel.court.walls import net_top_points, panel_corners, panels

# Raw WASB peaks shown when a shot has no track: WASB's own detection
# threshold on its heatmap (0.5). Not tuned: the bake-off has not run yet.
RAW_BALL_MIN_SCORE = 0.5
PIXEL_DIGITS = 1        # 0.1 px: far below the ball's own blur, keeps the JSON small
METRE_DIGITS = 2        # 1 cm
# Session F's brief: a flight's speed and height are shown only where the fit's own
# uncertainty on them is under 15%; otherwise the page says "uncertain".
MAX_LABEL_REL_SIGMA = 0.15
MPS_TO_KMH = 3.6
NET_Y_M = 10.0          # the net's court y (CLAUDE.md court model): y < 10 m is the near half
# Padel is doubles and each team keeps to its own half, so a half never holds
# more than 2 players; a third one there is a foot-point or court-fit error.
MAX_PLAYERS_PER_HALF = 2


def clip_frame(source_frame: int, source_start: int) -> int:
    """Clip frame index (0 = the clip's first frame) of a source frame."""
    return int(source_frame) - int(source_start)


def round_list(values, digits: int) -> list[float]:
    """Rounded plain floats, for JSON."""
    return [round(float(v), digits) for v in np.asarray(values, dtype=float).ravel()]


def court_lines_px(image_to_court: np.ndarray) -> list[list[float]]:
    """Each floor line of src/configs/court.yaml in image pixels, as [x1, y1, x2, y2].

    The sample's homography maps image -> court, so its inverse maps court ->
    image. A homography keeps straight lines straight, so the two projected
    end points are enough.
    """
    court_to_image = np.linalg.inv(image_to_court)
    lines = []
    for start, end in model_lines().values():
        ends = apply_homography(court_to_image, np.array([start, end], dtype=float))
        lines.append(round_list(ends, PIXEL_DIGITS))
    return lines


def court_samples(frames: np.ndarray, homographies: list[np.ndarray], source_start: int, n_frames: int) -> list[dict]:
    """[{frame: clip frame, lines: [[x1, y1, x2, y2], ...]}] for every ok court sample inside the clip."""
    out = []
    for frame, H in zip(frames, homographies):
        k = clip_frame(frame, source_start)
        if 0 <= k < n_frames:
            out.append({"frame": k, "lines": court_lines_px(H)})
    return out


def read_track_rows(path: Path) -> list[dict]:
    """A track CSV's rows as dicts (keeps the `source` column: detected, interpolated, flight or empty)."""
    with Path(path).open(newline="") as f:
        return list(csv.DictReader(f))


def ball_from_track(rows: list[dict], source_start: int, n_frames: int) -> list[list]:
    """[[clip frame, x, y, kind], ...] for the track's visible frames; kind is detected, interpolated or flight."""
    points = []
    for row in rows:
        k = clip_frame(int(row["frame"]), source_start)
        if row["visible"] == "1" and 0 <= k < n_frames:
            points.append([k, round(float(row["x"]), PIXEL_DIGITS), round(float(row["y"]), PIXEL_DIGITS),
                           row["source"] or "detected"])
    return points


def ball_from_candidates(candidates: dict[int, list[dict]], source_start: int, n_frames: int,
                         min_score: float = RAW_BALL_MIN_SCORE) -> list[list]:
    """The fallback without a track: [[clip frame, x, y, "raw"], ...] for rank-1 peaks with score >= min_score."""
    points = []
    for frame in sorted(candidates):
        k = clip_frame(frame, source_start)
        best = candidates[frame][0] if candidates[frame] else None
        if best is not None and best["score"] >= min_score and 0 <= k < n_frames:
            points.append([k, round(best["x"], PIXEL_DIGITS), round(best["y"], PIXEL_DIGITS), "raw"])
    return points


def court_ok_flags(court_file: dict | None) -> dict[int, bool]:
    """{source frame: ok flag} of every court sample in a shot's court file (ok or not); {} without one."""
    return {int(s["frame"]): bool(s["ok"]) for s in court_file["samples"]} if court_file else {}


def court_ok_at(frame: int, ok_flags: dict[int, bool]) -> bool:
    """Whether the court sample nearest a source frame is flagged ok; False if the shot has no sample."""
    if not ok_flags:
        return False
    return ok_flags[min(ok_flags, key=lambda f: abs(f - frame))]


def court_half(y_m: float) -> str:
    """"near" or "far": the half of the court a court y (m) lies on."""
    return "near" if y_m < NET_Y_M else "far"


def minimap_status(players: list[dict], court_ok: bool) -> list[str]:
    """Each player's minimap status in one frame: "shown", or why hidden.

    Hidden: "court_not_ok" (the frame's court sample is flagged not ok, so
    every foot point is suspect), "no_foot_point", or "third_on_half". A half
    holding more than MAX_PLAYERS_PER_HALF keeps the players whose slot is on
    that half (near_left on the near half, ...) and hides the others there.
    """
    if not court_ok:
        return ["court_not_ok"] * len(players)
    status = ["shown" if p.get("foot_m") is not None else "no_foot_point" for p in players]
    for half in ("near", "far"):
        on_half = [i for i, p in enumerate(players) if status[i] == "shown" and court_half(p["foot_m"][1]) == half]
        if len(on_half) > MAX_PLAYERS_PER_HALF:
            own = [i for i in on_half if str(players[i].get("slot")).startswith(half)][:MAX_PLAYERS_PER_HALF]
            for i in on_half:
                if i not in own:
                    status[i] = "third_on_half"
    return status


def player_entries(players: list[dict], names: dict[str, str], court_ok: bool) -> list[dict]:
    """One frame's players: name (C2's identity, else the slot), slot, box (px), foot point (m), minimap status."""
    out = []
    for player, status in zip(players, minimap_status(players, court_ok)):
        slot = player.get("slot")
        foot = player.get("foot_m")
        out.append({"name": names.get(slot, slot), "slot": slot, "box": round_list(player["box"], PIXEL_DIGITS),
                    "foot_m": round_list(foot, METRE_DIGITS) if foot is not None else None, "minimap": status})
    return out


def player_frames(players_by_frame: dict[int, list[dict]], names: dict[str, str], source_start: int,
                  n_frames: int, ok_flags: dict[int, bool]) -> list[dict]:
    """[{frame: clip frame, players: [...]}] for every clip frame with players (keypoints left out).

    ok_flags: {source frame: ok} of the shot's court samples (court_ok_flags).
    """
    out = []
    for frame in sorted(players_by_frame):
        k = clip_frame(frame, source_start)
        if 0 <= k < n_frames and players_by_frame[frame]:
            entries = player_entries(players_by_frame[frame], names, court_ok_at(frame, ok_flags))
            out.append({"frame": k, "players": entries})
    return out


def minimap_counts(frames: list[dict]) -> dict:
    """How often the minimap hides players (player_frames output): frames per reason, and players hidden."""
    statuses = [[p["minimap"] for p in entry["players"]] for entry in frames]
    return {"frames": len(statuses),
            "frames_court_not_ok": sum("court_not_ok" in s for s in statuses),
            "frames_third_on_half": sum("third_on_half" in s for s in statuses),
            "players_third_on_half": sum(s.count("third_on_half") for s in statuses)}


def wall_sample(camera: Camera) -> dict:
    """The net top (polyline) and every glass and mesh panel outline, projected through one camera (px)."""
    return {"net": [round_list(p, PIXEL_DIGITS) for p in camera.project(net_top_points())],
            "panels": [{"material": panel.material, "wall": panel.wall,
                        "px": [round_list(p, PIXEL_DIGITS) for p in camera.project(panel_corners(panel))]}
                       for panel in panels()]}


def wall_samples(frames: np.ndarray, cameras: list[Camera], source_start: int, n_frames: int) -> list[dict]:
    """[{frame: clip frame, net, panels}] for every trusted camera sample inside the clip."""
    out = []
    for frame, camera in zip(frames, cameras):
        k = clip_frame(frame, source_start)
        if 0 <= k < n_frames:
            out.append({"frame": k, **wall_sample(camera)})
    return out


def good_segments(flights: dict) -> list[dict]:
    """C3's segments whose single fit is good (in the court, not weak, and explaining its frames)."""
    return [s for s in flights.get("segments", []) if s.get("fit") and s["fit"].get("good")]


def flight_curve(segment: dict, P_by_frame: dict[int, np.ndarray], fps: float
                 ) -> tuple[list[int], np.ndarray, np.ndarray]:
    """A good segment's fitted 3D path at each of its frames that has a camera: (frames, (N, 2) px, (N, 3) m)."""
    fit = segment["fit"]
    flight = Flight(t0_frame=fit["t0_frame"], state=np.array(fit["position_m"] + fit["velocity_mps"], dtype=float),
                    residuals_px=np.zeros(1), covariance=np.zeros((6, 6)))
    frames = [f for f in range(segment["first_frame"], segment["last_frame"] + 1) if f in P_by_frame]
    if not frames:
        return [], np.zeros((0, 2)), np.zeros((0, 3))
    positions = flight.states_at(frames, fps)[:, :3]
    pixels = [project_point(P_by_frame[f], p) for f, p in zip(frames, positions)]
    return frames, np.array(pixels), positions


def project_point(P: np.ndarray, point_m) -> np.ndarray:
    """One court point (m) through a 3x4 projection matrix -> (x, y) px."""
    h = P @ np.append(np.asarray(point_m, dtype=float), 1.0)
    return h[:2] / h[2]


def flight_curves(flights: dict, cam_frames: np.ndarray, cameras: list[Camera], source_start: int,
                  fps: float) -> list[dict]:
    """[{first, last (clip frames), points_px, points_m, speed_mps, rms_px}] for each good C3 flight segment.

    points_m is the fitted 3D path (court metres, one point per frame from first to last) for the page's side
    view. It rests on one camera: depth along the camera's line of sight is known only to about 0.8 m (C3).
    """
    out = []
    for segment in good_segments(flights):
        wanted = list(range(segment["first_frame"], segment["last_frame"] + 1))
        P_by_frame = projection_matrices(wanted, cam_frames, cameras)
        frames, pixels, positions = flight_curve(segment, P_by_frame, fps)
        if frames:
            out.append({"first": clip_frame(frames[0], source_start), "last": clip_frame(frames[-1], source_start),
                        "points_px": [round_list(p, PIXEL_DIGITS) for p in pixels],
                        "points_m": [round_list(p, METRE_DIGITS) for p in positions],
                        "speed_mps": segment["fit"]["speed_mps"], "rms_px": segment["fit"]["rms_px"],
                        **flight_numbers(segment, frames, positions, fps)})
    return out


def launch_speed(fit: dict) -> tuple[float, float]:
    """The fitted speed at the flight's first frame (m/s) and its standard deviation, to first order from the
    velocity sigmas.

    ASSUMPTION: the fit stores each component's own sigma, not their
    correlations, so the components are treated as independent.
    """
    velocity, sigma = np.array(fit["velocity_mps"]), np.array(fit["sigma_velocity_mps"])
    speed = float(np.linalg.norm(velocity))
    return speed, float(np.sqrt(np.sum((velocity / speed) ** 2 * sigma ** 2)))


def apex_height(fit: dict, frames: list[int], positions: np.ndarray, fps: float) -> tuple[float, float, int]:
    """The fitted path's highest point over the drawn frames: (height m, its standard deviation m, its index).

    The sigma is first order for a drag-free arc z = z0 + vz t - g t^2 / 2:
    at the top's time t, d(top)/d(z0) = 1 and d(top)/d(vz) = t, whether the
    top is the arc's peak or an end of the segment. ASSUMPTION: z0 and vz
    are treated as independent (the fit stores no correlations) and drag is
    left out of the derivative; one camera fixes depth only to about 0.8 m,
    and a height error grows with it.
    """
    k = int(np.argmax(positions[:, 2]))
    t_s = (frames[k] - fit["t0_frame"]) / fps
    sigma = float(np.hypot(fit["sigma_position_m"][2], t_s * fit["sigma_velocity_mps"][2]))
    return float(positions[k, 2]), sigma, k


def flight_numbers(segment: dict, frames: list[int], positions: np.ndarray, fps: float) -> dict:
    """The side view's numbers for one good flight: speed just after the contact that started it (km/h; None
    when no contact starts the segment), its highest point (m), each with its relative uncertainty, the
    index of the highest point in points_m, and the label text ("uncertain" over MAX_LABEL_REL_SIGMA)."""
    fit = segment["fit"]
    speed_mps, speed_sigma = launch_speed(fit)
    apex_m, apex_sigma, apex_index = apex_height(fit, frames, positions, fps)
    speed_rel, apex_rel = speed_sigma / speed_mps, apex_sigma / apex_m
    parts = []
    if segment.get("start_cut") is not None:
        parts.append(f"{speed_mps * MPS_TO_KMH:.0f} km/h" if speed_rel < MAX_LABEL_REL_SIGMA else "speed uncertain")
    parts.append(f"top {apex_m:.1f} m" if apex_rel < MAX_LABEL_REL_SIGMA else "top uncertain")
    return {"speed_kmh": round(speed_mps * MPS_TO_KMH, 1) if segment.get("start_cut") is not None else None,
            "speed_rel_sigma": round(speed_rel, 3), "apex_m": round(apex_m, METRE_DIGITS),
            "apex_rel_sigma": round(apex_rel, 3), "apex_index": apex_index, "label": " · ".join(parts)}


def fitted_landings(flights: dict, cam_frames: np.ndarray, cameras: list[Camera], source_start: int) -> list[dict]:
    """[{frame (clip), court_m [x, y], sigma_m, px}] for C3's good contacts whose joint fit says floor.

    px is the landing point through the camera at that frame (None without one).
    """
    out = []
    for contact in flights.get("contacts", []):
        if contact.get("good") and contact.get("type_by_fit") == "floor" and contact.get("point_m"):
            frame = int(round(contact["tau_frame"]))
            P = projection_matrices([frame], cam_frames, cameras).get(frame)
            px = round_list(project_point(P, contact["point_m"]), PIXEL_DIGITS) if P is not None else None
            out.append({"frame": clip_frame(frame, source_start),
                        "court_m": round_list(contact["point_m"][:2], METRE_DIGITS),
                        "sigma_m": round_list(contact.get("point_sigma_m", [])[:2], METRE_DIGITS), "px": px})
    return out
