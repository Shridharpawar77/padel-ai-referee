"""Version 2 preview (session I): a rally's ball path solved as one physics problem. Not used by the pipeline.

Today's flight stage (padel.ball.flight) fits each stretch of track on its own. One camera fixes depth along its
line of sight only to about 0.8 m, so such a fit can slide under the net or behind the glass and still match the
pixels (the side view hides those flights). Here the ball's path is one chain of flights under gravity and drag
(the same model, padel.ball.flight.integrate, and the same quarter-frame time tolerance for the interlaced
broadcast), joined at knots: the rally's asserted contacts, plus sharp turns in the track where a contact was
missed. Every flight of every chain is fitted at once to the 2D detections through each frame's camera, with a
soft-L1 loss (padel.ball.flight.LOSS_SCALE_PX), and the physics a padel ball obeys as stiff penalties:
- each flight ends where the next one starts (inside a chain);
- a floor knot lies on the floor (the ball's centre one radius up), a wall knot on its wall's plane;
- a flight crosses the net's plane above the tape plus the ball's radius, unless it ends at a net knot;
- the ball stays inside the enclosure: a radius inside the walls and above the floor.

Unknowns: each flight's start state, position (m) and velocity (m/s), at its first knot. Court metres: x across
(0 to 10), y along (0 at the near end), z up. Frames are clip frames; pixels are 1920x1080 source pixels.
ASSUMPTION: no spin (as padel.ball.flight) and no contact the knots miss inside a chain; a missed one shows as a
flight that cannot meet its pixels (a high RMS), not as a wrong path that looks right.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.optimize import least_squares
from scipy.sparse import lil_matrix

from padel.ball.flight import GRAVITY_MPS2, LOSS_SCALE_PX, TIME_TOLERANCE_FRAMES, path_residuals, project, trajectory
from padel.viz.side_view import BALL_RADIUS_M, net_height_at

PENALTY_PX_PER_M = 1000.0       # a 1 cm violation costs as much as a 10 px miss (about 3 loss scales): stiff
# The integration grid's step: the detections' time tolerance (a quarter frame either side, for the interlaced
# broadcast), so each bracket end falls on the grid.
STEPS_PER_FRAME = round(1 / TIME_TOLERANCE_FRAMES)
WIDTH_M, LENGTH_M, NET_Y_M = 10.0, 20.0, 10.0
WALL_PLANES = {"near_back": (1, BALL_RADIUS_M), "far_back": (1, LENGTH_M - BALL_RADIUS_M),
               "left": (0, BALL_RADIUS_M), "right": (0, WIDTH_M - BALL_RADIUS_M)}   # axis, value of the centre
INIT_HIT_HEIGHT_M = 1.0         # a free knot starts on the plane z = 1 m (about a racket's height) before the fit
POSITION_BOUNDS = ((-6.0, 16.0), (-3.0, 32.0), (-1.0, 15.0))   # as padel.ball.flight.SEARCH_BOX
SPEED_BOUND_MPS = 45.0          # per velocity component, a loose bound for the optimiser only
MAX_EVALS = 400                 # least-squares budget (function evaluations)
# A missed contact: a flight that explains fewer than this share of its detections within INLIER_PX (both
# padel.ball.flight's bars for a good fit) cannot be one flight; a free knot goes in at its worst detection.
INLIER_PX = 6.0
MIN_INLIER_SHARE = 0.8
# An inserted knot leaves at least this many frames on each side: a flight needs some frames to show gravity
# bending its path. At 3 (session I's first try) knots chased stray detections 3 frames apart on dev shot 32 and
# flights shrank to a median of 5 frames, bending to fit almost anything.
MIN_SPLIT_FRAMES = 6
SNAP_FRAMES = 3                 # an inserted knot moves to a logged contact candidate this close, if there is one
MAX_INSERTED_KNOTS = 15         # per chain: beyond this a chain is reported as not explained
# Session L's soft anchor: a knot one sigma from its anchor point costs as much as a detection two loss scales
# (6 px) off its path. Weak against a flight's detections, so it mostly sets what they leave open: the depth
# along the camera's line of sight, and the path where the ball was not seen.
ANCHOR_PX_PER_SIGMA = 2 * LOSS_SCALE_PX


@dataclass(frozen=True)
class Knot:
    """Where one flight of the chain ends and the next starts: a clip frame and what the ball meets there
    ("floor", "near_back", "far_back", "left", "right", "net", or "free": a racket, a player or an unknown turn)."""

    frame: int
    kind: str


@dataclass
class Observations:
    """The rally's detected ball: (N,) clip frames, (N, 2) pixels and each frame's (N, 3, 4) camera."""

    frames: np.ndarray
    pixels: np.ndarray
    P: np.ndarray
    fps: float


@dataclass
class Flight:
    """One flight of a chain: its knots, the detections it explains (indices into Observations) and, after the
    fit, its start state and one position per frame from its first knot to its last."""

    start: Knot
    end: Knot
    seen: np.ndarray
    continues: bool                 # the next flight of the same chain starts at `end`
    state: np.ndarray | None = None
    positions: np.ndarray | None = None


def make_flights(chains: list[list[Knot]], obs: Observations) -> list[Flight]:
    """The flights of every chain (consecutive knots), each with the detections from its start frame up to, not
    including, its end frame (the chain's last flight includes its end frame)."""
    flights = []
    for chain in chains:
        for k, (a, b) in enumerate(zip(chain, chain[1:])):
            last = k == len(chain) - 2
            inside = (obs.frames >= a.frame) & ((obs.frames <= b.frame) if last else (obs.frames < b.frame))
            flights.append(Flight(a, b, np.flatnonzero(inside), continues=not last))
    return flights


def grid_positions(states: np.ndarray, frames: int, fps: float) -> np.ndarray:
    """(B, STEPS_PER_FRAME * frames + 3, 3) positions (m) of B flights from their start states, on a grid of
    quarter frames from a quarter frame before the start to a quarter frame after `frames` frames: grid index
    j is time (j - 1) / STEPS_PER_FRAME frames. All flights integrate together (padel.ball.flight.trajectory;
    a quarter frame, 1/120 s, is finer than its 1/60 s step)."""
    times = (np.arange(STEPS_PER_FRAME * frames + 3) - 1) / (STEPS_PER_FRAME * fps)
    return trajectory(states, np.zeros(len(states)), times, split=0.0)[:, :, :3]


def flight_views(flight: Flight, grid: np.ndarray, obs: Observations) -> tuple[np.ndarray, np.ndarray]:
    """A flight's positions (m) at the quarter-frame brackets of its detections (2N, 3; as
    padel.ball.flight.bracket_times orders them), and at every frame from its first knot to its last (F, 3),
    picked from its grid (grid_positions)."""
    offsets = obs.frames[flight.seen] - flight.start.frame
    brackets = np.column_stack([STEPS_PER_FRAME * offsets, STEPS_PER_FRAME * offsets + 2]).ravel()
    frames = STEPS_PER_FRAME * np.arange(flight.end.frame - flight.start.frame + 1) + 1
    return grid[brackets], grid[frames]


def flight_path(flight: Flight, state: np.ndarray, obs: Observations) -> tuple[np.ndarray, np.ndarray]:
    """flight_views for one flight's start state."""
    grid = grid_positions(state[None], flight.end.frame - flight.start.frame, obs.fps)[0]
    return flight_views(flight, grid, obs)


def knot_miss_m(kind: str, point: np.ndarray) -> float:
    """How far (m) a ball's centre is from where its knot puts it: the floor (one radius up), its wall's plane;
    0 for a free or net knot."""
    if kind == "floor":
        return float(point[2] - BALL_RADIUS_M)
    if kind in WALL_PLANES:
        axis, value = WALL_PLANES[kind]
        return float(point[axis] - value)
    return 0.0


def net_miss_m(frames_m: np.ndarray, end_kind: str) -> float:
    """How far (m) below the tape plus the ball's radius a path crosses the net's plane (the worst crossing);
    0 if it clears it, never crosses, or ends at a net knot."""
    if end_kind == "net":
        return 0.0
    worst = 0.0
    for a, b in zip(frames_m, frames_m[1:]):
        if (a[1] - NET_Y_M) * (b[1] - NET_Y_M) <= 0 and a[1] != b[1]:
            s = (NET_Y_M - a[1]) / (b[1] - a[1])
            x, z = a[0] + s * (b[0] - a[0]), a[2] + s * (b[2] - a[2])
            worst = max(worst, net_height_at(x) + BALL_RADIUS_M - z)
    return worst


def outside_m(frames_m: np.ndarray) -> np.ndarray:
    """(F,) distance (m) of each position outside the enclosure's inside: a radius inside the walls, a radius up."""
    x, y, z = frames_m[:, 0], frames_m[:, 1], frames_m[:, 2]
    r = BALL_RADIUS_M
    dx = np.maximum(np.maximum(r - x, x - (WIDTH_M - r)), 0.0)
    dy = np.maximum(np.maximum(r - y, y - (LENGTH_M - r)), 0.0)
    dz = np.maximum(r - z, 0.0)
    return np.sqrt(dx ** 2 + dy ** 2 + dz ** 2)


def flight_residuals(flight: Flight, grid: np.ndarray, obs: Observations) -> tuple[np.ndarray, np.ndarray]:
    """One flight's residuals (px) from its grid (grid_positions): its detections' offsets from the projected
    path, then the penalties (its two knots, the net, the enclosure); and its last position (m), for the
    continuity with the next flight."""
    brackets, frames_m = flight_views(flight, grid, obs)
    data = path_residuals(obs.P[flight.seen], obs.pixels[flight.seen], brackets[None])[0]
    penalties = [knot_miss_m(flight.start.kind, frames_m[0]), knot_miss_m(flight.end.kind, frames_m[-1]),
                 net_miss_m(frames_m, flight.end.kind)]
    return np.concatenate([data, PENALTY_PX_PER_M * np.array(penalties),
                           PENALTY_PX_PER_M * outside_m(frames_m)]), frames_m[-1]


def anchored(flights: list[Flight], anchors: dict | None) -> list[tuple[int, bool, np.ndarray, float]]:
    """Session L: the soft anchors that apply, as (flight index, at its end, point m, sigma m): a knot frame in
    anchors pulls the start of the flight leaving it, or the end of a chain's last flight. None or {}: none."""
    out = []
    for i, flight in enumerate(flights):
        if anchors and flight.start.frame in anchors:
            out.append((i, False, *anchors[flight.start.frame]))
        if anchors and not flight.continues and flight.end.frame in anchors:
            out.append((i, True, *anchors[flight.end.frame]))
    return out


def residual_function(flights: list[Flight], obs: Observations, anchors: dict | None = None):
    """The whole problem's residual vector as a function of every flight's start state (flat, 6 per flight):
    each flight's residuals, then 3 continuity residuals per flight that continues into the next, then (session
    L, only with anchors) 3 per soft anchor: the knot's miss of its anchor point in sigmas, ANCHOR_PX_PER_SIGMA
    px each. With no anchors the vector is exactly session I's."""
    longest = max(f.end.frame - f.start.frame for f in flights)
    pulls = anchored(flights, anchors)

    def residuals(x: np.ndarray) -> np.ndarray:
        states = x.reshape(-1, 6)
        grids = grid_positions(states, longest, obs.fps)
        parts, ends = [], []
        for flight, grid in zip(flights, grids):
            values, end = flight_residuals(flight, grid, obs)
            parts.append(values)
            ends.append(end)
        for i, flight in enumerate(flights):
            if flight.continues:
                parts.append(PENALTY_PX_PER_M * (ends[i] - states[i + 1, :3]))
        for i, at_end, point, sigma in pulls:
            knot = ends[i] if at_end else states[i, :3]
            parts.append(ANCHOR_PX_PER_SIGMA * (knot - point) / sigma)
        return np.concatenate(parts)
    return residuals


def jacobian_sparsity(flights: list[Flight], obs: Observations, anchors: dict | None = None):
    """Which unknowns each residual depends on: a flight's own rows on its 6 numbers; a continuity row on its
    flight's and the next one's (so the finite differences perturb many flights at once); an anchor's rows on
    its flight's."""
    sizes = [2 * len(f.seen) + 3 + (f.end.frame - f.start.frame + 1) for f in flights]
    n_continuity = 3 * sum(f.continues for f in flights)
    pulls = anchored(flights, anchors)
    pattern = lil_matrix((sum(sizes) + n_continuity + 3 * len(pulls), 6 * len(flights)), dtype=int)
    row = 0
    for i, size in enumerate(sizes):
        pattern[row:row + size, 6 * i:6 * i + 6] = 1
        row += size
    for i, flight in enumerate(flights):
        if flight.continues:
            pattern[row:row + 3, 6 * i:6 * i + 12] = 1
            row += 3
    for i, _at_end, _point, _sigma in pulls:
        pattern[row:row + 3, 6 * i:6 * i + 6] = 1
        row += 3
    return pattern


def ray_to_plane(P: np.ndarray, pixel: np.ndarray, axis: int, value: float) -> np.ndarray | None:
    """Where the viewing ray through a pixel meets the plane `axis` = value (m), or None if it does not in front."""
    M, p4 = P[:, :3], P[:, 3]
    centre = -np.linalg.solve(M, p4)
    direction = np.linalg.solve(M, np.array([pixel[0], pixel[1], 1.0]))
    if np.linalg.det(M) < 0:
        direction = -direction
    if abs(direction[axis]) < 1e-9:
        return None
    s = (value - centre[axis]) / direction[axis]
    return centre + s * direction if s > 0 else None


def initial_knot_point(knot: Knot, obs: Observations) -> np.ndarray:
    """A start guess (m) for a knot: the nearest detection's viewing ray meeting its surface (the floor, its
    wall) or, for a free or net knot, the plane z = INIT_HIT_HEIGHT_M; the court's centre if that fails."""
    i = int(np.argmin(np.abs(obs.frames - knot.frame)))
    axis, value = (2, BALL_RADIUS_M) if knot.kind == "floor" else WALL_PLANES.get(knot.kind, (2, INIT_HIT_HEIGHT_M))
    point = ray_to_plane(obs.P[i], obs.pixels[i], axis, value)
    inside = point is not None and -2 <= point[0] <= WIDTH_M + 2 and -2 <= point[1] <= LENGTH_M + 2
    return point if inside else np.array([WIDTH_M / 2, NET_Y_M, INIT_HIT_HEIGHT_M])


def initial_states(flights: list[Flight], obs: Observations, guesses: dict | None = None) -> np.ndarray:
    """(flights, 6) start states: each knot's guess (guesses: {frame: point m}, else initial_knot_point), and the
    drag-free launch from one knot to the next in the flight's time (v = dp / T - g T / 2)."""
    guesses = guesses or {}
    states = []
    for flight in flights:
        p0, p1 = (np.asarray(guesses[k.frame], dtype=float) if k.frame in guesses else initial_knot_point(k, obs)
                  for k in (flight.start, flight.end))
        duration = (flight.end.frame - flight.start.frame) / obs.fps
        states.append(np.concatenate([p0, (p1 - p0) / duration - 0.5 * GRAVITY_MPS2 * duration]))
    return np.array(states)


def bounds_for(n_flights: int) -> tuple[np.ndarray, np.ndarray]:
    """Loose box bounds for the optimiser, per flight: POSITION_BOUNDS and +-SPEED_BOUND_MPS."""
    low = np.array([b[0] for b in POSITION_BOUNDS] + [-SPEED_BOUND_MPS] * 3)
    high = np.array([b[1] for b in POSITION_BOUNDS] + [SPEED_BOUND_MPS] * 3)
    return np.tile(low, n_flights), np.tile(high, n_flights)


def solve(chains: list[list[Knot]], obs: Observations, guesses: dict | None = None,
          max_evals: int = MAX_EVALS, states0: np.ndarray | None = None,
          anchors: dict | None = None) -> tuple[list[Flight], dict]:
    """Fit every flight of every chain at once, from states0 if given, else initial_states (guesses: {knot
    frame: point m}). anchors (session L): {knot frame: (point m, sigma m)}, soft pulls on those knots; None
    is session I's problem unchanged. Returns the flights (state and per-frame positions filled in) and a
    summary: the reprojection RMS (px) and inlier share over the detections the chains cover, the worst
    penalty violation (m), and the optimiser's status."""
    flights = make_flights(chains, obs)
    low, high = bounds_for(len(flights))
    start = initial_states(flights, obs, guesses) if states0 is None else states0
    x0 = np.clip(start.ravel(), low + 1e-6, high - 1e-6)
    result = least_squares(residual_function(flights, obs, anchors), x0,
                           jac_sparsity=jacobian_sparsity(flights, obs, anchors),
                           bounds=(low, high), loss="soft_l1", f_scale=LOSS_SCALE_PX, x_scale="jac",
                           max_nfev=max_evals, method="trf")
    for flight, state in zip(flights, result.x.reshape(-1, 6)):
        flight.state = state
        flight.positions = flight_path(flight, state, obs)[1]
    return flights, summary(flights, obs, result)


def detection_misses(flights: list[Flight], obs: Observations) -> np.ndarray:
    """Each covered detection's distance (px) to its flight's projected path (quarter-frame tolerance)."""
    misses = []
    for flight in flights:
        brackets = flight_path(flight, flight.state, obs)[0]
        offsets = path_residuals(obs.P[flight.seen], obs.pixels[flight.seen], brackets[None])[0]
        misses.append(np.linalg.norm(offsets.reshape(-1, 2), axis=1))
    return np.concatenate(misses) if misses else np.zeros(0)


def summary(flights: list[Flight], obs: Observations, result) -> dict:
    """The fit's reprojection RMS and inlier share (within 6 px, padel.ball.flight.INLIER_PX), its worst
    violation of a knot, the net or the enclosure (m), and the optimiser's own status."""
    misses = detection_misses(flights, obs)
    worst = max(max(abs(knot_miss_m(f.start.kind, f.positions[0])), abs(knot_miss_m(f.end.kind, f.positions[-1])),
                    net_miss_m(f.positions, f.end.kind), float(outside_m(f.positions).max())) for f in flights)
    return {"flights": len(flights), "detections": int(len(misses)),
            "rms_px": round(float(np.sqrt(np.mean(misses ** 2))), 2) if len(misses) else None,
            "inlier_share": round(float(np.mean(misses <= INLIER_PX)), 3) if len(misses) else None,
            "worst_violation_m": round(float(worst), 3), "evaluations": int(result.nfev),
            "status": int(result.status), "message": str(result.message)}


def project_positions(P: np.ndarray, points: np.ndarray) -> np.ndarray:
    """(N, 2) pixels of (N, 3) points (m), each through its own (N, 3, 4) camera (padel.ball.flight.project)."""
    return project(P, points)


def flight_misses(flight: Flight, obs: Observations) -> np.ndarray:
    """(N,) distance (px) of each of a fitted flight's detections to its projected path (quarter-frame tolerance)."""
    brackets = flight_path(flight, flight.state, obs)[0]
    offsets = path_residuals(obs.P[flight.seen], obs.pixels[flight.seen], brackets[None])[0]
    return np.linalg.norm(offsets.reshape(-1, 2), axis=1)


def knot_to_insert(flights: list[Flight], obs: Observations, candidates: list[int] = ()) -> int | None:
    """The frame of a missed contact, or None: in the flight explaining the smallest share of its detections,
    if under MIN_INLIER_SHARE, its worst-explained detection at least MIN_SPLIT_FRAMES from both ends, moved to
    the nearest logged contact candidate within SNAP_FRAMES that keeps that distance (the pipeline's own frame)."""
    worst_share, frame, holder = MIN_INLIER_SHARE, None, None
    for flight in flights:
        misses = flight_misses(flight, obs)
        frames = obs.frames[flight.seen]
        allowed = (frames - flight.start.frame >= MIN_SPLIT_FRAMES) & (flight.end.frame - frames >= MIN_SPLIT_FRAMES)
        share = float(np.mean(misses <= INLIER_PX)) if len(misses) else 1.0
        if share < worst_share and allowed.any():
            worst_share, frame, holder = share, int(frames[allowed][np.argmax(misses[allowed])]), flight
    if frame is None:
        return None
    near = [c for c in candidates if abs(c - frame) <= SNAP_FRAMES
            and c - holder.start.frame >= MIN_SPLIT_FRAMES and holder.end.frame - c >= MIN_SPLIT_FRAMES]
    return min(near, key=lambda c: abs(c - frame)) if near else frame


def state_at(state: np.ndarray, frames: int, fps: float) -> np.ndarray:
    """A flight's state (position m, velocity m/s) `frames` frames after its start state."""
    return trajectory(state[None], np.zeros(1), np.array([frames / fps]), split=0.0)[0, 0]


def split_states(flights: list[Flight], frame: int, obs: Observations) -> np.ndarray:
    """Warm start after a knot is inserted at `frame`: every flight keeps its state, and the flight holding the
    frame is followed by a new one starting from its own state there."""
    states = []
    for flight in flights:
        states.append(flight.state)
        if flight.start.frame < frame < flight.end.frame:
            states.append(state_at(flight.state, frame - flight.start.frame, obs.fps))
    return np.array(states)


def solve_chain(chain: list[Knot], obs: Observations, guesses: dict | None = None, max_evals: int = MAX_EVALS,
                candidates: list[int] = (), anchors: dict | None = None) -> tuple[list[Flight], dict, list[int]]:
    """One chain solved (solve), then re-solved with a free knot inserted at each missed contact
    (knot_to_insert, snapped to a logged candidate frame where one is close), warm-started, up to
    MAX_INSERTED_KNOTS times. anchors: as solve (session L; None: session I's chain fit). Returns the flights,
    the last summary and the inserted frames."""
    flights, info = solve([chain], obs, guesses, max_evals, anchors=anchors)
    inserted = []
    while len(inserted) < MAX_INSERTED_KNOTS:
        frame = knot_to_insert(flights, obs, candidates)
        if frame is None:
            break
        states0 = split_states(flights, frame, obs)
        chain = sorted(chain + [Knot(frame, "free")], key=lambda k: k.frame)
        inserted.append(frame)
        flights, info = solve([chain], obs, max_evals=max_evals, states0=states0, anchors=anchors)
    return flights, info, inserted
