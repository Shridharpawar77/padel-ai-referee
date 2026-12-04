"""One clean ball for the demo (session G): the ball track cut into pieces, and only the pieces that pass every gate.

Display only. It reads a clip's overlay (ball points, fitted flights, player
boxes) and its event rows (the rally log's contacts), and writes what the
page and the rendered video draw: one fitted trail per shown piece, one ring
where a detection sits on that trail, and a small floor ellipse at each floor
bounce. Nothing here changes a pipeline output or a score: a hidden piece is
still in the track the scores were computed from, and the page's "raw
detections" switch draws every per-frame point again.

All frames are clip frames; all pixels are source pixels (1920x1080).

The thresholds are session G's starting values (its brief), not published
padel numbers; any change made after looking at the dev clips is noted beside
the constant and in docs/decisions.md.
"""

from __future__ import annotations

import numpy as np

from padel.court.model import apply_homography

MAX_GAP_FRAMES = 6          # a longer run of frames without a track point ends a piece
MIN_OBSERVED_FRAMES = 8     # detected (not gap-filled) frames a piece needs to be shown
MIN_OBSERVED_SHARE = 0.6    # ... and the detected share of its frames, first to last
MAX_FIT_RMS_PX = 5.0        # detections against the piece's fitted curve (RMS, px)
MIN_TRAVEL_PX = 12.0        # logos, fixtures and shoes standing still do not move this far
# A player's box: the top HEAD_SHARE is the head (about 1/7 of a standing body, plus margin), the bottom
# FOOT_SHARE the feet. A white head band or shoe looks like a ball to WASB.
HEAD_SHARE = 0.18
FOOT_SHARE = 0.12
RING_ON_CURVE_PX = 8.0      # the ring is at full strength only where a detection is this close to the curve
RING_DIM_FRAMES = 3         # then dimmed through a gap of up to 3 frames...
RING_FADE_FRAMES = 6        # ...then faded out over about 0.2 s (29.97 fps)
RING_DIM_ALPHA = 0.5
CONTACT_REACH_FRAMES = 3    # a piece's curve is carried up to an adjacent contact at most this far
BOUNCE_ELLIPSE_RADIUS_M = 0.25  # the floor mark at a bounce: a circle of this radius on the floor
BOUNCE_ELLIPSE_POINTS = 16
COURT_X_M, COURT_Y_M = (0.0, 10.0), (0.0, 20.0)   # the court's floor (CLAUDE.md court model)
# Session H: a piece that one quadratic cannot fit is cut where its path bends (a bounce or hit the rally log
# missed), so the real ball on either side can still be drawn. Display only; the switch turns it off.
SPLIT_AT_BENDS = True
MIN_BEND_DEG = 20.0         # a cut needs the two sides' velocities at it to differ by this much in direction...
MIN_SPEED_CHANGE = 0.3      # ...or by this share of the faster side's speed (a ball slowing at a glass bounce)
# WASB's point leads a fast ball (it sits 5 to 10 px off a fitted curve on real-looking fast flights, session G),
# so the RMS limit grows with the piece's median speed: the larger of MAX_FIT_RMS_PX and this share of it, never
# above MAX_FAST_RMS_PX. Chosen on dev clips 30, 32 and 80 (docs/decisions.md, session H).
SPEED_SCALED_RMS = True
RMS_SPEED_SHARE = 0.25      # px of RMS allowed per px per frame of median speed
MAX_FAST_RMS_PX = 10.0
CONTACT_EVENTS = ("contact", "serve")
OBSERVED_KIND = "detected"  # the track's other kinds (interpolated, flight) are filled in, not seen
PIXEL_DIGITS = 1


def split_pieces(points: list[list], contact_frames: list[int], max_gap: int = MAX_GAP_FRAMES) -> list[dict]:
    """Cut a clip's ball points into pieces.

    points: [[clip frame, x px, y px, kind], ...] sorted by frame. A new piece
    starts after a run of more than max_gap frames without a point, and at
    every contact frame (the point at the contact starts the new flight). The
    clip is one shot, so its ends are the only shot cuts. Returns
    [{"points", "start_contact", "end_contact"}]: the contact frame that
    started or ended the piece, else None.
    """
    contacts = sorted(set(int(c) for c in contact_frames))
    pieces, current = [], []
    for point in points:
        if current:
            crossed = [c for c in contacts if current[-1][0] < c <= point[0]]
            if point[0] - current[-1][0] - 1 > max_gap or crossed:
                pieces.append({"points": current, "end_contact": crossed[0] if crossed else None})
                current = []
        current.append(point)
    if current:
        pieces.append({"points": current, "end_contact": None})
    for i, piece in enumerate(pieces):
        piece["start_contact"] = pieces[i - 1]["end_contact"] if i > 0 else None
    return pieces


def quadratic_rms(seen: np.ndarray) -> float:
    """RMS (px) of detections [frame, x, y] about their own least-squares quadratic in time; inf under 3."""
    if len(seen) < 3:
        return float("inf")
    fitted = quadratic_curve(seen, list(seen[:, 0].astype(int)))
    return float(np.sqrt(np.mean(np.sum((seen[:, 1:] - fitted) ** 2, axis=1))))


def rejoin_unbent(pieces: list[dict]) -> list[dict]:
    """Rejoin two neighbouring pieces split only by a contact when one quadratic fits both within
    MAX_FIT_RMS_PX: the contact did not bend the ball's path in the image, so it is not drawn as a break.

    Most of the rally log's contacts are untyped candidates (about 37% of
    them match a labelled bounce on eval), and cutting a smooth flight at each
    leaves pieces too short to show. A real bounce or hit bends the path, so
    its two sides stay apart. Display only: the contacts stay in the log.
    """
    out = []
    for piece in pieces:
        previous = out[-1] if out else None
        if previous is not None and piece["start_contact"] is not None:
            both = np.vstack([observed(previous), observed(piece)])
            if quadratic_rms(both) <= MAX_FIT_RMS_PX:
                previous["points"] = previous["points"] + piece["points"]
                previous["end_contact"] = piece["end_contact"]
                continue
        out.append(dict(piece))
    for i, piece in enumerate(out):
        piece["start_contact"] = out[i - 1]["end_contact"] if i > 0 else None
    return out


def rms_limit(seen: np.ndarray) -> float:
    """The curve gate's RMS limit (px) for detections [frame, x, y]: MAX_FIT_RMS_PX, or with SPEED_SCALED_RMS the
    larger of that and RMS_SPEED_SHARE x the median speed between detections (px per frame), at most
    MAX_FAST_RMS_PX."""
    if not SPEED_SCALED_RMS or len(seen) < 2:
        return MAX_FIT_RMS_PX
    speeds = np.hypot(*np.diff(seen[:, 1:], axis=0).T) / np.diff(seen[:, 0])
    return float(min(max(MAX_FIT_RMS_PX, RMS_SPEED_SHARE * np.median(speeds)), MAX_FAST_RMS_PX))


def velocity_at(seen: np.ndarray, frame: int) -> np.ndarray:
    """Image velocity (px per frame, x and y) at a frame of the least-squares quadratic through detections
    [frame, x, y]."""
    t0 = seen[0, 0]
    degree = min(2, len(seen) - 1)
    return np.array([np.polyval(np.polyder(np.polyfit(seen[:, 0] - t0, seen[:, k], degree)), frame - t0)
                     for k in (1, 2)])


def path_turns(left: np.ndarray, right: np.ndarray, frame: int) -> bool:
    """Does the path turn at a frame: the two sides' fitted velocities there differ by at least MIN_BEND_DEG in
    direction or MIN_SPEED_CHANGE (a share of the faster side's speed) in speed? left, right: detections."""
    a, b = velocity_at(left, frame), velocity_at(right, frame)
    speed_a, speed_b = np.hypot(*a), np.hypot(*b)
    faster = max(speed_a, speed_b)
    if faster == 0:
        return False
    if abs(speed_a - speed_b) / faster >= MIN_SPEED_CHANGE:
        return True
    cosine = np.dot(a, b) / (speed_a * speed_b)       # both speeds are > 0 here: they differ by under 30%
    return float(np.degrees(np.arccos(np.clip(cosine, -1.0, 1.0)))) >= MIN_BEND_DEG


def best_bend_cut(seen: np.ndarray) -> int | None:
    """The index i that best splits detections [frame, x, y] into seen[:i] and seen[i:]: the lowest combined RMS
    of one quadratic per side, each side with at least MIN_OBSERVED_FRAMES; None if the piece is too short."""
    best, best_error = None, float("inf")
    for i in range(MIN_OBSERVED_FRAMES, len(seen) - MIN_OBSERVED_FRAMES + 1):
        error = quadratic_rms(seen[:i]) ** 2 * i + quadratic_rms(seen[i:]) ** 2 * (len(seen) - i)
        if error < best_error:
            best, best_error = i, error
    return best


def cut_at(piece: dict, frame: int) -> tuple[dict, dict]:
    """A piece cut in two at a bend frame (a detection, which starts the second part), each part marked as
    ending or starting at a bend; the cut counts as a contact for curve_frames and the head-and-feet rule.

    The first part ends at its last detection: gap-filled points between it
    and the cut belong to neither part, because the turn happened somewhere
    in that gap and neither side's curve knows where (carried on, the first
    curve and its dimmed ring ran 70 px past the turn on eval shot 20).
    """
    before = [p for p in piece["points"] if p[0] < frame]
    last_seen = max(p[0] for p in before if p[3] == OBSERVED_KIND)
    left = dict(piece, points=[p for p in before if p[0] <= last_seen], end_contact=frame, end_bend=True)
    right = dict(piece, points=[p for p in piece["points"] if p[0] >= frame], start_contact=frame, start_bend=True)
    return left, right


def split_at_bends(piece: dict) -> list[dict]:
    """A piece cut where its path bends so that every part fits one quadratic within its rms_limit; [piece] when
    it already fits or no such cut exists.

    The cut is at best_bend_cut, made only if the path turns there
    (path_turns) and each side then fits, directly or after its own bend cuts.
    Only the drawing changes: the rally log keeps its contacts as they are.
    """
    seen = observed(piece)
    if quadratic_rms(seen) <= rms_limit(seen):
        return [piece]
    i = best_bend_cut(seen)
    if i is None or not path_turns(seen[:i], seen[i:], int(seen[i, 0])):
        return [piece]
    parts = [part for side in cut_at(piece, int(seen[i, 0])) for part in split_at_bends(side)]
    if all(quadratic_rms(observed(part)) <= rms_limit(observed(part)) for part in parts):
        return parts
    return [piece]


def observed(piece: dict) -> np.ndarray:
    """(N, 3) [frame, x, y] of a piece's detected points (not gap-filled)."""
    rows = [p[:3] for p in piece["points"] if p[3] == OBSERVED_KIND]
    return np.array(rows, dtype=float).reshape(-1, 3)


def curve_frames(piece: dict) -> list[int]:
    """The frames a piece's curve is drawn over: its points' span, carried to an adjacent contact up to
    CONTACT_REACH_FRAMES away, so the trails before and after a bounce meet in a clean V."""
    first, last = piece["points"][0][0], piece["points"][-1][0]
    start, end = piece.get("start_contact"), piece.get("end_contact")
    if start is not None and 0 < first - start <= CONTACT_REACH_FRAMES:
        first = start
    if end is not None and 0 < end - last <= CONTACT_REACH_FRAMES:
        last = end
    return list(range(int(first), int(last) + 1))


def covering_flight(seen: np.ndarray, flights: list[dict]) -> dict | None:
    """The fitted 3D flight (overlay "flights": first, last, points_px) spanning every detected frame of a
    piece, else None."""
    if len(seen) == 0:
        return None
    first, last = seen[0, 0], seen[-1, 0]
    return next((f for f in flights if f["first"] <= first and last <= f["last"]), None)


def quadratic_curve(seen: np.ndarray, frames: list[int]) -> np.ndarray:
    """(len(frames), 2) px: x and y each fitted as a quadratic in time to the detections, least squares.

    A quadratic in image x and y is the drag-free, distance-free shape of a
    flight; perspective bends a long flight away from it, which the RMS gate
    then catches.
    """
    t0 = seen[0, 0]
    degree = min(2, len(seen) - 1)
    cx = np.polyfit(seen[:, 0] - t0, seen[:, 1], degree)
    cy = np.polyfit(seen[:, 0] - t0, seen[:, 2], degree)
    t = np.asarray(frames, dtype=float) - t0
    return np.column_stack([np.polyval(cx, t), np.polyval(cy, t)])


def fit_curve(piece: dict, flights: list[dict]) -> dict:
    """A piece's fitted curve: the reprojected 3D flight where one spans the piece, else a quadratic.

    Returns {"source": "flight" or "quadratic", "frames": [...], "px": (N, 2), "rms_px", "flight"}; the
    frames are curve_frames (cut to the flight's own frames when the flight gives the curve).
    """
    seen = observed(piece)
    frames = curve_frames(piece)
    flight = covering_flight(seen, flights)
    if flight is not None:
        frames = [f for f in frames if flight["first"] <= f <= flight["last"]]
        px = np.array([flight["points_px"][f - flight["first"]] for f in frames], dtype=float)
    elif len(seen) >= 2:
        px = quadratic_curve(seen, frames)
    else:
        return {"source": "none", "frames": [], "px": np.zeros((0, 2)), "rms_px": float("inf"), "flight": None}
    at = {f: p for f, p in zip(frames, px)}
    errors = [np.hypot(*(row[1:] - at[int(row[0])])) for row in seen if int(row[0]) in at]
    rms = float(np.sqrt(np.mean(np.square(errors)))) if errors else float("inf")
    return {"source": "flight" if flight is not None else "quadratic", "frames": frames, "px": px,
            "rms_px": rms, "flight": flight}


def in_head_or_feet(point, boxes: list[list[float]]) -> bool:
    """Whether an image point (px) lies in the head or feet part of any player box [x1, y1, x2, y2] (px)."""
    x, y = point
    for x1, y1, x2, y2 in boxes:
        height = y2 - y1
        if x1 <= x <= x2 and (y1 <= y <= y1 + HEAD_SHARE * height or y2 - FOOT_SHARE * height <= y <= y2):
            return True
    return False


def failed_gates(piece: dict, curve: dict, boxes_by_frame: dict[int, list], continues_shown: bool) -> list[str]:
    """The gates a piece fails (empty: it is shown).

    continues_shown: the piece before it was shown and ended at a contact
    (not a long gap), so a start at a player's racket, head or feet is the
    same ball carrying on.
    """
    seen = observed(piece)
    span = piece["points"][-1][0] - piece["points"][0][0] + 1
    failed = []
    if len(seen) < MIN_OBSERVED_FRAMES:
        failed.append("fewer than 8 detected frames")
    if len(seen) < MIN_OBSERVED_SHARE * span:
        failed.append("under 60% of its frames detected")
    if not curve["rms_px"] <= rms_limit(seen):
        failed.append("off its fitted curve")
    if len(seen) and np.hypot(*np.ptp(seen[:, 1:], axis=0)) <= MIN_TRAVEL_PX:
        failed.append("does not move")
    if len(seen) and not continues_shown and in_head_or_feet(seen[0, 1:], boxes_by_frame.get(int(seen[0, 0]), [])):
        failed.append("starts on a player's head or feet")
    return failed


def reflection_note(curve: dict) -> str | None:
    """A note (not a gate) when the piece's 3D flight leaves the court's floor plan: behind a back or side
    glass, where only a reflection can be. Today's 3D fits put some true flights there too (one camera fixes
    depth only to about 0.8 m), so this hides nothing yet."""
    flight = curve.get("flight")
    if flight is None or not flight.get("points_m"):
        return None
    xy = np.array(flight["points_m"], dtype=float)[:, :2]
    outside = ((xy[:, 0] < COURT_X_M[0]) | (xy[:, 0] > COURT_X_M[1]) |
               (xy[:, 1] < COURT_Y_M[0]) | (xy[:, 1] > COURT_Y_M[1]))
    return "3D fit behind the glass" if outside.any() else None


def ring_alpha(since_on: int) -> float:
    """The ring's strength a number of frames after the last detection on the curve (0 = on it now):
    1, then RING_DIM_ALPHA through a gap of RING_DIM_FRAMES, then fading to 0 over RING_FADE_FRAMES."""
    if since_on == 0:
        return 1.0
    if since_on <= RING_DIM_FRAMES:
        return RING_DIM_ALPHA
    return max(0.0, RING_DIM_ALPHA * (1 - (since_on - RING_DIM_FRAMES) / (RING_FADE_FRAMES + 1)))


def ring_frames(curve: dict, piece: dict) -> list[list[float]]:
    """[[frame, x, y, alpha], ...]: where the ring sits on a shown piece's curve, and how strongly.

    Starts at the first detection within RING_ON_CURVE_PX of the curve;
    ring_alpha says how it dims and fades through a gap. Only on the curve's
    own frames: past the curve's end nothing says where the ball went (a
    ring held at the last point sat beside the ball on the dev clips), so
    the ring stops there and the next piece's ring takes over.
    """
    seen = {int(row[0]): row[1:] for row in observed(piece)}
    out, last_on = [], None
    for frame, position in zip(curve["frames"], curve["px"]):
        if frame in seen and np.hypot(*(seen[frame] - position)) <= RING_ON_CURVE_PX:
            last_on = frame
        alpha = ring_alpha(frame - last_on) if last_on is not None else 0.0
        if alpha > 0:
            out.append([int(frame), round(float(position[0]), PIXEL_DIGITS), round(float(position[1]), PIXEL_DIGITS),
                        round(alpha, 2)])
    return out


def merge_rings(rings: list[list[list[float]]]) -> list[list[float]]:
    """One ring per frame: where two pieces' rings overlap (a fade meeting the next start), the stronger."""
    best = {}
    for ring in rings:
        for entry in ring:
            if entry[0] not in best or entry[3] > best[entry[0]][3]:
                best[entry[0]] = entry
    return [best[f] for f in sorted(best)]


def floor_circle_px(court_xy, image_to_court: np.ndarray) -> list[list[float]]:
    """A circle of BOUNCE_ELLIPSE_RADIUS_M on the floor around a court point (m), in image px (an ellipse)."""
    angles = np.linspace(0, 2 * np.pi, BOUNCE_ELLIPSE_POINTS, endpoint=False)
    circle = np.asarray(court_xy, dtype=float) + BOUNCE_ELLIPSE_RADIUS_M * np.column_stack([np.cos(angles),
                                                                                           np.sin(angles)])
    px = apply_homography(np.linalg.inv(image_to_court), circle)
    return [[round(float(x), PIXEL_DIGITS), round(float(y), PIXEL_DIGITS)] for x, y in px]


def bounce_marks(rows: list[dict], court_frames, homographies) -> list[dict]:
    """[{frame (clip), colour: in/out/abstain, px: [[x, y], ...]}]: each floor contact in the event rows as a
    floor ellipse at its court point, through the court sample nearest its source frame. A floor contact
    without a court point, or a shot without court samples, gets none."""
    marks = []
    for row in rows:
        if row["event"] != "contact" or row["surface"] != "floor" or not row.get("court_m") or len(court_frames) == 0:
            continue
        nearest = int(np.argmin(np.abs(np.asarray(court_frames) - row["source_frame"])))
        marks.append({"frame": row["frame"], "colour": row.get("minimap") or "abstain",
                      "px": floor_circle_px(row["court_m"][:2], homographies[nearest])})
    return marks


def piece_entry(piece: dict, curve: dict, failed: list[str]) -> dict:
    """What the page keeps of one piece: its frames, fit, gates and reflection note, and its curve when shown."""
    entry = {"first": int(piece["points"][0][0]), "last": int(piece["points"][-1][0]),
             "detected": len(observed(piece)), "curve_source": curve["source"],
             "rms_px": round(min(curve["rms_px"], 999.0), 2), "shown": not failed, "failed": failed,
             "reflection_note": reflection_note(curve), "starts_at_bend": bool(piece.get("start_bend"))}
    if not failed:
        entry["curve"] = [[int(f), round(float(x), PIXEL_DIGITS), round(float(y), PIXEL_DIGITS)]
                          for f, (x, y) in zip(curve["frames"], curve["px"])]
    return entry


def gate_counts(entries: list[dict]) -> dict:
    """How many pieces there are, how many are shown, and how many hidden pieces fail each gate."""
    hidden = [e for e in entries if not e["shown"]]
    gates = sorted({gate for e in hidden for gate in e["failed"]})
    return {"pieces": len(entries), "shown": len(entries) - len(hidden),
            "hidden_by_gate": {gate: sum(gate in e["failed"] for e in hidden) for gate in gates},
            "reflection_notes": sum(e["reflection_note"] is not None for e in entries),
            "bend_cuts": sum(bool(e.get("starts_at_bend")) for e in entries)}


def clean_ball(overlay: dict, rows: list[dict], court_frames=(), homographies=()) -> dict:
    """The "ball_clean" block of a clip's overlay.json: every piece (shown or hidden, with the gates it
    failed), the ring per frame, the floor-bounce marks and the counts.

    overlay: the clip's overlay (ball, flights, players); rows: its event rows
    (padel.viz.events_data); court_frames, homographies: the shot's ok court
    samples (source frames; image px -> court m).
    """
    contacts = [row["frame"] for row in rows if row["event"] in CONTACT_EVENTS]
    boxes = {entry["frame"]: [p["box"] for p in entry["players"]] for entry in overlay["players"]}
    entries, rings = [], []
    pieces = rejoin_unbent(split_pieces(overlay["ball"], contacts))
    if SPLIT_AT_BENDS:
        pieces = [part for piece in pieces for part in split_at_bends(piece)]
    for piece in pieces:
        curve = fit_curve(piece, overlay.get("flights", []))
        continues = bool(entries) and entries[-1]["shown"] and piece["start_contact"] is not None
        entry = piece_entry(piece, curve, failed_gates(piece, curve, boxes, continues))
        if entry["shown"]:
            rings.append(ring_frames(curve, piece))
        entries.append(entry)
    return {"pieces": entries, "ring": merge_rings(rings), "bounces": bounce_marks(rows, court_frames, homographies),
            "counts": gate_counts(entries)}
