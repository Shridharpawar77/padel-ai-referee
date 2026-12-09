"""One shot's ball in 3D: flights between contacts, reflections removed, joint fits at contacts, gaps filled.

Two passes over the shot (src/scripts/fit_flights.py):
1. On C2's ball track: cut it at C2's contact candidates (padel.events.contacts),
   fit a flight to each segment (padel.ball.flight) and a joint fit at each
   contact (padel.ball.contact_fit). Mirror every good flight in the glass
   walls (padel.ball.reflections): candidates on a mirror image are
   reflections, and so are the detections of a segment that only fits behind
   a glass wall.
2. Remove those candidates, re-run C2's Viterbi (padel.ball.track), and fit
   again. Then fill the track's gaps with the projected flight (source
   "flight") where a flight that fits well covers them; C2's straight-line
   fill ("interpolated") stays everywhere else.

A flight-based answer is used only where its fit is good; the output says
which answer each frame and contact uses.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from padel.ball import contact_fit as cf
from padel.ball import flight as fl
from padel.ball import gap_fill
from padel.ball import reflections as rf
from padel.ball import track as tr
from padel.events.contacts import find_candidates
from padel.events.flight_contacts import hitter
from padel.events.shot_contacts import describe
from padel.io.derived import nearest_sample

MIN_FIT_FRAMES = 5           # brief: fit a flight only to segments with at least 5 detected frames
# A gap this long (0.33 s) inside a segment may hide a contact (a bounce while
# the ball is lost), so the segment is cut there as well.
MAX_GAP_IN_SEGMENT = 10
MAX_FLIGHT_FILL_FRAMES = 10  # fill gaps up to this long from a flight (segments never hold longer ones)
# A joint fit's type is used only when its weight (an approximate posterior,
# padel.ball.contact_fit.choose) is at least this: otherwise two surfaces
# explain the frames about equally (often floor against near back glass).
TYPE_SURE_WEIGHT = 0.8
# A segment is a reflection flight when its best fit lies behind a glass wall
# and fits clearly better there: the best in-court fit's inlier RMS is at
# least this many times worse (or there is none).
BEHIND_WALL_RMS_RATIO = 1.5
# Mirror test of a behind-wall flight: at least half its frames must map back
# to a glass panel the camera can see the ball in.
BEHIND_WALL_GLASS_SHARE = 0.5
# A segment that one flight cannot explain (fewer than GOOD_INLIER_SHARE of its
# frames within INLIER_PX) usually hides a contact the candidate finder missed,
# typically a hit while the ball was lost. It is split where two drag-free
# flights explain it best, if each side keeps MIN_SPLIT_SIDE_FRAMES, up to
# MAX_SPLIT_DEPTH times; the new cut is a contact "found by the flight".
MIN_SPLIT_SIDE_FRAMES = 4
MAX_SPLIT_DEPTH = 3
NEAR_PLAYER_BOX_HEIGHTS = 1.0
# A fitted racket or body contact also needs a confident wrist of a player,
# lifted into 3D (padel.events.flight_contacts), within this distance of the
# fitted point: the ball meets the racket 0.2 to 0.5 m from the wrist, and the
# lift adds up to about 0.5 m (the arm reaches forward or back of the feet).
# After the reach rule, balls 2.2 to 2.8 m up by the far glass were still
# typed racket on dev shots 12, 25, 72 and 79 with the players' rackets far
# below the ball. Where wrists are missing (often on far players) the type
# falls to the next valid one, or to C2's rules.
WRIST_REACH_M = 1.0
# How far past its last frame an incoming flight is extended to see which
# surface it meets first (floor or near back glass): half a second.
FIRST_SURFACE_FRAMES = 15  # a player within one box height of the ball pixel is a possible hitter
FIT_TYPE_OF_RULE = {"floor": "floor", "racket": "free", "player": "free", "net": "net"}
FLIGHT = "flight"


@dataclass
class ShotData:
    """Everything one shot's flight fits read: track, candidates, cameras per frame, players, court samples."""

    shot_id: int
    start_frame: int
    end_frame: int
    track: dict                       # padel.io.ball_tracks.read_track format
    candidates: dict                  # {frame: [(x, y, score), ...]}
    P: dict                           # {frame: 3x4 projection matrix}
    players: dict                     # {frame: [player, ...]}
    court: tuple                      # (frames, homographies)
    cameras: tuple                    # (frames, cameras)
    fps: float
    step_limit_px: float
    fill_peaks: dict | None = None    # version 1.4 only: TrackNetV3's raw peaks (padel.ball.gap_fill)


@dataclass
class SegmentFit:
    """One segment: its detected frames between two cuts, and its flights."""

    start_cut: int | None
    end_cut: int | None
    segment: fl.Segment
    court: fl.Flight | None = None
    anywhere: fl.Flight | None = None
    path: fl.Flight | None = None     # the flight used for this segment (see segment_path)
    path_source: str | None = None


@dataclass
class ContactFit:
    """One contact candidate with its C2 description and its joint fit."""

    frame: int
    described: dict
    prior_kind: str | None
    hitter_foot: tuple[float, float] | None
    best: cf.JointFit | None = None
    fits: list = field(default_factory=list)
    weights: dict = field(default_factory=dict)
    first_surface: str | None = None          # where the incoming flight, extended, meets a surface first
    decided_by: str = "score"                 # "score", or "first_surface" for a floor / near-glass tie

    @property
    def weight(self) -> float:
        """The chosen type's weight (0 without a fit)."""
        return self.weights.get(self.best.kind, 0.0) if self.best else 0.0

    @property
    def good(self) -> bool:
        """The joint fit explains the frames well and its type is clear (by score, or by the first surface)."""
        sure = self.weight >= TYPE_SURE_WEIGHT or self.decided_by == "first_surface"
        return bool(self.best and self.best.good and sure)

    @property
    def pixels_good(self) -> bool:
        """The joint fit explains the frames well (its type may be unclear): enough to draw the image path."""
        return bool(self.best and self.best.good)


@dataclass
class PassResult:
    """One pass over a track: cuts, segments with flights, contacts with joint fits."""

    track: dict
    cuts: list[int]
    segments: list[SegmentFit]
    contacts: dict[int, ContactFit]


# ------------------------------------------------------------------ segments
def detected_mask(track: dict) -> np.ndarray:
    """Frames with a real detection (visible and not filled in)."""
    return ~np.isnan(track["xy"][:, 0]) & ~track["interpolated"]


def cut_segments(track: dict, cuts: list[int], P: dict, fps: float) -> list[SegmentFit]:
    """Detected frames with a camera, split at every cut frame (excluded) and at gaps over MAX_GAP_IN_SEGMENT."""
    keep = detected_mask(track) & np.array([int(f) in P for f in track["frame"]])
    cut_set, segments, current, start_cut = set(cuts), [], [], None
    previous_frame = None
    for frame, xy, ok in zip(track["frame"], track["xy"], keep):
        frame = int(frame)
        long_gap = previous_frame is not None and frame - previous_frame > MAX_GAP_IN_SEGMENT
        if frame in cut_set or (ok and long_gap):
            segments.append((start_cut, frame if frame in cut_set else None, current))
            current, start_cut = [], (frame if frame in cut_set else None)
            previous_frame = None
            if frame in cut_set:
                continue
        if ok:
            current.append((frame, xy))
            previous_frame = frame
    segments.append((start_cut, None, current))
    return [SegmentFit(a, b, make_segment(points, P, fps)) for a, b, points in segments if points]


def make_segment(points: list[tuple[int, np.ndarray]], P: dict, fps: float) -> fl.Segment:
    """A flight.Segment from (frame, pixel) pairs."""
    frames = np.array([f for f, _ in points], dtype=int)
    return fl.Segment(frames, np.array([xy for _, xy in points], dtype=float), np.stack([P[f] for f in frames]), fps)


def fit_segments(segments: list[SegmentFit]) -> None:
    """Fit a flight (in the court, and anywhere) to every segment with at least MIN_FIT_FRAMES frames."""
    for s in segments:
        if len(s.segment.frames) >= MIN_FIT_FRAMES and s.anywhere is None:
            s.court, s.anywhere = fl.fit_flight(s.segment)


def explained(s: SegmentFit) -> bool:
    """Does one flight explain the segment's pixels (whatever its depth)?"""
    f = s.court or s.anywhere
    if f is None:
        return False
    return f.inliers >= fl.GOOD_INLIER_SHARE * len(f.residuals_px) and f.inlier_rms_px <= fl.GOOD_RMS_PX


def part(segment: fl.Segment, lo: int, hi: int) -> fl.Segment:
    """Frames lo..hi-1 of a segment."""
    return fl.Segment(segment.frames[lo:hi], segment.pixels[lo:hi], segment.P[lo:hi], segment.fps)


def quick_cost(segment: fl.Segment) -> float:
    """Robust cost of one drag-free court fit (cheap; for choosing a split): from the start that explains
    the pixels best as it stands (padel.ball.flight.starts), optimised once."""
    t0 = float(segment.frames[0])
    residual = fl.single_residuals(segment, t0, drag=False, in_court=True)
    candidates = fl.starts(segment, t0)
    if not candidates:
        return math.inf
    x0 = min(candidates, key=lambda x: float(np.sum(np.abs(residual(x[None])[0]))))
    return float(fl.robust_fit(residual, x0, fl.state_bounds(), fl.DRAG_FREE_EVALS).cost)


def split_at(s: SegmentFit, b: int) -> tuple[SegmentFit, SegmentFit, int]:
    """The two halves of a segment split before its b-th frame, and the new cut frame.

    The cut is the first missing frame if the split falls in a gap (where the
    contact hid), else the b-th frame itself, which then leaves the right half
    (a cut frame belongs to the joint fit, as for C2's candidates).
    """
    frames = s.segment.frames
    gap = frames[b] - frames[b - 1] >= 2
    cut = int(frames[b - 1] + 1) if gap else int(frames[b])
    left = SegmentFit(s.start_cut, cut, part(s.segment, 0, b))
    right = SegmentFit(cut, s.end_cut, part(s.segment, b if gap else b + 1, len(frames)))
    return left, right, cut


def best_split(s: SegmentFit) -> int | None:
    """The split point b whose two drag-free fits cost least together, or None if the segment is too short."""
    n = len(s.segment.frames)
    options = range(MIN_SPLIT_SIDE_FRAMES, n - MIN_SPLIT_SIDE_FRAMES)
    costs = {b: quick_cost(part(s.segment, 0, b)) + quick_cost(part(s.segment, b, n)) for b in options}
    return min(costs, key=costs.get) if costs else None


def split_unexplained(segments: list[SegmentFit], depth: int = 0) -> tuple[list[SegmentFit], list[dict]]:
    """Segments with every unexplained one split (recursively), and the new cuts as candidate dicts."""
    result, found = [], []
    for s in segments:
        b = None if (explained(s) or depth >= MAX_SPLIT_DEPTH) else best_split(s)
        if b is None:
            result.append(s)
            continue
        left, right, cut = split_at(s, b)
        halves = [h for h in (left, right) if len(h.segment.frames)]
        fit_segments(halves)
        more, more_found = split_unexplained(halves, depth + 1)
        ball_px = s.segment.pixels[b - 1:b + 1].mean(axis=0)
        result += more
        found += [{"frame": cut, "ball_px": fl.rounded(ball_px, 1), "type": "other", "found_by": "flight"}] + more_found
    return result, found


# ------------------------------------------------------------------ contacts
def prior_kind_of(described: dict) -> str | None:
    """The joint-fit type C2's rules guessed: a wall's name for glass and mesh, else floor, free or net."""
    if described["type"] in ("glass", "mesh"):
        return described.get("wall")
    return FIT_TYPE_OF_RULE.get(described["type"])


def hitter_foot_of(ball_px, players: list[dict]) -> tuple[float, float] | None:
    """Foot point (x, y in m) of the player whose box is nearest the ball pixel, within NEAR_PLAYER_BOX_HEIGHTS."""
    best = None
    for player in players:
        if player.get("foot_m") is None:
            continue
        x1, y1, x2, y2 = player["box"]
        gap = math.hypot(max(x1 - ball_px[0], 0.0, ball_px[0] - x2), max(y1 - ball_px[1], 0.0, ball_px[1] - y2))
        reach = gap / max(y2 - y1, 1.0)
        if reach <= NEAR_PLAYER_BOX_HEIGHTS and (best is None or reach < best[0]):
            best = (reach, (float(player["foot_m"][0]), float(player["foot_m"][1])))
    return None if best is None else best[1]


def describe_candidates(track: dict, data: ShotData) -> list[dict]:
    """C2's contact candidates on this track, with C2's features and rule types (untrained p)."""
    described = []
    for candidate in find_candidates(track):
        H = nearest_sample(candidate["frame"], *data.court)
        if H is None:
            continue
        camera = nearest_sample(candidate["frame"], *data.cameras)
        described.append(describe(candidate, H, camera, data.players.get(candidate["frame"], []), None))
    return described


def joint_fit_contacts(segments: list[SegmentFit], described: list[dict], track: dict, data: ShotData) -> dict:
    """{cut frame: ContactFit} with a joint fit wherever two segments meet at the cut."""
    ending = {s.end_cut: s for s in segments if s.end_cut is not None}
    starting = {s.start_cut: s for s in segments if s.start_cut is not None}
    contacts = {}
    for c in described:
        frame = c["frame"]
        result = ContactFit(frame, c, prior_kind_of(c), hitter_foot_of(c["ball_px"], data.players.get(frame, [])))
        if frame in ending and frame in starting and frame in data.P:
            before, after = ending[frame].segment, starting[frame].segment
            ray = fl.viewing_ray(data.P[frame], c["ball_px"])
            result.best, result.fits, result.weights = cf.fit_contact(before, after, frame, ray, result.hitter_foot,
                                                                      result.prior_kind)
            require_wrist(result, data)
            incoming = ending[frame].court
            if incoming is not None and not incoming.weak:
                result.first_surface = first_surface(incoming, int(before.frames[-1]), data.fps)
            break_floor_glass_tie(result)
        contacts[frame] = result
    return contacts


def require_wrist(contact: ContactFit, data: ShotData) -> None:
    """Refuse a free (racket or body) fit with no confident wrist within WRIST_REACH_M; choose again without it."""
    free = next((f for f in contact.fits if f.kind == "free" and f.valid), None)
    if free is None:
        return
    frame = int(round(free.tau_frame))
    camera = nearest_sample(frame, *data.cameras)
    _, distance, how = hitter(free.point_m, data.players.get(frame, []), camera)
    if how == "wrist" and distance is not None and distance <= WRIST_REACH_M:
        return
    free.valid, free.why_invalid = False, "no wrist near the hit"
    contact.best, contact.weights = cf.choose(contact.fits, contact.prior_kind)


def first_surface(incoming: fl.Flight, last_frame: int, fps: float) -> str | None:
    """The surface the incoming flight, extended past its last frame, meets first: "floor", a wall's name,
    or None if it meets none within FIRST_SURFACE_FRAMES."""
    frames = last_frame + np.arange(1, FIRST_SURFACE_FRAMES + 1)
    positions = incoming.states_at(frames, fps)[:, :3]
    for x, y, z in positions:
        crossed = {"floor": z <= 0.0, "near_back": y <= 0.0, "far_back": y >= fl.LENGTH_M,
                   "left": x <= 0.0, "right": x >= fl.WIDTH_M}
        hit = [surface for surface, yes in crossed.items() if yes]
        if hit:
            return hit[0] if len(hit) == 1 else None          # two at once: a corner, no answer
    return None


def break_floor_glass_tie(contact: ContactFit) -> None:
    """Floor or near back glass, when the joint fits cannot tell (brief: by the plane the flight meets first).

    Only when both types fit validly, neither reaches TYPE_SURE_WEIGHT, and
    the incoming flight (fitted alone, depth determined) meets one of them first.
    """
    tied = {"floor", "near_back"} <= set(contact.weights) and contact.weight < TYPE_SURE_WEIGHT
    if not tied or contact.first_surface not in ("floor", "near_back"):
        return
    contact.best = next(f for f in contact.fits if f.kind == contact.first_surface and f.valid)
    contact.decided_by = "first_surface"


def contact_flight(contact: ContactFit, outgoing: bool) -> fl.Flight:
    """The incoming or outgoing flight of a joint fit, as a Flight starting at the contact time."""
    best = contact.best
    velocity = best.v_out if outgoing else best.v_in
    residuals = best.residuals_px
    return fl.Flight(best.tau_frame, np.concatenate([best.point_m, velocity]), residuals, np.zeros((6, 6)))


def segment_path(s: SegmentFit, contacts: dict) -> tuple[fl.Flight | None, str | None]:
    """The flight used for a segment: the joint fit at its start, else at its end, else its own fit, if good.

    Joint fits come first: a contact on a plane fixes the depth that a single
    segment barely shows (padel.ball.flight).
    """
    start, end = contacts.get(s.start_cut), contacts.get(s.end_cut)
    if start is not None and start.pixels_good:
        return contact_flight(start, outgoing=True), "joint_start"
    if end is not None and end.pixels_good:
        return contact_flight(end, outgoing=False), "joint_end"
    if s.court is not None and s.court.good:
        return s.court, "single"
    return None, None


def run_pass(track: dict, data: ShotData) -> PassResult:
    """Cut, fit segments, joint-fit contacts, and pick each segment's path."""
    described = describe_candidates(track, data)
    segments = cut_segments(track, [c["frame"] for c in described], data.P, data.fps)
    fit_segments(segments)
    segments, found = split_unexplained(segments)
    described = sorted(described + found, key=lambda c: c["frame"])
    cuts = [c["frame"] for c in described]
    contacts = joint_fit_contacts(segments, described, track, data)
    for s in segments:
        s.path, s.path_source = segment_path(s, contacts)
    return PassResult(track, cuts, segments, contacts)


# ------------------------------------------------------------------ reflections
def path_span(s: SegmentFit) -> np.ndarray:
    """Frames a segment's path covers: from its start cut (or first detection) to its end cut (or last)."""
    first = s.start_cut if s.start_cut is not None else int(s.segment.frames[0])
    last = s.end_cut if s.end_cut is not None else int(s.segment.frames[-1])
    return np.arange(first, last + 1)


def path_reflections(result: PassResult, data: ShotData) -> list[dict]:
    """Candidates on the mirror image of a good path, over every frame the path covers (with a camera).

    Only paths whose 3D position is trusted are mirrored: a single fit that
    is good, or a joint fit that is good with a clear type.
    """
    found = []
    for index, s in enumerate(result.segments):
        if s.path is None or not trusted_3d(s, result.contacts):
            continue
        frames = np.array([f for f in path_span(s) if int(f) in data.P])
        if len(frames) == 0:
            continue
        path = s.path.states_at(frames, data.fps)[:, :3]
        P = np.stack([data.P[int(f)] for f in frames])
        for r in rf.reflections_of(frames, path, P, data.candidates):
            found.append({**r, "segment": index, "found_by": "mirror"})
    return found


def trusted_3d(s: SegmentFit, contacts: dict) -> bool:
    """Is the segment's path good enough to trust in 3D (not only in the image)?"""
    if s.path_source == "joint_start":
        return contacts[s.start_cut].good
    if s.path_source == "joint_end":
        return contacts[s.end_cut].good
    return s.path_source == "single"


def behind_wall_flights(result: PassResult, data: ShotData) -> list[dict]:
    """Segments whose flight only fits behind a glass wall: each of their detections is a reflection."""
    found = []
    for index, s in enumerate(result.segments):
        a, c = s.anywhere, s.court
        if a is None or a.where not in rf.WALL_NORMALS or a.weak or a.inlier_rms_px > fl.GOOD_RMS_PX:
            continue
        if c is not None and c.inlier_rms_px < BEHIND_WALL_RMS_RATIO * a.inlier_rms_px:
            continue
        real = rf.mirror(a.states_at(s.segment.frames, data.fps)[:, :3], a.where)
        seen = [hit is not None for hit in rf.mirror_pixels(real, s.segment.P, a.where)]
        if np.mean(seen) < BEHIND_WALL_GLASS_SHARE:
            continue
        for frame, (x, y) in zip(s.segment.frames, s.segment.pixels):
            found.append({"frame": int(frame), "x": float(x), "y": float(y), "wall": a.where, "segment": index,
                          "found_by": "behind_wall_flight"})
    return found


def without(candidates: dict, rejected: list[dict]) -> dict:
    """The candidates with every rejected (frame, x, y) removed."""
    drop = {(r["frame"], round(r["x"], 2), round(r["y"], 2)) for r in rejected}
    return {frame: [c for c in peaks if (frame, round(c[0], 2), round(c[1], 2)) not in drop]
            for frame, peaks in candidates.items()}


def rows_to_track(rows: list[dict]) -> dict:
    """padel.io.ball_tracks.read_track's arrays from track rows (padel.ball.track.build_track)."""
    visible = [bool(r["visible"]) for r in rows]
    return {"frame": np.array([r["frame"] for r in rows], dtype=int),
            "xy": np.array([[r["x"], r["y"]] if v else [np.nan, np.nan] for r, v in zip(rows, visible)], dtype=float),
            "score": np.array([r["score"] if r["score"] is not None else np.nan for r in rows], dtype=float),
            "interpolated": np.array([r["source"] == tr.INTERPOLATED for r in rows], dtype=bool),
            "source": np.array([r["source"] for r in rows], dtype=object)}


# ------------------------------------------------------------------ gap filling
def fill_pixel(frame: int, result: PassResult, data: ShotData) -> np.ndarray | None:
    """The projected flight at an undetected frame, from the joint fit around a contact or a segment's path."""
    if frame not in data.P:
        return None
    for s_before, s_after in zip(result.segments, result.segments[1:]):
        c = result.contacts.get(s_before.end_cut)
        if s_before.end_cut is not None and s_before.end_cut == s_after.start_cut and c is not None and \
                c.pixels_good and s_before.segment.frames[-1] < frame < s_after.segment.frames[0]:
            flight = contact_flight(c, outgoing=frame >= c.best.tau_frame)
            return fl.project(data.P[frame][None], flight.states_at([frame], data.fps)[:, :3])[0]
    for s in result.segments:
        if s.path is not None and s.segment.frames[0] < frame < s.segment.frames[-1]:
            return fl.project(data.P[frame][None], s.path.states_at([frame], data.fps)[:, :3])[0]
    return None


def flight_filled_rows(rows: list[dict], result: PassResult, data: ShotData) -> list[dict]:
    """Track rows with gaps of up to MAX_FLIGHT_FILL_FRAMES between detections filled from a good flight.

    Version 1.4's filled points (padel.ball.gap_fill.FILLED) are detections too, so a flight never replaces one."""
    detected = np.array([r["source"] in (tr.DETECTED, gap_fill.FILLED) for r in rows])
    out = [dict(r) for r in rows]
    for start, end in tr.runs(~detected):
        if start == 0 or end == len(rows) or end - start > MAX_FLIGHT_FILL_FRAMES:
            continue
        for i in range(start, end):
            pixel = fill_pixel(rows[i]["frame"], result, data)
            if pixel is not None and 0 <= pixel[0] < 1920 and 0 <= pixel[1] < 1080:
                out[i].update(visible=1, x=round(float(pixel[0]), 2), y=round(float(pixel[1]), 2), score=None,
                              source=FLIGHT)
    return out
