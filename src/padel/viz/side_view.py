"""The side view's physics checks and inferred arcs (session G). Display only.

E's side view draws C3's good flights as they were fitted. One camera fixes
depth along its line of sight only to about 0.8 m, so a fit can slide a
flight down under the net or back behind the near glass. Here every drawn
flight is checked against what a padel ball can do, and the page hides the
ones that fail (a switch shows them, grey, with the check they failed):

- it clears the net (tape height plus the ball's radius) wherever it crosses
  the net's plane, unless the next contact is a net contact;
- it stays in the court (inside the walls, above the floor, below the wall
  tops at the walls), unless a player stands outside the court then (padel
  allows play from outside through the doors);
- it starts within 2 frames of a pipeline contact, or at the shot's start
  (session H: with SHOW_MIDAIR_STARTS, a flight failing only this one is
  drawn, marked as picked up mid-air, not hidden);
- its peak speed is at most 45 m/s (about 160 km/h), and it stays under the
  flight fit's own 12 m ceiling.

Between two consecutive contacts with no drawn flight between them (the track
was lost), an "inferred" arc joins the two contacts under gravity and drag
(padel.ball.flight's model), drawn only if it passes the same checks. Nothing
here refits a measured flight: that is version 2, and it needs its own test.

All frames are clip frames; all positions court metres (x across, y along, z up).
The thresholds are session G's brief's starting values, not published numbers.
"""

from __future__ import annotations

import numpy as np

from padel.ball.flight import MAX_HEIGHT_M, integrate
from padel.court.model import load_court
from padel.court.walls import panels
from padel.events.serve_calls import lifted_height   # the frozen pipeline's own lift onto a player's plane

BALL_RADIUS_M = 0.033          # a padel ball is 6.35 to 6.77 cm across (FIP)
WALL_REACH_M = 0.1             # a point this close to a wall's plane is "at the wall"
# "Above the floor" allows this much below it: a flight fitted from a floor bounce starts at z = -0.01 m on dev
# clip 80, and an arc ending on the floor misses it by a millimetre; one camera's height error is tens of cm.
# Changed from 0 after looking at dev clip 80 (docs/decisions.md, session G).
FLOOR_TOLERANCE_M = 0.05
START_CONTACT_FRAMES = 2       # a flight must start this close to a contact (or the shot's start)
# Session H: a flight that starts away from every contact but passes every other check is drawn, marked with a
# hollow circle where the tracker picked the ball up. Such starts are C3's own segment cuts at candidates the
# rally log later dropped (session G), not balls coming from outside the court. Off: G's view, which hides them.
SHOW_MIDAIR_STARTS = True
MIDAIR_CHECK = "starts away from a contact"
MAX_SPEED_MPS = 45.0           # about 160 km/h: above the fastest padel smashes
DEPTH_BAND_M = 0.8             # C3: one camera fixes depth along its line of sight to about 0.8 m (E's band)
HIT_HEIGHT_M = 1.0             # a hit's height when pose gives no wrist
HIT_HEIGHT_RANGE_M = (0.3, 2.5)
MIN_KEYPOINT_SCORE = 0.3       # the pipeline's bar for a wrist keypoint (padel.events.serve_calls)
COCO_WRISTS = (9, 10)          # COCO keypoint indices of the left and right wrists
# An inferred arc joins only contacts the pipeline asserts: P(real) at least 0.5, the headline scores' bar.
# Joining every logged candidate drew dashed loops up to 6 m high between far-half candidates a few cm apart on
# the first try (eval shot 18), and most far-half candidates are false (error analysis). Session G's choice.
MIN_ANCHOR_P = 0.5
MIN_INFERRED_FRAMES = 3        # an inferred arc spans at least this many frames...
MAX_INFERRED_FRAMES = 90       # ...and at most 3 s: no padel flight between two contacts lasts longer
SHOOTING_STEPS = 12            # corrections of the launch velocity so the arc meets its second contact
GRAVITY_MPS2 = np.array([0.0, 0.0, -9.81])
HIT_SURFACES = ("racket", "player")
WALL_SURFACES = ("glass", "mesh")


def net_height_at(x_m: float) -> float:
    """The net tape's height (m) at x: 0.92 m at the posts sagging to 0.88 m at the centre (as walls.py)."""
    court = load_court()
    half = court["width_m"] / 2
    net = court["net"]
    return net["centre_height_m"] + (net["post_height_m"] - net["centre_height_m"]) * ((x_m - half) / half) ** 2


def wall_top_at(wall: str, along_m: float) -> float:
    """The top (m) of a wall at a point along it: the highest panel there (glass and mesh), 0 if none."""
    tops = [p.height[1] for p in panels() if p.wall == wall and p.along[0] <= along_m <= p.along[1]]
    return max(tops, default=0.0)


def net_crossings(points: np.ndarray) -> list[tuple[int, float, float]]:
    """[(index before the crossing, x m, z m)] where a path crosses the net's plane y = net_y."""
    net_y = load_court()["net_y_m"]
    out = []
    for i in range(len(points) - 1):
        a, b = points[i], points[i + 1]
        # <= 0: a point exactly on the plane is a crossing too (a path running along the plane is not)
        if (a[1] - net_y) * (b[1] - net_y) <= 0 and a[1] != b[1]:
            s = (net_y - a[1]) / (b[1] - a[1])
            out.append((i, float(a[0] + s * (b[0] - a[0])), float(a[2] + s * (b[2] - a[2]))))
    return out


def under_net(points: np.ndarray, first_frame: int, next_surface) -> bool:
    """Does the path cross the net's plane lower than the tape plus the ball's radius, with the next contact
    after that crossing not a net contact? next_surface(frame) -> surface of the next contact, or None."""
    for i, x, z in net_crossings(points):
        if z < net_height_at(x) + BALL_RADIUS_M and next_surface(first_frame + i) != "net":
            return True
    return False


def outside_court(points: np.ndarray) -> str | None:
    """Why a path leaves the court ("behind the near wall", ...), "starts ..." if its first point does; None."""
    court = load_court()
    width, length = court["width_m"], court["length_m"]
    for k, (x, y, z) in enumerate(points):
        where = ("behind the near wall" if y < 0 else "behind the far wall" if y > length
                 else "outside a side wall" if x < 0 or x > width else "below the floor" if z < -FLOOR_TOLERANCE_M
                 else "over the wall top" if above_wall_top(x, y, z, width, length) else None)
        if where:
            return ("starts " if k == 0 else "goes ") + where
    return None


def above_wall_top(x: float, y: float, z: float, width: float, length: float) -> bool:
    """Is a point at a wall (within WALL_REACH_M of its plane) higher than that wall's top there?"""
    walls = [("near_back", y, x), ("far_back", length - y, x), ("left", x, y), ("right", width - x, y)]
    return any(distance <= WALL_REACH_M and z > wall_top_at(wall, along) for wall, distance, along in walls)


def peak_speed(points: np.ndarray, fps: float) -> float:
    """The path's largest speed (m/s) between consecutive frames; 0 for a single point."""
    if len(points) < 2:
        return 0.0
    return float(np.max(np.linalg.norm(np.diff(points, axis=0), axis=1)) * fps)


def starts_midair(first_frame: int, contact_frames: list[int]) -> bool:
    """Does a path start more than START_CONTACT_FRAMES from every contact, after the shot's first frames (the
    tracker picked the ball up mid-air)?"""
    near_contact = any(abs(first_frame - c) <= START_CONTACT_FRAMES for c in contact_frames)
    return not near_contact and first_frame > START_CONTACT_FRAMES


def failed_checks(points_m, first_frame: int, contact_frames: list[int], next_surface, player_outside: bool,
                  fps: float) -> list[str]:
    """The checks a side-view path fails, each as the words the page shows (empty: it is drawn).

    points_m: (N, 3) one point per frame from first_frame; contact_frames: the
    pipeline's contacts; next_surface(frame): the next contact's surface;
    player_outside: a player stands outside the court during the path. With
    SHOW_MIDAIR_STARTS, a start away from a contact is not a failure here
    (starts_midair marks it instead).
    """
    points = np.asarray(points_m, dtype=float)
    failed = []
    if under_net(points, first_frame, next_surface):
        failed.append("passes under the net")
    where = None if player_outside else outside_court(points)
    if where:
        failed.append(where)
    if not SHOW_MIDAIR_STARTS and starts_midair(first_frame, contact_frames):
        failed.append(MIDAIR_CHECK)
    if peak_speed(points, fps) > MAX_SPEED_MPS:
        failed.append("faster than 45 m/s")
    # The 3D flight fit's own bound (padel.ball.flight): a lob in an indoor arena stays well below 12 m. Added
    # for the inferred arcs: one joined two hits 3 s apart with a 12.5 m lob (eval shot 18).
    if points[:, 2].max() > MAX_HEIGHT_M:
        failed.append("higher than 12 m")
    return failed


def arc_between(p0, p1, frames: int, fps: float) -> np.ndarray:
    """(frames + 1, 3) positions of a ball under gravity and drag that leaves p0 and reaches p1 (m) after
    `frames` frames: the drag-free launch, then SHOOTING_STEPS corrections by the miss divided by the time."""
    p0, p1 = np.asarray(p0, dtype=float), np.asarray(p1, dtype=float)
    duration = frames / fps
    velocity = (p1 - p0) / duration - 0.5 * GRAVITY_MPS2 * duration
    times = np.arange(1, frames + 1) / fps
    for _ in range(SHOOTING_STEPS):
        path = integrate(np.concatenate([p0, velocity])[None, :], np.zeros(1), times)[0, :, :3]
        velocity = velocity + (p1 - path[-1]) / duration
    path = integrate(np.concatenate([p0, velocity])[None, :], np.zeros(1), times)[0, :, :3]
    return np.vstack([p0, path])


def wrist_height(player: dict | None, contact_px, camera) -> float | None:
    """The hitter's wrist height (m) at a hit, or None: the confident wrist nearest the contact pixel, lifted
    onto the vertical plane y = the hitter's foot y through the camera, kept inside HIT_HEIGHT_RANGE_M.

    ASSUMPTION: the wrist is as far from the camera as the feet (one view
    cannot say more). The same lift reads people's heights 10 to 20% low on
    this camera (LIMITATIONS.md), so an inferred arc may start a little low.
    """
    if player is None or not player.get("kpts") or player.get("foot_m") is None or camera is None:
        return None
    wrists = [player["kpts"][k] for k in COCO_WRISTS if player["kpts"][k][2] >= MIN_KEYPOINT_SCORE]
    if not wrists:
        return None
    target = contact_px or wrists[0][:2]
    wrist = min(wrists, key=lambda w: np.hypot(w[0] - target[0], w[1] - target[1]))
    height = lifted_height(camera, wrist[:2], float(player["foot_m"][1]))
    return None if height is None else float(np.clip(height, *HIT_HEIGHT_RANGE_M))


def hit_heights(rows: list[dict], names: dict[str, str], players_by_source: dict[int, list[dict]],
                camera_at) -> dict[int, float]:
    """{clip frame: wrist height (m)} for each hit row whose hitter has a confident wrist (wrist_height).

    names: {slot: identity} as the rows' "who" uses them; players_by_source:
    the shot's players file by source frame (with keypoints); camera_at(source
    frame) -> the nearest camera sample, or None.
    """
    slot_of = {identity: slot for slot, identity in names.items()}
    out = {}
    for row in rows:
        if row["event"] != "contact" or row["surface"] not in HIT_SURFACES or not row.get("who"):
            continue
        slot = slot_of.get(row["who"], row["who"])
        player = next((p for p in players_by_source.get(row["source_frame"], []) if p.get("slot") == slot), None)
        height = wrist_height(player, row.get("position_px"), camera_at(row["source_frame"]))
        if height is not None:
            out[row["frame"]] = height
    return out


def hitter_foot(row: dict, players_by_frame: dict[int, list[dict]]) -> list[float] | None:
    """The court point (m) of the player a hit row names (its "who"), at the hit's frame, or None."""
    for player in players_by_frame.get(row["frame"], []):
        if row.get("who") and player.get("name") == row["who"] and player.get("foot_m") is not None:
            return player["foot_m"][:2]
    return None


def anchor_point(row: dict, players_by_frame: dict[int, list[dict]], hit_heights: dict[int, float]) -> list | None:
    """Where an inferred arc is pinned at a contact (m), or None when nothing places it:
    a floor bounce on the floor at its court point; a glass or mesh contact at its point on that wall's
    plane; a hit above the hitter's feet at the wrist's height (hit_heights, by clip frame), else HIT_HEIGHT_M."""
    court = row.get("court_m")
    if row["surface"] == "floor" and court:
        return [court[0], court[1], 0.0]
    if row["surface"] in WALL_SURFACES and court and len(court) == 3:
        return list(court)
    if row["surface"] in HIT_SURFACES:
        foot = hitter_foot(row, players_by_frame)
        return None if foot is None else [foot[0], foot[1], hit_heights.get(row["frame"], HIT_HEIGHT_M)]
    return None


def wall_of(point_m) -> str | None:
    """The wall whose plane a contact point (m) lies on (within WALL_REACH_M), or None."""
    court = load_court()
    x, y = point_m[0], point_m[1]
    planes = {"near_back": abs(y), "far_back": abs(y - court["length_m"]), "left": abs(x),
              "right": abs(x - court["width_m"])}
    wall = min(planes, key=planes.get)
    return wall if planes[wall] <= WALL_REACH_M else None


def same_wall_twice(a: dict, b: dict, p0, p1) -> bool:
    """Two wall contacts in a row on the same wall: after a wall bounce the ball moves away from that wall, and
    gravity and drag never turn it back, so no free flight joins them (one is a duplicate or a miss)."""
    return a["surface"] in WALL_SURFACES and b["surface"] in WALL_SURFACES and wall_of(p0) == wall_of(p1) is not None


def same_rally(a: int, b: int, spans: list[tuple[int, int]]) -> bool:
    """Are two clip frames inside the same rally span [start, end)?"""
    return any(start <= a < end and start <= b < end for start, end in spans)


def flight_between(a: int, b: int, flights: list[dict]) -> bool:
    """Is any of these flights (first, last clip frames) drawn between frames a and b?"""
    return any(f["first"] < b and f["last"] > a for f in flights)


class ClipContacts:
    """A clip's contacts (event rows "contact" and "serve", by frame) and when a player stands outside the court."""

    def __init__(self, rows: list[dict], players_by_frame: dict[int, list[dict]]):
        self.rows = sorted((r for r in rows if r["event"] in ("contact", "serve")), key=lambda r: r["frame"])
        self.frames = [r["frame"] for r in self.rows]
        court = load_court()
        self.outside = {f for f, players in players_by_frame.items() for p in players
                        if p.get("foot_m") is not None and not (0 <= p["foot_m"][0] <= court["width_m"]
                                                                and 0 <= p["foot_m"][1] <= court["length_m"])}

    def next_surface(self, frame: int) -> str | None:
        """The surface of the first contact at or after a frame (a logged contact may sit 2 frames early)."""
        later = [r for r in self.rows if r["frame"] >= frame - START_CONTACT_FRAMES and r["event"] == "contact"]
        return later[0]["surface"] if later else None

    def player_outside(self, first: int, last: int) -> bool:
        """Does a player stand outside the court at any frame from first to last?"""
        return any(first <= f <= last for f in self.outside)

    def check(self, points_m, first: int, fps: float) -> list[str]:
        """failed_checks for a path starting at clip frame first, with this clip's contacts and players."""
        last = first + len(points_m) - 1
        return failed_checks(points_m, first, self.frames, self.next_surface, self.player_outside(first, last), fps)


def inferred_arcs(contacts: ClipContacts, shown: list[dict], spans: list[tuple[int, int]],
                  players_by_frame: dict[int, list[dict]], hit_heights: dict[int, float],
                  fps: float) -> tuple[list[dict], list[dict]]:
    """Arcs between consecutive asserted contacts (P(real) at least MIN_ANCHOR_P; same rally, both placed by
    anchor_point, MIN to MAX_INFERRED_FRAMES apart) with no shown flight between them: (drawn arcs, rejected
    ones with the checks they failed)."""
    drawn, rejected = [], []
    asserted = [r for r in contacts.rows if (r.get("event_p") or 0.0) >= MIN_ANCHOR_P]
    for a, b in zip(asserted[:-1], asserted[1:]):
        frames = b["frame"] - a["frame"]
        if not (MIN_INFERRED_FRAMES <= frames <= MAX_INFERRED_FRAMES and same_rally(a["frame"], b["frame"], spans)
                and not flight_between(a["frame"], b["frame"], shown)):
            continue
        p0, p1 = (anchor_point(r, players_by_frame, hit_heights) for r in (a, b))
        if p0 is None or p1 is None:
            continue
        path = arc_between(p0, p1, frames, fps)
        failed = contacts.check(path, a["frame"], fps) + (["the same wall twice"] if same_wall_twice(a, b, p0, p1)
                                                          else [])
        arc = {"first": a["frame"], "last": b["frame"], "from": a["surface"], "to": b["surface"],
               "points_m": [[round(float(v), 2) for v in p] for p in path], "failed": failed}
        (rejected if arc["failed"] else drawn).append(arc)
    return drawn, rejected


def check_counts(failures: list[list[str]]) -> dict[str, int]:
    """How many paths fail each check (a path failing two checks counts under both)."""
    return {name: sum(name in f for f in failures) for name in sorted({n for f in failures for n in f})}


def side_view(overlay: dict, rows: list[dict], spans: list[tuple[int, int]], hit_heights: dict[int, float],
              camera_m, fps: float) -> dict:
    """The "side_view" block of a clip's overlay.json.

    checks: one per overlay flight (same order), the checks it failed and
    whether it starts mid-air (drawn with a hollow circle there when it fails nothing);
    inferred and inferred_rejected: arcs between contacts (inferred_arcs);
    camera_m: the camera's centre (m), for the depth outline along its line
    of sight (DEPTH_BAND_M wide); counts: flights drawn, hidden by check, inferred.
    """
    players = {entry["frame"]: entry["players"] for entry in overlay["players"]}
    contacts = ClipContacts(rows, players)
    flights = overlay.get("flights", [])
    checks = [{"failed": contacts.check(f["points_m"], f["first"], fps),
               "midair_start": starts_midair(f["first"], contacts.frames)} for f in flights]
    shown = [f for f, c in zip(flights, checks) if not c["failed"]]
    drawn, rejected = inferred_arcs(contacts, shown, spans, players, hit_heights, fps)
    counts = {"flights": len(flights), "drawn": len(shown), "hidden": len(flights) - len(shown),
              "drawn_midair": sum(not c["failed"] and c["midair_start"] for c in checks),
              "hidden_by_check": check_counts([c["failed"] for c in checks]),
              "inferred": len(drawn), "inferred_rejected": len(rejected),
              "inferred_rejected_by_check": check_counts([a["failed"] for a in rejected])}
    return {"checks": checks, "inferred": drawn, "inferred_rejected": rejected,
            "camera_m": None if camera_m is None else [round(float(v), 2) for v in camera_m],
            "depth_band_m": DEPTH_BAND_M, "counts": counts}
