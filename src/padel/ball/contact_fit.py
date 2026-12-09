"""Joint fit of the two flights that meet at a contact: one shared contact point and a sub-frame contact time.

Before the contact time tau the ball follows the incoming flight, after it
the outgoing one; both pass through the same 3D point at tau. The point is
constrained by what was touched:
- floor: z = 0;
- a wall (near_back, far_back, left, right): the point lies on that wall's plane;
- net: the point lies on the net's plane (y = 10 m);
- free (racket or player): any point.
Each type is fitted to all frames of both segments; the type that explains
them best wins, after a penalty per extra parameter (BIC) and a small
bonus for the type C2's rules guessed. A plane contact must also make
physical sense: the ball arrives moving towards the surface and leaves
moving away from it.

Why it matters: one camera barely sees depth along a flight
(padel.ball.flight), but a bounce pins the ball to a known plane at a known
time, which fixes the depth of both flights around it.

Units: frames (source, float for tau), metres, m/s, pixels (1920x1080).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from padel.ball import flight as fl
from padel.court import walls

NET_Y_M, NET_TOP_MARGIN_M = 10.0, 0.10
NET_TOP_M = 0.92                 # FIP: 0.92 m at the posts, the highest point of the net
# (fixed axis, value) of each contact plane; walls from src/configs/court.yaml via padel.court.walls.
PLANES = {"floor": (2, 0.0), "net": (1, NET_Y_M),
          **{wall: (axis, value) for wall, (axis, value, _) in walls.WALL_PLANES.items()}}
# Inward normals: a ball arrives at a surface moving against its normal and leaves along it.
INWARD = {"floor": np.array([0.0, 0.0, 1.0]), "near_back": np.array([0.0, 1.0, 0.0]),
          "far_back": np.array([0.0, -1.0, 0.0]), "left": np.array([1.0, 0.0, 0.0]),
          "right": np.array([-1.0, 0.0, 0.0])}
# tau lies in the gap between the last detection before the candidate and the
# first after it (the candidate's own frame is left out: it may belong to
# either flight). Within the gap no detection changes sides, so the cost is
# smooth in tau. Bounding tau to +-3 frames around the candidate instead, with
# the candidate's detection in the fit, left 111 of 282 good dev and eval
# fits stuck on a whole frame (59 on the bound itself).
TAU_EDGE_FRAMES = 0.05           # keep tau just inside the gap, off the detections themselves
# A fitted tau on the edge of its gap says the detection beyond that edge
# belongs to the other flight (the candidate frame was a frame or two off).
# Then that detection is moved across and every type refitted, kept only if
# the best score improves, up to MAX_SPLIT_MOVES times. Before this, 135 of 295
# good fits ended on a gap edge.
MAX_SPLIT_MOVES = 3
EDGE_CLOSE_FRAMES = 0.1          # a tau this close to a gap edge counts as on it
MIN_SIDE_FRAMES = 3              # detected frames needed on each side of the contact
MIN_JOINT_FRAMES = 8             # and in total (the same bar as a good single flight)
JOINT_EVALS = 80                 # least-squares budget per contact type
# A racket can meet the ball from the floor up to a jumping smash: a 1.75 m
# player's racket centre reaches about 2.5 m standing and 2.9 m jumping, so
# 3.0 m is the most a ball is struck at.
MAX_HIT_HEIGHT_M = 3.0
# A racket or body contact lies within arm, racket and a step of the hitter's
# feet: 0.7 + 0.45 + 0.35 m, about 1.5 m horizontally. Without this check the
# free type won by default wherever the plane types failed their physics
# checks; on 10 dev disagreements with C2 checked by eye it was wrong about 6
# times (a "racket" 2.5 to 3.3 m up by the far glass with no player in reach).
HIT_REACH_M = 1.5
# Score = robust chi-square (cost in units of the 3 px loss scale) + ln(N) per
# parameter (BIC) - PRIOR_BONUS for the type C2's rules guessed. 2.0 is a
# likelihood ratio of e: a nudge that decides near-ties, not a verdict.
PRIOR_BONUS = 2.0
# Physics checks on a fitted contact (arrive towards the surface, leave away
# from it, leave no faster than it arrived) use the fitted velocities, and
# one camera sees velocity along its line of sight poorly (on synthetic
# bounces with 1.5 px noise the fitted speed towards the camera was off by
# up to half). So a check fails only when it is broken by more than this
# many standard deviations of the fit (from its covariance).
PHYSICS_SIGMAS = 2.0
# A racket meets the ball within arm plus racket reach of the hitter's body
# (about 1.2 m). A free contact near a player gets a soft prior: its court y
# within HIT_REACH_SIGMA_M of that player's foot y costs like one 3 px pixel
# residual per sigma. Without it a racket hit's depth is barely determined
# (3 m off on a synthetic hit). The x direction is seen well by the camera
# and needs no prior.
HIT_REACH_SIGMA_M = 0.75


@dataclass
class JointFit:
    """One contact type's joint fit."""

    kind: str                        # floor, near_back, far_back, left, right, net, free
    tau_frame: float
    point_m: np.ndarray              # (3,)
    v_in: np.ndarray                 # (3,) m/s at tau
    v_out: np.ndarray
    residuals_px: np.ndarray         # per observed frame, both sides in frame order
    covariance: np.ndarray           # of the parameters
    n_params: int
    cost: float                      # scipy's robust cost (px^2)
    valid: bool
    why_invalid: str = ""

    def score(self, prior_kind: str | None) -> float:
        """BIC-style score (lower is better): robust chi-square + ln(N) per parameter - the prior bonus."""
        n = 2 * len(self.residuals_px)
        bonus = PRIOR_BONUS if prior_kind == self.kind else 0.0
        return 2.0 * self.cost / fl.LOSS_SCALE_PX ** 2 + self.n_params * math.log(n) - bonus

    @property
    def inlier_rms_px(self) -> float:
        """RMS over frames explained within INLIER_PX (inf if none)."""
        inside = self.residuals_px[self.residuals_px <= fl.INLIER_PX]
        return float(np.sqrt(np.mean(inside ** 2))) if len(inside) else math.inf

    @property
    def inlier_share(self) -> float:
        """Share of frames explained within INLIER_PX."""
        return float((self.residuals_px <= fl.INLIER_PX).mean())

    @property
    def good(self) -> bool:
        """Physically valid and explaining the frames well (the same bars as a single flight)."""
        return self.valid and self.inlier_rms_px <= fl.GOOD_RMS_PX and self.inlier_share >= fl.GOOD_INLIER_SHARE

    def point_sigma_m(self) -> np.ndarray:
        """(3,) standard deviations of the contact point (0 along a plane's fixed axis)."""
        sigma = np.zeros(3)
        free_axes = free_axes_of(self.kind)
        diagonal = np.sqrt(np.clip(np.diag(self.covariance), 0.0, None))
        sigma[free_axes] = diagonal[1:1 + len(free_axes)]
        return sigma

    def point_covariance_xy(self) -> np.ndarray:
        """2x2 covariance of the contact point's (x, y) (for a landing point's in/out call)."""
        free_axes = free_axes_of(self.kind)
        full = np.zeros((3, 3))
        block = self.covariance[1:1 + len(free_axes), 1:1 + len(free_axes)]
        full[np.ix_(free_axes, free_axes)] = block
        return full[:2, :2]


def free_axes_of(kind: str) -> list[int]:
    """The coordinates of the contact point the fit is free to move (all three for a free point)."""
    return [0, 1, 2] if kind == "free" else [a for a in range(3) if a != PLANES[kind][0]]


def point_from(kind: str, free_values: np.ndarray) -> np.ndarray:
    """The 3D contact point from its free coordinates, with the plane's fixed one filled in."""
    point = np.zeros(3)
    if kind == "free":
        return np.asarray(free_values, dtype=float).copy()
    axis, value = PLANES[kind]
    point[free_axes_of(kind)] = free_values
    point[axis] = value
    return point


def unpack(kind: str, x: np.ndarray) -> tuple[float, np.ndarray, np.ndarray, np.ndarray]:
    """(tau in frames from the candidate, point, v_in, v_out) from a parameter vector."""
    k = len(free_axes_of(kind))
    return float(x[0]), point_from(kind, x[1:1 + k]), x[1 + k:4 + k], x[4 + k:7 + k]


def joint_residuals(kind: str, segment: fl.Segment, candidate_frame: int, hitter_foot=None):
    """Residual function over a batch of parameter vectors: (B, 2N) pixel differences.

    For a free contact with a hitter's foot point (x, y in m), one more
    residual: the hit point's distance from it in y, in units of
    HIT_REACH_SIGMA_M times the loss scale.
    """
    k = len(free_axes_of(kind))

    def residual_batch(batch: np.ndarray) -> np.ndarray:
        tau = batch[:, 0]
        points = np.zeros((len(batch), 3))
        if kind == "free":
            points = batch[:, 1:4]
        else:
            axis, value = PLANES[kind]
            points[:, free_axes_of(kind)] = batch[:, 1:1 + k]
            points[:, axis] = value
        incoming = np.hstack([points, batch[:, 1 + k:4 + k]])
        outgoing = np.hstack([points, batch[:, 4 + k:7 + k]])
        times = fl.bracket_times((segment.frames - candidate_frame) / segment.fps, segment.fps)
        tau_s = tau / segment.fps
        before = np.repeat(segment.frames < candidate_frame + tau[0], 2)
        positions = np.empty((len(batch), len(times), 3))
        if before.any():
            positions[:, before] = fl.trajectory(incoming, tau_s, times[before], split=np.inf)[..., :3]
        if (~before).any():
            positions[:, ~before] = fl.trajectory(outgoing, tau_s, times[~before], split=-np.inf)[..., :3]
        values = np.hstack([fl.path_residuals(segment.P, segment.pixels, positions),
                            fl.COURT_PENALTY_PX_PER_M * fl.outside_court_m(positions)])
        if kind == "free" and hitter_foot is not None:
            prior = (points[:, 1] - hitter_foot[1]) / HIT_REACH_SIGMA_M * fl.LOSS_SCALE_PX
            values = np.hstack([values, prior[:, None]])
        return values
    return residual_batch


def start_vector(kind: str, segment: fl.Segment, candidate_frame: int, point: np.ndarray,
                 split: int) -> np.ndarray | None:
    """Parameters at tau = 0 with a given contact point: each side's velocity by the drag-free linear solve.

    The first `split` frames of the segment are the incoming flight's.
    """
    velocities = []
    for side in (slice(0, split), slice(split, None)):
        part = fl.Segment(segment.frames[side], segment.pixels[side], segment.P[side], segment.fps)
        state = fl.linear_start(part, float(candidate_frame), fixed_position=point)
        if state is None:
            return None
        velocities.append(state[3:])
    return np.concatenate([[0.0], point[free_axes_of(kind)], velocities[0], velocities[1]])


def bounds_for(kind: str, tau_range: tuple[float, float]) -> tuple[np.ndarray, np.ndarray]:
    """Optimiser bounds: tau within tau_range (frames from the candidate), the point in the search box, loose speeds."""
    axes = free_axes_of(kind)
    low = [tau_range[0]] + [fl.SEARCH_BOX[a][0] for a in axes] + [-fl.SPEED_BOUND_MPS] * 6
    high = [tau_range[1]] + [fl.SEARCH_BOX[a][1] for a in axes] + [fl.SPEED_BOUND_MPS] * 6
    if kind == "free":
        low[3] = 0.0                     # a struck ball is above the floor
    return np.array(low), np.array(high)


def sigmas_broken(constraint, x: np.ndarray, covariance: np.ndarray, k: int) -> float:
    """By how many standard deviations the fit breaks constraint(v_in, v_out) <= 0 (negative when it holds).

    The standard deviation comes from the parameters' covariance through the
    constraint's numerical gradient over the six velocity components.
    """
    v = x[1 + k:7 + k].astype(float)
    value = constraint(v[:3], v[3:])
    gradient = np.zeros(6)
    for i in range(6):
        step = np.zeros(6)
        step[i] = 1e-4
        gradient[i] = (constraint((v + step)[:3], (v + step)[3:]) - value) / 1e-4
    sigma = math.sqrt(max(float(gradient @ covariance[1 + k:7 + k, 1 + k:7 + k] @ gradient), 1e-12))
    return value / sigma


def tangential(v: np.ndarray, normal: np.ndarray) -> float:
    """Speed (m/s) along a surface: the velocity without its normal part."""
    return float(np.linalg.norm(v - (v @ normal) * normal))


def physics_problem(kind: str, x: np.ndarray, covariance: np.ndarray, hitter_foot=None) -> str:
    """Why this contact is impossible for its type ("" if it is possible), from the parameter vector x.

    A passive surface (floor, glass, mesh, net) is approached and left on
    its own side, and gives no energy back: restitution at most 1 along the
    normal, and friction only slows the ball along the surface.
    """
    k = len(free_axes_of(kind))
    point = unpack(kind, x)[1]
    if kind in INWARD:
        n = INWARD[kind]
        checks = {"does not arrive at the surface": lambda a, b: float(a @ n),
                  "does not leave the surface": lambda a, b: float(-(b @ n)),
                  "leaves faster than it arrived": lambda a, b: float(b @ n + a @ n),
                  "speeds up along the surface": lambda a, b: tangential(b, n) - tangential(a, n)}
        for why, constraint in checks.items():
            if sigmas_broken(constraint, x, covariance, k) > PHYSICS_SIGMAS:
                return why
        if kind != "floor" and walls.panel_at(kind, point[walls.WALL_PLANES[kind][2]], point[2]) is None:
            return "off the wall"
        if kind == "floor" and fl.where_is(point[None]) != "court":
            return "bounce outside the court"
    if kind == "net":
        if not (0.0 <= point[0] <= fl.WIDTH_M and point[2] <= NET_TOP_M + NET_TOP_MARGIN_M):
            return "not on the net"
        speed_gain = lambda a, b: float(np.linalg.norm(b) - np.linalg.norm(a))
        if sigmas_broken(speed_gain, x, covariance, k) > PHYSICS_SIGMAS:
            return "leaves faster than it arrived"
    if kind == "free" and point[2] > MAX_HIT_HEIGHT_M:
        return "higher than a racket reaches"
    if kind == "free" and (hitter_foot is None or math.dist(point[:2], hitter_foot) > HIT_REACH_M):
        return "out of the hitter's reach"
    return ""


def tau_range_of(segment: fl.Segment, candidate_frame: int, split: int) -> tuple[float, float]:
    """(lowest, highest) tau in frames from the candidate: the gap between the last incoming detection
    (the split-th frame) and the first outgoing one."""
    return (segment.frames[split - 1] - candidate_frame + TAU_EDGE_FRAMES,
            segment.frames[split] - candidate_frame - TAU_EDGE_FRAMES)


def fit_type(kind: str, segment: fl.Segment, candidate_frame: int, starts: list[np.ndarray], split: int,
             hitter_foot=None) -> JointFit | None:
    """The best joint fit of one contact type over its start points; None if no start works.

    segment holds the detections of both flights, the first `split` of them incoming.
    """
    residual_batch = joint_residuals(kind, segment, candidate_frame, hitter_foot)
    bounds = bounds_for(kind, tau_range_of(segment, candidate_frame, split))
    best = None
    for point in starts:
        x0 = start_vector(kind, segment, candidate_frame, point, split)
        if x0 is None:
            continue
        result = fl.robust_fit(residual_batch, x0, bounds, JOINT_EVALS)
        if best is None or result.cost < best.cost:
            best = result
    if best is None:
        return None
    tau, point, v_in, v_out = unpack(kind, best.x)
    covariance = fl.covariance_of(best)
    problem = physics_problem(kind, best.x, covariance, hitter_foot) or \
        path_problem(kind, segment, candidate_frame, best.x)
    pixel_values = residual_batch(best.x[None])[0][:2 * len(segment.frames)]
    return JointFit(kind, candidate_frame + tau, point, v_in, v_out, fl.residual_norms(pixel_values), covariance,
                    len(best.x), float(best.cost), not problem, problem)


def path_problem(kind: str, segment: fl.Segment, candidate_frame: int, x: np.ndarray) -> str:
    """"" if both flights stay in the court box and under 40 m/s at the observed frames, else why not."""
    tau, point, v_in, v_out = unpack(kind, x)
    times = (segment.frames - candidate_frame) / segment.fps
    before = segment.frames < candidate_frame + tau
    states = []
    if before.any():
        states.append(fl.trajectory(np.hstack([point, v_in])[None], np.array([tau / segment.fps]),
                                    times[before], split=np.inf)[0])
    if (~before).any():
        states.append(fl.trajectory(np.hstack([point, v_out])[None], np.array([tau / segment.fps]),
                                    times[~before], split=-np.inf)[0])
    states = np.vstack(states + [np.hstack([point, v_in])[None], np.hstack([point, v_out])[None]])
    if fl.where_is(states[:, :3]) != "court":
        return "leaves the court"
    return "faster than 40 m/s" if fl.too_fast(states) else ""


def ray_point(origin: np.ndarray, direction: np.ndarray, axis: int, value: float) -> np.ndarray | None:
    """Where a ray meets the plane coordinate[axis] = value, or None if parallel or behind the origin."""
    if abs(direction[axis]) < 1e-12:
        return None
    distance = (value - origin[axis]) / direction[axis]
    return origin + distance * direction if distance > 0 else None


def kinds_and_starts(ray: tuple[np.ndarray, np.ndarray], hint_ys: list[float]) -> dict[str, list[np.ndarray]]:
    """The contact types worth fitting at a candidate, each with its start points on the ball's viewing ray.

    A plane type is tried where the ray meets that plane on the enclosure
    (on a wall panel, on the net, on the court floor). A free point is
    started where the ray meets the planes y = each hint (the nearby
    players' foot y: a racket hit happens beside the hitter).
    """
    origin, direction = ray
    found = {}
    for kind, (axis, value) in PLANES.items():
        point = ray_point(origin, direction, axis, value)
        if point is None or point[2] < -fl.COURT_MARGIN_M:
            continue
        if kind == "floor":
            ok = fl.where_is(point[None]) == "court"
        elif kind == "net":
            ok = 0.0 <= point[0] <= fl.WIDTH_M and point[2] <= NET_TOP_M + NET_TOP_MARGIN_M
        else:
            ok = walls.panel_at(kind, point[walls.WALL_PLANES[kind][2]], point[2]) is not None
        if ok:
            found[kind] = [point]
    free = [ray_point(origin, direction, 1, y) for y in hint_ys]
    free = [p for p in free if p is not None and 0.0 <= p[2] <= MAX_HIT_HEIGHT_M]
    if free:
        found["free"] = free
    return found


def choose(fits: list[JointFit], prior_kind: str | None) -> tuple[JointFit | None, dict[str, float]]:
    """(the best valid fit by score, each valid type's weight exp(-score / 2) normalised: an approximate posterior)."""
    valid = [f for f in fits if f.valid]
    if not valid:
        return None, {}
    scores = np.array([f.score(prior_kind) for f in valid])
    weights = np.exp(-(scores - scores.min()) / 2)
    weights /= weights.sum()
    best = valid[int(np.argmin(scores))]
    return best, {f.kind: round(float(w), 4) for f, w in zip(valid, weights)}


def fit_all_types(both: fl.Segment, candidate_frame: int, split: int, ray, hitter_foot,
                  prior_kind: str | None) -> tuple[JointFit | None, list[JointFit], dict[str, float]]:
    """Every plausible type fitted with the first `split` detections incoming: (best, all fits, weights)."""
    fits = []
    for kind, points in kinds_and_starts(ray, [] if hitter_foot is None else [hitter_foot[1]]).items():
        fit = fit_type(kind, both, candidate_frame, points, split, hitter_foot if kind == "free" else None)
        if fit is not None:
            fits.append(fit)
    best, weights = choose(fits, prior_kind)
    return best, fits, weights


def edge_of(fit: JointFit, both: fl.Segment, split: int) -> int:
    """-1 if the fitted time sits on the early edge of its gap, +1 on the late edge, 0 inside."""
    if fit.tau_frame - both.frames[split - 1] < TAU_EDGE_FRAMES + EDGE_CLOSE_FRAMES:
        return -1
    if both.frames[split] - fit.tau_frame < TAU_EDGE_FRAMES + EDGE_CLOSE_FRAMES:
        return 1
    return 0


def fit_contact(before: fl.Segment, after: fl.Segment, candidate_frame: int, ray, hitter_foot,
                prior_kind: str | None) -> tuple[JointFit | None, list[JointFit], dict[str, float]]:
    """Joint fits of every plausible contact type at one candidate: (best, all fits, type weights).

    before and after are the detected frames of the two segments that meet
    at the candidate; ray is the viewing ray through the ball at the
    candidate; hitter_foot the foot point (x, y in m) of the player nearest
    the ball in the image, if any; prior_kind the fit type C2's rules guessed (floor, a wall name, net,
    free) or None. (None, [], {}) when either side has too few frames.
    Where the fitted time ends on the edge of its gap, the split between the
    two flights moves by a detection (MAX_SPLIT_MOVES).
    """
    if len(before.frames) < MIN_SIDE_FRAMES or len(after.frames) < MIN_SIDE_FRAMES or \
            len(before.frames) + len(after.frames) < MIN_JOINT_FRAMES:
        return None, [], {}
    both = fl.Segment(np.concatenate([before.frames, after.frames]), np.vstack([before.pixels, after.pixels]),
                      np.concatenate([before.P, after.P]), before.fps)
    split = len(before.frames)
    result = fit_all_types(both, candidate_frame, split, ray, hitter_foot, prior_kind)
    for _ in range(MAX_SPLIT_MOVES):
        best = result[0]
        moved = split + (edge_of(best, both, split) if best is not None else 0)
        if moved == split or not MIN_SIDE_FRAMES <= moved <= len(both.frames) - MIN_SIDE_FRAMES:
            break
        trial = fit_all_types(both, candidate_frame, moved, ray, hitter_foot, prior_kind)
        if trial[0] is None or trial[0].score(prior_kind) >= best.score(prior_kind):
            break
        result, split = trial, moved
    return result
