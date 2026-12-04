"""The ball the demo draws by default (session H3): visible wherever its track is consistent.

Display only. Session G's clean ball (padel.viz.ball_pieces) showed a piece
only when one fitted curve explained all of it, so the ring was on screen for
only 14 to 44% of the frames. This module instead follows the track frame by
frame: a detection joins a run when it lands where the run's last two points
predict, and a run of at least MIN_RUN_DETECTIONS such detections shows its
ring on every one of its frames. Isolated detections, jumps that come straight
back, things that do not move and runs that stay on a player's head or feet
are hidden. The trail is the run's own detections smoothed with a local
quadratic, cut at logged contacts and sharp turns.

BALL_MODE picks the drawing: "track" (this module) or "strict" (sessions G
and H's gated pieces). Either way nothing here changes a pipeline output or a
score: a hidden detection stays in the scored track, and the page's "raw
detections" switch draws every per-frame point again.

All frames are clip frames; all pixels are source pixels (1920x1080). The
thresholds are the session H3 brief's starting values; any change made after
looking at the dev clips (30, 32, 80) is noted beside the constant and in
docs/decisions.md.
"""

from __future__ import annotations

import numpy as np

from padel.viz.ball_pieces import (CONTACT_EVENTS, OBSERVED_KIND, PIXEL_DIGITS, bounce_marks, clean_ball,
                                   in_head_or_feet, merge_rings)

BALL_MODE = "track"            # "strict" brings back sessions G and H's drawing
MAX_TRACK_GAP_FRAMES = 3       # a run carries on through at most this many frames without a detection
# The brief's 15 px broke one flight into runs of 2 and 3 on dev clip 30: WASB's point jitters 5 to 10 px a frame,
# so a two-point velocity is that far off too. 25 px halved the broken runs on dev clips 30, 32 and 80; 30 px
# added little (docs/decisions.md, session H3).
PREDICT_TOL_PX = 25.0          # a detection continues a run within the larger of this...
PREDICT_TOL_SPEED_SHARE = 0.6  # ...and this share of the ball's speed (px per frame) of the predicted point
MAX_START_STEP_PX = 60.0       # a run's second point, or a run carrying on a shown one: at most this far per frame
JUMP_RETURN_FRAMES = 3         # a detection that jumps away is dropped when the run picks up again this soon
MIN_RUN_DETECTIONS = 4         # consistent detections in a row before a run's ring shows (no flicker)
STATIC_TRAVEL_PX = 12.0        # a run that moves less than this over STATIC_WINDOW_FRAMES is a logo, fixture
STATIC_WINDOW_FRAMES = 15      # or shoe, not the ball
SMOOTH_HALF_FRAMES = 3         # the trail: a local quadratic over the detections within this many frames
SHARP_TURN_DEG = 45.0          # the trail restarts where the path turns this sharply (a bounce or hit not logged)
TURN_STEP_FRAMES = 2           # the turn is measured between the points this many detections before and after
MIN_TURN_STEP_PX = 8.0         # ... and only where the ball moves at least this far on both sides (not jitter)
RING_DIM_ALPHA = 0.5           # the ring through a gap inside a run (up to MAX_TRACK_GAP_FRAMES), on its path
# Session I: no ring in a gap inside a run (the trail still runs through it). On the dev clips (30, 32, 80) the
# dimmed gap ring sat off the ball in 8 of its 32 frames, against 3 of 75 crops of rings on a detection: the
# detections either side of a gap often jump between a ball and its ghost (the broadcast's doubled image), so the
# smoothed path between them misses both (docs/decisions.md, session I). True brings back session H3's dimmed ring.
RING_IN_GAPS = False
# Past a run's end the brief had the ring go on dimmed for 3 frames, then fade over 3. On dev clips 32 and 80 that
# ring sat off the ball in about 56 of 66 crops (the ball had turned at a player or left the picture), so it is
# off: 0 frames each (docs/decisions.md, session H3).
RING_DIM_FRAMES = 0            # frames past a run's end with the dimmed ring...
RING_FADE_FRAMES = 0           # ...then fading out over this many
TRAIL_SECONDS = 1.0            # the trail reaches back at most this far, fading toward its tail
TRAIL_WIDTH_PX = (3, 1)        # thin: from about 3 px (newest) to 1 px (oldest)


def detections(ball: list[list]) -> np.ndarray:
    """(N, 3) [frame, x, y] of the overlay's detected ball points (not gap-filled), by frame."""
    rows = [p[:3] for p in ball if p[3] == OBSERVED_KIND]
    return np.array(rows, dtype=float).reshape(-1, 3)


def prediction(run: list[np.ndarray], frame: float) -> tuple[np.ndarray, float]:
    """Where a run's last two points put the ball at a later frame (px), and how far a detection may be from it.

    With one point the ball may be anywhere within MAX_START_STEP_PX per frame of it; with two or more, a
    straight-line prediction from the last two, within the larger of PREDICT_TOL_PX and
    PREDICT_TOL_SPEED_SHARE of their speed (px per frame).
    """
    last = run[-1]
    if len(run) == 1:
        return last[1:], MAX_START_STEP_PX * (frame - last[0])
    before = run[-2]
    velocity = (last[1:] - before[1:]) / (last[0] - before[0])
    tolerance = max(PREDICT_TOL_PX, PREDICT_TOL_SPEED_SHARE * float(np.hypot(*velocity)))
    return last[1:] + velocity * (frame - last[0]), tolerance


def continues(run: list[np.ndarray], point: np.ndarray) -> bool:
    """Whether a detection [frame, x, y] continues a run: soon enough after it and where it predicts."""
    if point[0] - run[-1][0] > MAX_TRACK_GAP_FRAMES + 1:
        return False
    predicted, tolerance = prediction(run, point[0])
    return float(np.hypot(*(point[1:] - predicted))) <= tolerance


def comes_back(run: list[np.ndarray], seen: np.ndarray, i: int) -> int | None:
    """After a detection i that does not continue the run: the index of the first later detection within
    JUMP_RETURN_FRAMES that does (so i, and any jump between, is dropped), else None."""
    for j in range(i + 1, len(seen)):
        if seen[j][0] - seen[i][0] > JUMP_RETURN_FRAMES:
            return None
        if continues(run, seen[j]):
            return j
    return None


def build_runs(seen: np.ndarray) -> tuple[list[np.ndarray], int]:
    """Chain detections (N, 3) [frame, x, y] into runs of consistent detections.

    Returns the runs ((M, 3) arrays) and how many jumps were dropped. A
    detection that does not continue the current run is dropped if the run
    picks up again within JUMP_RETURN_FRAMES; otherwise the run ends and a new
    one starts there (a bounce or hit the prediction could not follow).
    """
    runs, run, dropped, i = [], [], 0, 0
    while i < len(seen):
        if not run or continues(run, seen[i]):
            run.append(seen[i])
            i += 1
            continue
        back = comes_back(run, seen, i)
        if back is not None:
            dropped += back - i
            i = back
            continue
        runs.append(np.array(run))
        run = []
    if run:
        runs.append(np.array(run))
    return runs, dropped


def is_static(run: np.ndarray) -> bool:
    """Whether a run moves less than STATIC_TRAVEL_PX per STATIC_WINDOW_FRAMES of its span (or in all, when
    shorter): a logo, a fixture or a shoe standing still, not the ball."""
    span = run[-1, 0] - run[0, 0] + 1
    extent = float(np.hypot(*np.ptp(run[:, 1:], axis=0)))
    return extent < STATIC_TRAVEL_PX * max(span, STATIC_WINDOW_FRAMES) / STATIC_WINDOW_FRAMES


def carries_on(run: np.ndarray, shown_before: np.ndarray | None) -> bool:
    """Whether a run starts where the last shown run could have gone next: within MAX_TRACK_GAP_FRAMES + 1
    frames of its end and MAX_START_STEP_PX per frame of its last point."""
    if shown_before is None:
        return False
    return continues([shown_before[-1]], run[0])


def off_the_player(run: np.ndarray, boxes_by_frame: dict[int, list], carried: bool) -> np.ndarray:
    """A run without its start on a player's head or feet (a white head band or shoe looks like the ball):
    from its first detection outside every head and foot area, unless it carries on a shown run."""
    if carried:
        return run
    for i, row in enumerate(run):
        if not in_head_or_feet(row[1:], boxes_by_frame.get(int(row[0]), [])):
            return run[i:]
    return run[:0]


def run_failures(run: np.ndarray, shown_part: np.ndarray) -> list[str]:
    """Why a run is hidden (empty: it is shown). shown_part: the run once off a player's head or feet."""
    failed = []
    if len(run) < MIN_RUN_DETECTIONS:
        failed.append("fewer than 4 consistent detections")
    elif is_static(run):
        failed.append("does not move")
    elif len(shown_part) < MIN_RUN_DETECTIONS:
        failed.append("stays on a player's head or feet")
    return failed


def turn_deg(run: np.ndarray, i: int) -> float:
    """The angle (degrees) between the ball's way in to detection i and its way out, over TURN_STEP_FRAMES
    detections each side; 0 where either side moves less than MIN_TURN_STEP_PX (jitter, not a turn)."""
    k = TURN_STEP_FRAMES
    if i < k or i + k >= len(run):
        return 0.0
    way_in, way_out = run[i, 1:] - run[i - k, 1:], run[i + k, 1:] - run[i, 1:]
    if min(np.hypot(*way_in), np.hypot(*way_out)) < MIN_TURN_STEP_PX:
        return 0.0
    cosine = float(np.dot(way_in, way_out) / (np.hypot(*way_in) * np.hypot(*way_out)))
    return float(np.degrees(np.arccos(np.clip(cosine, -1.0, 1.0))))


def cut_indices(run: np.ndarray, contact_frames: list[int]) -> list[int]:
    """Indices of a run's detections where its trail restarts: the detection nearest each logged contact
    inside the run, and each sharpest point of a turn over SHARP_TURN_DEG (the largest within
    TURN_STEP_FRAMES of each other)."""
    cuts = set()
    for contact in contact_frames:
        if run[0, 0] < contact < run[-1, 0]:
            cuts.add(int(np.argmin(np.abs(run[:, 0] - contact))))
    angles = [turn_deg(run, i) for i in range(len(run))]
    for i, angle in enumerate(angles):
        near = angles[max(0, i - TURN_STEP_FRAMES):i + TURN_STEP_FRAMES + 1]
        if angle > SHARP_TURN_DEG and angle == max(near):
            cuts.add(i)
    return sorted(c for c in cuts if 0 < c < len(run) - 1)


def smooth_path(part: np.ndarray) -> np.ndarray:
    """(F, 3) [frame, x, y] for every frame from a run part's first detection to its last: a quadratic in
    time fitted to the part's detections within SMOOTH_HALF_FRAMES of each frame (fewer degrees when the
    window has fewer points), so the trail does not jitter. It never reaches across the part's ends, so a
    bounce stays a sharp V."""
    out = []
    for frame in range(int(part[0, 0]), int(part[-1, 0]) + 1):
        near = part[np.abs(part[:, 0] - frame) <= SMOOTH_HALF_FRAMES]
        degree = min(2, len(near) - 1)
        t = near[:, 0] - frame
        x = np.polyval(np.polyfit(t, near[:, 1], degree), 0.0) if degree > 0 else near[0, 1]
        y = np.polyval(np.polyfit(t, near[:, 2], degree), 0.0) if degree > 0 else near[0, 2]
        out.append([frame, float(x), float(y)])
    return np.array(out)


def trail_parts(run: np.ndarray, contact_frames: list[int]) -> list[np.ndarray]:
    """A shown run cut into the parts its trail is drawn in, each smoothed (smooth_path). Neighbouring parts
    share the detection at the cut, so the two strokes meet there."""
    cuts = [0] + cut_indices(run, contact_frames) + [len(run) - 1]
    return [smooth_path(run[a:b + 1]) for a, b in zip(cuts[:-1], cuts[1:])]


def ring_on_run(paths: list[np.ndarray], run: np.ndarray) -> dict[int, list[float]]:
    """{frame: [frame, x, y, alpha]}: the ring on a shown run's smoothed path, at full strength where the
    frame has a detection, and through a gap RING_DIM_ALPHA if RING_IN_GAPS, else none. At a cut, the earlier
    part's point is used."""
    seen = set(int(f) for f in run[:, 0])
    ring = {}
    for path in paths:
        for frame, x, y in path:
            frame = int(frame)
            if frame in ring or (frame not in seen and not RING_IN_GAPS):
                continue
            ring[frame] = [frame, x, y, 1.0 if frame in seen else RING_DIM_ALPHA]
    return ring


def ring_past_end(path: np.ndarray, stop_frame: float) -> list[list[float]]:
    """[[frame, x, y, alpha], ...] after a run's last frame: on along the path's last velocity, dimmed for
    RING_DIM_FRAMES, then fading over RING_FADE_FRAMES; never at or past stop_frame (a logged contact, where
    the ball turns, or the next shown run's start)."""
    last = path[-1]
    velocity = path[-1, 1:] - path[-2, 1:] if len(path) > 1 else np.zeros(2)
    out = []
    for step in range(1, RING_DIM_FRAMES + RING_FADE_FRAMES + 1):
        frame = last[0] + step
        if frame >= stop_frame:
            break
        fade = max(0, step - RING_DIM_FRAMES)
        alpha = RING_DIM_ALPHA * (1 - fade / (RING_FADE_FRAMES + 1))
        x, y = last[1:] + velocity * step
        out.append([int(frame), float(x), float(y), round(alpha, 2)])
    return out


def run_entry(run: np.ndarray, failed: list[str], curve: np.ndarray | None = None) -> dict:
    """What the page keeps of one run (or, when shown, one trail part of it): frames, detections, gates and
    the smoothed curve [[frame, x, y], ...] the trail is drawn along."""
    entry = {"first": int(run[0, 0]), "last": int(run[-1, 0]), "detected": len(run), "curve_source": "track",
             "shown": not failed, "failed": failed, "reflection_note": None, "starts_at_bend": False}
    if curve is not None:
        entry["first"], entry["last"] = int(curve[0, 0]), int(curve[-1, 0])
        entry["curve"] = [[int(f), round(x, PIXEL_DIGITS), round(y, PIXEL_DIGITS)] for f, x, y in curve]
    return entry


def track_counts(runs: list[np.ndarray], entries: list[dict], dropped: int) -> dict:
    """Runs, shown runs, hidden runs per reason, dropped jumps and trail cuts, for the page's note."""
    hidden = [e for e in entries if not e["shown"]]
    reasons = sorted({reason for e in hidden for reason in e["failed"]})
    shown_runs = len(runs) - len(hidden)
    trail_parts_shown = sum(e["shown"] for e in entries)
    return {"mode": "track", "pieces": len(runs), "shown": shown_runs,
            "hidden_by_gate": {r: sum(r in e["failed"] for e in hidden) for r in reasons},
            "dropped_jumps": dropped, "trail_parts": trail_parts_shown,
            "bend_cuts": trail_parts_shown - shown_runs, "reflection_notes": 0}


def ring_rows(shown: list[tuple[np.ndarray, list[np.ndarray]]], contacts: list[int]) -> list[list[list[float]]]:
    """Each shown run's ring (ring_on_run, then ring_past_end up to the next logged contact or the next shown
    run's start), rounded for the page."""
    out = []
    for k, (part, paths) in enumerate(shown):
        next_start = shown[k + 1][0][0, 0] if k + 1 < len(shown) else np.inf
        stop = min([c for c in contacts if c > part[-1, 0]] + [next_start])
        ring = list(ring_on_run(paths, part).values()) + ring_past_end(paths[-1], stop)
        out.append([[int(f), round(float(x), PIXEL_DIGITS), round(float(y), PIXEL_DIGITS), a] for f, x, y, a in ring])
    return out


def track_ball(overlay: dict, rows: list[dict], court_frames=(), homographies=()) -> dict:
    """The "ball_clean" block of a clip's overlay.json in "track" mode: every run (hidden ones with why, shown
    ones as their trail parts), the ring per frame, the floor-bounce marks, the counts and the trail's style.

    overlay: the clip's overlay (ball, players); rows: its event rows
    (padel.viz.events_data); court_frames, homographies: the shot's ok court
    samples (source frames; image px -> court m), for the floor ellipses.
    """
    contacts = sorted(row["frame"] for row in rows if row["event"] in CONTACT_EVENTS)
    boxes = {entry["frame"]: [p["box"] for p in entry["players"]] for entry in overlay["players"]}
    runs, dropped = build_runs(detections(overlay["ball"]))
    entries, shown = [], []
    for run in runs:
        part = off_the_player(run, boxes, carries_on(run, shown[-1][0] if shown else None))
        failed = run_failures(run, part)
        if failed:
            entries.append(run_entry(run, failed))
            continue
        paths = trail_parts(part, contacts)
        entries += [run_entry(part, [], path) for path in paths]
        shown.append((part, paths))
    return {"mode": "track", "pieces": entries, "ring": merge_rings(ring_rows(shown, contacts)),
            "bounces": bounce_marks(rows, court_frames, homographies), "counts": track_counts(runs, entries, dropped),
            "trail_seconds": TRAIL_SECONDS, "trail_width_px": list(TRAIL_WIDTH_PX)}


def display_ball(overlay: dict, rows: list[dict], court_frames=(), homographies=()) -> dict:
    """The clip's "ball_clean" block in the drawing BALL_MODE picks: "track" (this module) or "strict"
    (padel.viz.ball_pieces.clean_ball, sessions G and H)."""
    if BALL_MODE == "track":
        return track_ball(overlay, rows, court_frames, homographies)
    return clean_ball(overlay, rows, court_frames, homographies)
