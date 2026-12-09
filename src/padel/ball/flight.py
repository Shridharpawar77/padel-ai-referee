"""The ball's flight in 3D: physics, projection through the camera, and a robust fit to one stretch of track.

State: position (m) and velocity (m/s) in court axes (src/configs/court.yaml):
x across (0 to 10), y along (0 to 20), z up; the floor is z = 0.

Motion between two contacts is gravity plus quadratic air drag,
    a = g - k |v| v,   with k = rho Cd A / (2 m)   (1/m),
integrated with RK4 at steps of at most MAX_STEP_S. Spin (the Magnus force)
is left out: it bends a topspin or slice ball by tens of centimetres over a
long shot, which shows up as a worse fit, not as a wrong model choice.
LIMITATIONS.md says so.

A fit explains the ball's pixels in N frames of one segment with the 6
numbers of its start state, through each frame's camera (padel.court.camera_frames).
One camera sees depth only through how gravity and perspective shape the
path, so depth is weakly determined. The fit therefore starts from a cheap
drag-free fit, launched from a closed-form start and from several start
depths along the first frame's viewing ray, keeps the best, and only then
adds drag. The loss is soft L1 with a 3 px scale, so a stray detection
costs about linearly instead of quadratically.

Times are seconds from the fit's reference frame; frames are 0-based source
frames; pixels are 1920x1080 source pixels.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import least_squares

# ------------------------------------------------------------------ physics
GRAVITY_MPS2 = np.array([0.0, 0.0, -9.81])
# FIP Rules of Padel, the ball: diameter 6.35 to 6.77 cm, mass 56.0 to 59.4 g
# (SOURCES.md). The midpoints are used.
BALL_MASS_KG = (0.0560 + 0.0594) / 2
BALL_DIAMETER_M = (0.0635 + 0.0677) / 2
# Dry air at about 20 C at sea level: the Rotterdam arena is indoors, near sea level.
AIR_DENSITY_KGM3 = 1.20
# A felt ball. Cross and Lindsey (2014, Sports Engineering 17:89-96) measured
# 0.507 +- 0.024 on tennis balls in flight, independent of speed and spin;
# wind-tunnel values are higher. 0.55 (the brief's value) sits between. Every
# 10% of Cd moves a 20 m/s ball by about 4 cm over 0.5 s.
DRAG_COEFFICIENT = 0.55
DRAG_PER_M = AIR_DENSITY_KGM3 * DRAG_COEFFICIENT * math.pi * (BALL_DIAMETER_M / 2) ** 2 / (2 * BALL_MASS_KG)
# RK4 step: 2 steps per frame at 29.97 fps (each detection's quarter-frame
# window adds its own end points). The drag time scale is 1 / (k |v|), about
# 1.7 s at 30 m/s, so this step is about 100 times shorter; the test compares
# it with a 32 times finer step (under 1 mm over 1 s). 1/120 s gave the same
# fits at twice the cost (the integration is most of the stage's time).
MAX_STEP_S = 1.0 / 60.0

# ------------------------------------------------------------------ the fit
LOSS_SCALE_PX = 3.0          # soft L1 scale: about the ball's blur radius and the heatmap's 3.75 px cell
# The broadcast was interlaced: a fast ball often shows two copies, one per
# field, half a frame apart (LIMITATIONS.md, 2026-12-01; dev shot 30, frames
# 8573-8574), and the detector picks either. So a detection's time is only
# known within a window of half a frame, and a residual is the distance from
# the detection to the projected path within a quarter frame either side of
# its frame (a constant shift of the window is absorbed by the start state).
# Gravity's bend across the path is still measured in full; +-0.5 frame was
# tried and left the speed along the path almost free on synthetic flights.
TIME_TOLERANCE_FRAMES = 0.25
INLIER_PX = 6.0              # a frame whose residual is under twice the loss scale counts as explained
MAX_SPEED_MPS = 40.0         # brief: the fastest padel smash is about 35 m/s; 40 m/s leaves room for error
MAX_HEIGHT_M = 12.0          # brief: a lob in an indoor arena stays well below 12 m
COURT_MARGIN_M = 0.5         # a flight may pass this far outside the court lines (ball radius, blur, camera error)
WIDTH_M, LENGTH_M = 10.0, 20.0
# Where the fit may look: wide enough that a reflection's mirror flight,
# up to 10 m behind the far glass or 6 m beyond a side glass, can be fitted
# and recognised as behind the wall (padel.ball.reflections).
SEARCH_BOX = ((-6.0, 16.0), (-3.0, 32.0), (-1.0, 15.0))
SPEED_BOUND_MPS = 45.0       # per velocity component, a loose bound for the optimiser only
START_DEPTHS = 8             # start depths along the first frame's ray (the brief: several)
DRAG_FREE_EVALS = 200        # least-squares budget for each cheap drag-free fit
DRAG_EVALS = 60              # and for each drag refinement
FD_STEP = 1e-6               # relative step of the forward-difference Jacobian
# Weak segments keep C2's 2D answer: too short to see gravity bend the path,
# so straight in the image that depth is not determined, or with a position
# so uncertain (largest standard deviation from the covariance) that its 3D
# answers mean little.
MIN_GOOD_FRAMES = 8
STRAIGHT_MAX_PX = 3.0
MAX_POSITION_SIGMA_M = 1.0
# The court fit's penalty for a position outside the court box: 10 cm outside
# costs as much as a 3 px residual (one loss scale), so the fit leaves the
# court only when the pixels demand it, not to absorb noise.
COURT_PENALTY_PX_PER_M = 30.0
# A good fit: most frames explained, and those within about a ball radius.
GOOD_RMS_PX = 4.0
GOOD_INLIER_SHARE = 0.8


# ------------------------------------------------------------------ integration
def acceleration(velocity: np.ndarray) -> np.ndarray:
    """(B, 3) accelerations (m/s^2) for (B, 3) velocities (m/s): gravity plus quadratic drag."""
    speed = np.sqrt(np.einsum("bi,bi->b", velocity, velocity))[:, None]
    return GRAVITY_MPS2 - DRAG_PER_M * speed * velocity


def derivative(states: np.ndarray) -> np.ndarray:
    """d/dt of (B, 6) states [position, velocity]."""
    return np.concatenate([states[:, 3:], acceleration(states[:, 3:])], axis=1)


def rk4_step(states: np.ndarray, h: np.ndarray) -> np.ndarray:
    """One RK4 step of (B, 6) states over h seconds ((B, 1) array; negative goes back in time)."""
    k1 = derivative(states)
    k2 = derivative(states + 0.5 * h * k1)
    k3 = derivative(states + 0.5 * h * k2)
    k4 = derivative(states + h * k3)
    return states + h / 6.0 * (k1 + 2 * k2 + 2 * k3 + k4)


def integrate(states: np.ndarray, t_start: np.ndarray, times: np.ndarray) -> np.ndarray:
    """(B, N, 6) states at `times` (s, monotonic away from t_start), from (B, 6) states at t_start ((B,) s)."""
    out = np.empty((len(states), len(times), 6))
    t = np.asarray(t_start, dtype=float).copy()
    for i, target in enumerate(times):
        span = target - t
        steps = max(1, int(math.ceil(float(np.max(np.abs(span))) / MAX_STEP_S)))
        h = (span / steps)[:, None]
        for _ in range(steps):
            states = rk4_step(states, h)
        t = np.full(len(states), float(target))
        out[:, i] = states
    return out


def trajectory(states: np.ndarray, t_start: np.ndarray, times: np.ndarray, split: float | None = None) -> np.ndarray:
    """(B, N, 6) states at sorted `times` (s): forward from t_start for times >= split, backward for earlier ones.

    split defaults to the first member's t_start. Members whose own t_start
    differs slightly (a finite-difference step) use the same split.
    """
    t_start = np.broadcast_to(np.asarray(t_start, dtype=float), (len(states),))
    split = float(t_start[0]) if split is None else split
    times = np.asarray(times, dtype=float)
    later = times >= split
    out = np.empty((len(states), len(times), 6))
    if later.any():
        out[:, later] = integrate(states, t_start, times[later])
    if (~later).any():
        out[:, ~later] = integrate(states, t_start, times[~later][::-1])[:, ::-1]
    return out


def drag_free_positions(state: np.ndarray, times: np.ndarray) -> np.ndarray:
    """(N, 3) positions of a drag-free ball: p0 + v0 t + g t^2 / 2."""
    t = np.asarray(times, dtype=float)[:, None]
    return state[:3] + state[3:] * t + 0.5 * GRAVITY_MPS2 * t ** 2


# ------------------------------------------------------------------ camera
def project(P: np.ndarray, points: np.ndarray) -> np.ndarray:
    """Pixels (..., N, 2) of points (..., N, 3) (m), each through its own frame's P ((N, 3, 4))."""
    homogeneous = np.einsum("nij,...nj->...ni", P[:, :, :3], points) + P[:, :, 3]
    return homogeneous[..., :2] / homogeneous[..., 2:3]


def camera_centre(P: np.ndarray) -> np.ndarray:
    """The centre (m) of a 3x4 projection matrix: the point P maps to zero."""
    return -np.linalg.solve(P[:, :3], P[:, 3])


def viewing_ray(P: np.ndarray, pixel) -> tuple[np.ndarray, np.ndarray]:
    """(origin, unit direction) in court metres of the ray through a pixel."""
    direction = np.linalg.solve(P[:, :3], np.array([pixel[0], pixel[1], 1.0]))
    if np.linalg.det(P[:, :3]) < 0:          # P is only defined up to sign; point the ray forwards
        direction = -direction
    return camera_centre(P), direction / np.linalg.norm(direction)


# ------------------------------------------------------------------ results
@dataclass
class Segment:
    """The observed ball of one segment: frames, pixels and each frame's camera."""

    frames: np.ndarray       # (N,) int source frames, increasing
    pixels: np.ndarray       # (N, 2) px
    P: np.ndarray            # (N, 3, 4)
    fps: float

    def times(self, t0_frame: float) -> np.ndarray:
        """Seconds from t0_frame to each observed frame."""
        return (self.frames - t0_frame) / self.fps


@dataclass
class Flight:
    """A fitted flight: the state at t0_frame, how well it explains its frames, and its uncertainty."""

    t0_frame: float
    state: np.ndarray                    # (6,) position m, velocity m/s at t0_frame
    residuals_px: np.ndarray             # (N,) pixel distance per observed frame
    covariance: np.ndarray               # (6, 6) of the state, from the Jacobian
    where: str = "court"                 # "court", or the wall it lies behind
    weak: bool = False
    notes: list[str] = field(default_factory=list)

    @property
    def rms_px(self) -> float:
        """Root mean square of all frames' residuals (px)."""
        return float(np.sqrt(np.mean(self.residuals_px ** 2)))

    @property
    def inliers(self) -> int:
        """Frames explained within INLIER_PX."""
        return int((self.residuals_px <= INLIER_PX).sum())

    @property
    def inlier_rms_px(self) -> float:
        """RMS over the inlier frames only (px); inf when there are none."""
        inside = self.residuals_px[self.residuals_px <= INLIER_PX]
        return float(np.sqrt(np.mean(inside ** 2))) if len(inside) else math.inf

    @property
    def good(self) -> bool:
        """In the court, not weak, and explaining its frames well (the brief: use a flight only where it fits)."""
        share = self.inliers / max(len(self.residuals_px), 1)
        return self.where == "court" and not self.weak and self.inlier_rms_px <= GOOD_RMS_PX \
            and share >= GOOD_INLIER_SHARE

    def states_at(self, frames, fps: float) -> np.ndarray:
        """(N, 6) states at any frames (float allowed), integrating either way from t0_frame."""
        times = (np.asarray(frames, dtype=float) - self.t0_frame) / fps
        order = np.argsort(times)
        out = np.empty((len(times), 6))
        out[order] = trajectory(self.state[None], np.array([0.0]), times[order], split=0.0)[0]
        return out

    @property
    def position_sigma_max_m(self) -> float:
        """The start position's largest standard deviation (m): usually along the camera's line of sight."""
        return float(np.sqrt(max(np.linalg.eigvalsh(self.covariance[:3, :3]).max(), 0.0)))

    def summary(self) -> dict:
        """Numbers for the output JSON: state, fit quality, position and velocity sigmas."""
        sigma = np.sqrt(np.clip(np.diag(self.covariance), 0.0, None))
        return {"t0_frame": round(self.t0_frame, 3), "position_m": rounded(self.state[:3]),
                "velocity_mps": rounded(self.state[3:]), "speed_mps": round(float(np.linalg.norm(self.state[3:])), 2),
                "rms_px": round(self.rms_px, 2), "inlier_rms_px": round(min(self.inlier_rms_px, 1e6), 2),
                "inliers": self.inliers, "frames": len(self.residuals_px),
                "sigma_position_m": rounded(sigma[:3]), "sigma_velocity_mps": rounded(sigma[3:]),
                "sigma_position_max_m": round(self.position_sigma_max_m, 3),
                "where": self.where, "weak": self.weak, "good": self.good, "notes": self.notes}


def rounded(values, digits: int = 3) -> list[float]:
    """A list of rounded floats, for JSON."""
    return [round(float(v), digits) for v in values]


# ------------------------------------------------------------------ plausibility
def where_is(positions: np.ndarray) -> str:
    """"court" if every position is inside the court box (plus margin) and not too high; else the wall it is behind.

    A path that leaves the court box on no wall's side (below the floor or
    too high) is "outside".
    """
    x, y, z = positions[:, 0], positions[:, 1], positions[:, 2]
    beyond = {"left": x < -COURT_MARGIN_M, "right": x > WIDTH_M + COURT_MARGIN_M,
              "near_back": y < -COURT_MARGIN_M, "far_back": y > LENGTH_M + COURT_MARGIN_M}
    counts = {wall: int(mask.sum()) for wall, mask in beyond.items()}
    if max(counts.values()) > 0:
        return max(counts, key=counts.get)
    if (z < -COURT_MARGIN_M).any() or (z > MAX_HEIGHT_M).any():
        return "outside"
    return "court"


def too_fast(states: np.ndarray) -> bool:
    """Is the ball faster than MAX_SPEED_MPS anywhere along these (N, 6) states?"""
    return bool((np.linalg.norm(states[:, 3:], axis=1) > MAX_SPEED_MPS).any())


def is_straight(pixels: np.ndarray) -> bool:
    """Do the pixels lie within STRAIGHT_MAX_PX of one image line? Then gravity's bend was not seen."""
    centred = pixels - pixels.mean(axis=0)
    normal = np.linalg.svd(centred, full_matrices=False)[2][-1]       # the direction of least spread
    return bool(np.abs(centred @ normal).max() <= STRAIGHT_MAX_PX)


# ------------------------------------------------------------------ starts
def linear_start(segment: Segment, t0_frame: float, fixed_position: np.ndarray | None = None,
                 iterations: int = 3) -> np.ndarray | None:
    """Drag-free start state by linear least squares (the DLT trick), optionally with the position fixed.

    A drag-free ball is X(t) = p0 + v0 t + g t^2 / 2, and a pixel (u, v) of
    X under P satisfies (P_row0 - u P_row2) . (X, 1) = 0 and the same with
    v and row 1: linear in p0 and v0. Each row is reweighted by 1 / depth from
    the previous solution, so the algebraic error approaches pixels.
    """
    times = segment.times(t0_frame)
    weights = np.ones(len(times))
    state = None
    for _ in range(iterations):
        rows, rhs = [], []
        for P, (u, v), t, w in zip(segment.P, segment.pixels, times, weights):
            for coordinate, row_index in ((u, 0), (v, 1)):
                line = P[row_index] - coordinate * P[2]
                gravity_part = line[:3] @ (0.5 * GRAVITY_MPS2 * t ** 2)
                if fixed_position is None:
                    rows.append(w * np.concatenate([line[:3], t * line[:3]]))
                    rhs.append(-w * (line[3] + gravity_part))
                else:
                    rows.append(w * t * line[:3])
                    rhs.append(-w * (line[3] + gravity_part + line[:3] @ fixed_position))
        rows, rhs = np.array(rows), np.array(rhs)
        if not (np.isfinite(rows).all() and np.isfinite(rhs).all()):
            return None                      # a start with a depth near zero blew the weights up
        solution = np.linalg.lstsq(rows, rhs, rcond=None)[0]
        state = solution if fixed_position is None else np.concatenate([fixed_position, solution])
        depth = np.einsum("nj,nj->n", segment.P[:, 2, :3], drag_free_positions(state, times)) + segment.P[:, 2, 3]
        if (depth <= 0).any():
            return None
        weights = 1.0 / depth
    return state


def ray_depths(origin: np.ndarray, direction: np.ndarray, count: int = START_DEPTHS) -> np.ndarray:
    """count distances (m) along a ray, evenly spread over the part inside SEARCH_BOX (above the floor)."""
    low, high = 0.0, np.inf
    box = (SEARCH_BOX[0], SEARCH_BOX[1], (0.0, SEARCH_BOX[2][1]))
    for axis, (lo, hi) in enumerate(box):
        if abs(direction[axis]) < 1e-12:
            continue
        a, b = sorted(((lo - origin[axis]) / direction[axis], (hi - origin[axis]) / direction[axis]))
        low, high = max(low, a), min(high, b)
    if not np.isfinite(high) or high <= low:
        return np.array([])
    return np.linspace(low, high, count + 2)[1:-1]


def starts(segment: Segment, t0_frame: float) -> list[np.ndarray]:
    """Start states: the closed-form drag-free fit, then one per start depth along the first frame's ray."""
    found = [linear_start(segment, t0_frame)]
    origin, direction = viewing_ray(segment.P[0], segment.pixels[0])
    for depth in ray_depths(origin, direction):
        found.append(linear_start(segment, t0_frame, fixed_position=origin + depth * direction))
    return [s for s in found if s is not None]


# ------------------------------------------------------------------ fitting
def state_bounds() -> tuple[np.ndarray, np.ndarray]:
    """Optimiser bounds for a start state: SEARCH_BOX and SPEED_BOUND_MPS per component."""
    low = np.array([b[0] for b in SEARCH_BOX] + [-SPEED_BOUND_MPS] * 3)
    high = np.array([b[1] for b in SEARCH_BOX] + [SPEED_BOUND_MPS] * 3)
    return low, high


def inside_bounds(x: np.ndarray, low: np.ndarray, high: np.ndarray) -> np.ndarray:
    """x moved just inside [low, high] (the optimiser needs a strictly feasible start)."""
    span = high - low
    return np.clip(x, low + 1e-6 * span, high - 1e-6 * span)


def batched_jacobian(residual_batch, x: np.ndarray) -> np.ndarray:
    """Forward-difference Jacobian with all perturbed parameter vectors evaluated in one batch."""
    steps = FD_STEP * np.maximum(1.0, np.abs(x))
    batch = np.vstack([x, x + np.diag(steps)])
    values = residual_batch(batch)
    return ((values[1:] - values[0]) / steps[:, None]).T


def robust_fit(residual_batch, x0: np.ndarray, bounds, max_evals: int):
    """Soft-L1 least squares with the batched Jacobian; returns scipy's result.

    Overflow warnings are silenced: the optimiser sometimes tries a wild
    step whose huge residuals it then rejects; the accepted result is finite.
    """
    x0 = inside_bounds(x0, *bounds)
    with np.errstate(over="ignore", invalid="ignore"):
        return least_squares(lambda x: residual_batch(x[None])[0], x0,
                             jac=lambda x: batched_jacobian(residual_batch, x), bounds=bounds, loss="soft_l1",
                             f_scale=LOSS_SCALE_PX, method="trf", max_nfev=max_evals)


def covariance_of(result) -> np.ndarray:
    """State covariance s^2 (J^T J)^-1 at a least-squares solution.

    s^2 is the robust cost per degree of freedom (px^2), so stray frames the
    soft L1 loss discounts do not inflate it; J is scipy's loss-weighted Jacobian.
    """
    dof = max(len(result.fun) - len(result.x), 1)
    return 2.0 * float(result.cost) / dof * np.linalg.pinv(result.jac.T @ result.jac)


def bracket_times(times: np.ndarray, fps: float) -> np.ndarray:
    """(2N,) times: each time minus and plus TIME_TOLERANCE_FRAMES, interleaved (still in order)."""
    half = TIME_TOLERANCE_FRAMES / fps
    return np.column_stack([times - half, times + half]).ravel()


def path_residuals(P: np.ndarray, pixels: np.ndarray, bracket_positions: np.ndarray) -> np.ndarray:
    """(B, 2N) offsets from each detection to the nearest point of its projected path piece.

    bracket_positions: (B, 2N, 3) positions half a frame before and after
    each frame (bracket_times). The path piece is taken as the straight image
    segment between the two projections: over 1/30 s the curve is that straight.
    """
    B, N = len(bracket_positions), len(pixels)
    ends = project(np.repeat(P, 2, axis=0), bracket_positions).reshape(B, N, 2, 2)
    a, b = ends[:, :, 0], ends[:, :, 1]
    ab = b - a
    s = np.clip(np.einsum("bni,bni->bn", pixels - a, ab) / np.maximum(np.einsum("bni,bni->bn", ab, ab), 1e-9), 0, 1)
    return (a + s[..., None] * ab - pixels).reshape(B, -1)


def outside_court_m(positions: np.ndarray) -> np.ndarray:
    """(..., N) distance (m) of each position outside the court box (court plus margin, floor to MAX_HEIGHT_M)."""
    x, y, z = positions[..., 0], positions[..., 1], positions[..., 2]
    dx = np.maximum(np.maximum(-COURT_MARGIN_M - x, x - WIDTH_M - COURT_MARGIN_M), 0.0)
    dy = np.maximum(np.maximum(-COURT_MARGIN_M - y, y - LENGTH_M - COURT_MARGIN_M), 0.0)
    dz = np.maximum(np.maximum(-z, z - MAX_HEIGHT_M), 0.0)
    return np.sqrt(dx ** 2 + dy ** 2 + dz ** 2)


def single_residuals(segment: Segment, t0_frame: float, drag: bool, in_court: bool):
    """Residual function over a batch of start states: (B, 2N) pixel offsets (path_residuals), plus,
    when in_court, one penalty per position for leaving the court box (COURT_PENALTY_PX_PER_M)."""
    times = bracket_times(segment.times(t0_frame), segment.fps)

    def residual_batch(states: np.ndarray) -> np.ndarray:
        if drag:
            positions = integrate(states, np.zeros(len(states)), times)[..., :3]
        else:
            t = times[None, :, None]
            positions = states[:, None, :3] + states[:, None, 3:] * t + 0.5 * GRAVITY_MPS2 * t ** 2
        values = path_residuals(segment.P, segment.pixels, positions)
        if in_court:
            values = np.hstack([values, COURT_PENALTY_PX_PER_M * outside_court_m(positions)])
        return values
    return residual_batch


def residual_norms(values: np.ndarray) -> np.ndarray:
    """Per-frame pixel distances from a flat (2N,) residual vector."""
    return np.linalg.norm(values.reshape(-1, 2), axis=1)


def make_flight(segment: Segment, t0_frame: float, result, residual_batch) -> Flight:
    """A Flight from a least-squares result: residuals, covariance, where it lies, and the weak flag."""
    states = integrate(result.x[None], np.zeros(1), segment.times(t0_frame))[0]
    pixel_values = residual_batch(result.x[None])[0][:2 * len(segment.frames)]
    flight = Flight(t0_frame, result.x.copy(), residual_norms(pixel_values), covariance_of(result))
    flight.where = where_is(states[:, :3])
    if too_fast(states):
        flight.where = "outside"
        flight.notes.append("faster than 40 m/s")
    short, straight = len(segment.frames) < MIN_GOOD_FRAMES, is_straight(segment.pixels)
    vague = flight.position_sigma_max_m > MAX_POSITION_SIGMA_M
    flight.weak = short or straight or vague
    flight.notes += [note for note, flag in (("short", short), ("nearly straight in the image", straight),
                                             ("depth not determined", vague)) if flag]
    return flight


def best_fit(segment: Segment, t0_frame: float, in_court: bool) -> Flight | None:
    """Drag-free fits from every start, then a drag refinement of the cheapest; None without a start."""
    bounds = state_bounds()
    drag_free = single_residuals(segment, t0_frame, drag=False, in_court=in_court)
    results = [robust_fit(drag_free, x0, bounds, DRAG_FREE_EVALS) for x0 in starts(segment, t0_frame)]
    if not results:
        return None
    x0 = min(results, key=lambda r: r.cost).x
    with_drag = single_residuals(segment, t0_frame, drag=True, in_court=in_court)
    return make_flight(segment, t0_frame, robust_fit(with_drag, x0, bounds, DRAG_EVALS), with_drag)


def fit_flight(segment: Segment) -> tuple[Flight | None, Flight | None]:
    """(the flight fitted inside the court, the flight fitted anywhere) for one segment.

    Both start from the same starts. The court fit pays COURT_PENALTY_PX_PER_M
    for leaving the court box, so among flights that explain the pixels about
    equally (one camera sees depth poorly) it takes one inside the court; it
    is None if even so it ends up outside. The free fit may lie behind a
    wall: if it explains the pixels clearly better there, the segment is a
    reflection (padel.ball.flight_shot).
    """
    t0_frame = float(segment.frames[0])
    court = best_fit(segment, t0_frame, in_court=True)
    anywhere = best_fit(segment, t0_frame, in_court=False)
    if court is not None and court.where != "court":
        court = None
    return court, anywhere
