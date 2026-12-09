"""Draw the demo overlays onto source frames with OpenCV (the demo video; the page draws the same in JS).

Inputs are a clip's overlay.json and events.json (padel.viz.overlay_data,
padel.viz.events_data, padel.viz.ball_pieces): clip frames, source pixels at
1920x1080. Since session G the video is drawn at the source's native size,
anti-aliased with sub-pixel positions, so SCALE (source -> output pixels) is
1. The panels were laid out on a 720p frame (sessions D and D2); every size
in them is that 720p size times UI.

The ball is session G's clean ball only: one fitted trail per confirmed
piece, one ring where a detection sits on it, and a floor ellipse at each
floor bounce. Every per-frame detection is drawn only on the page, behind
its "raw detections" switch.

Layout, chosen on the Rotterdam broadcast frame to cover as little play as
possible: a strip across the top (over the crowd), the event panel on the
left just above the sponsor boards, the legend bottom right (over the
sponsor boards), and the minimap on the right edge (beside the right glass
wall) with its own short legend under it.
"""

from __future__ import annotations

import subprocess
from fractions import Fraction
from pathlib import Path

import cv2
import numpy as np

from padel.viz.ball_track import BALL_MODE
from padel.viz.events_data import stats_line

OUTPUT_SIZE_PX = (1920, 1080)      # the source's native size (session G)
SCALE = OUTPUT_SIZE_PX[1] / 1080   # source pixels -> output pixels
UI = OUTPUT_SIZE_PX[1] / 720       # the panels' sizes were chosen on a 720p frame
SUBPIXEL_BITS = 4                  # OpenCV draws at 1/16 px, so a fitted curve stays smooth
TRAIL_SECONDS = 0.35               # the clean ball's trail (session G's brief), fading and tapering...
TRAIL_WIDTH_PX = (6, 1)            # ...from about 6 px (newest) to 1 px (oldest)
RING_RADIUS_PX = 12                # 24 px across: 1.5 to 2 times the ball (12 to 16 px across, mid-court)
RING_WIDTH_PX = 3
BOUNCE_MARK_FRAMES = 30            # a floor bounce's ellipse stays about 1 s...
BOUNCE_MARK_FADE_FRAMES = 10       # ...fading over its last third
BADGE_FRAMES = 75                  # an event panel line stays about 2.5 s, as on the page
MAX_BADGES = 4                     # lines in the event panel
SAMPLE_HOLD_FRAMES = 5             # court samples are every 10 frames: use one up to 5 frames away
TITLE_CARD_FRAMES = 30             # about 1 s at 29.97 fps
KEYFRAME_INTERVAL_FRAMES = 15      # a keyframe every half second, so players seek quickly

FONT = cv2.FONT_HERSHEY_SIMPLEX
# OpenCV's Hershey fonts have no middle dot; the page's "Bounce · IN" is drawn "Bounce | IN".
TEXT_REPLACEMENTS = {"·": "|", "–": "-", "×": "x", "≥": ">="}

# BGR colours, matching src/demo/app.js.
WHITE, BLACK = (255, 255, 255), (0, 0, 0)
BALL = (0, 230, 255)
TEAM = {"team_A": (3, 183, 255), "team_B": (230, 202, 142)}
SLOT = {"near_left": (102, 209, 255), "near_right": (160, 214, 6), "far_left": (111, 71, 239), "far_right": (250, 139, 167)}
BOUNCE = {"in": (113, 204, 46), "out": (60, 76, 231), "abstain": (187, 187, 187)}
# The event panel's marker before each line, by the row's kind (pink, yellow, cyan, violet, white, grey).
KIND = {"bounce": (199, 110, 255), "hit": BALL, "wall": (255, 212, 0), "serve": (255, 136, 179),
        "point": WHITE, "other": (158, 158, 158)}
# Older event panel lines in grey, so the newest (bottom, white) line reads as "now"; the page dims them to 0.55.
OLDER_LINE_COLOUR = (160, 160, 160)
COURT_W, COURT_L, NET_Y, SERVICE_NEAR, SERVICE_FAR = 10.0, 20.0, 10.0, 3.05, 16.95


def ui(size_720p: float) -> int:
    """A panel size chosen on a 720p frame, in output pixels."""
    return int(round(size_720p * UI))


# The event panel. Its bottom edge sits just above the sponsor boards and it
# grows upwards with its lines. Of the spots in x 12-380, y 440-620 (720p
# pixels, D2's brief), this lowest one overlapped the fewest player boxes and
# ball points on the three demo clips (docs/demo_report_D2.md).
PANEL_LEFT, PANEL_BOTTOM = ui(12), ui(620)
PANEL_MIN_WIDTH = ui(356)          # fits the longest usual line, "Point | abstained, leans NEAR WINS 0.75"
PANEL_TEXT_SCALE = 0.6             # Hershey scale at 720p: 16 px capitals + 4 px descenders, about 20 px text
PANEL_LINE_PX = ui(30)
PANEL_HEADER_PX = ui(22)
PANEL_PAD_PX = ui(6)
# The rally-stats line under the header ("Rally 1 | 0:12 | hits A 4, B 3 |
# bounces 4 near, 2 far"): a little smaller than the event lines.
PANEL_STATS_PX = ui(26)
PANEL_STATS_SCALE = 0.5

# The minimap: 1.4 x session D's (8 px/m at 720p), still beside the right glass wall, below the channel logo.
MINIMAP_PX_PER_M = 11.2 * UI       # 10 m x 20 m court -> 168 x 336 px at 1080p
MINIMAP_MARGIN_PX = ui(6)
MINIMAP_SIZE = (int(COURT_W * MINIMAP_PX_PER_M) + 2 * MINIMAP_MARGIN_PX,
                int(COURT_L * MINIMAP_PX_PER_M) + 2 * MINIMAP_MARGIN_PX)
MINIMAP_ORIGIN = (OUTPUT_SIZE_PX[0] - ui(8) - MINIMAP_SIZE[0], ui(96))   # top-left corner, 8 px (720p) from the edge
MINIMAP_BG = (160, 90, 30)
PLAYER_DOT_PX = ui(6)              # a player's filled dot (radius)
BOUNCE_CROSS_PX = ui(3)            # a bounce cross's half-width: about half a player dot
LANDING_RING_PX = ui(4)            # a fitted landing point's ring (radius)
MAX_BOUNCES_SHOWN = 4              # the minimap shows the last 4 bounces...
BOUNCE_KEEP_FRAMES = 180           # ...of the last 6 s (29.97 fps)...
BOUNCE_FADE_FRAMES = 90            # ...fading out over the last 3 s of that


def text(img: np.ndarray, words: str, org: tuple[int, int], scale: float, colour, thickness: int = 1) -> None:
    """Anti-aliased text at org (bottom left, output px); scale and thickness as chosen at 720p."""
    for old, new in TEXT_REPLACEMENTS.items():
        words = words.replace(old, new)
    cv2.putText(img, words, org, FONT, scale * UI, colour, max(1, ui(thickness)), cv2.LINE_AA)


def text_width(words: str, scale: float, thickness: int = 1) -> int:
    """Width in output px of text drawn with text()."""
    return cv2.getTextSize(words, FONT, scale * UI, max(1, ui(thickness)))[0][0]


def shade(img: np.ndarray, x0: int, y0: int, x1: int, y1: int, alpha: float = 0.6) -> None:
    """Darken a rectangle in place (alpha 1 = black), clipped to the image."""
    x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, img.shape[1]), min(y1, img.shape[0])
    if x1 > x0 and y1 > y0:
        img[y0:y1, x0:x1] = (img[y0:y1, x0:x1] * (1.0 - alpha)).astype(np.uint8)


def px(point) -> tuple[int, int]:
    """A source-pixel point (1920x1080) as an integer output pixel."""
    return int(round(point[0] * SCALE)), int(round(point[1] * SCALE))


def fixed(point) -> tuple[int, int]:
    """A source-pixel point as OpenCV's fixed-point output coordinates (SUBPIXEL_BITS fractional bits)."""
    return int(round(point[0] * SCALE * (1 << SUBPIXEL_BITS))), int(round(point[1] * SCALE * (1 << SUBPIXEL_BITS)))


def index_overlay(overlay: dict) -> dict:
    """Look-ups by clip frame: players {frame: [...]}, the clean ring {frame: (x, y, alpha)}, court samples,
    the clean ball's pieces and floor-bounce marks."""
    clean = overlay.get("ball_clean") or {"pieces": [], "ring": [], "bounces": []}
    # Session H3's "track" drawing carries its own trail (1 s, thin); the "strict" one uses G's (0.35 s).
    return {"players": {entry["frame"]: entry["players"] for entry in overlay["players"]},
            "court": overlay["court"], "pieces": [p for p in clean["pieces"] if p.get("curve")],
            "ring": {f: (x, y, alpha) for f, x, y, alpha in clean["ring"]}, "bounces": clean["bounces"],
            "trail": (clean.get("trail_seconds", TRAIL_SECONDS), tuple(clean.get("trail_width_px", TRAIL_WIDTH_PX))),
            "landings": overlay.get("landings", [])}


def nearest_sample(samples: list[dict], frame: int) -> dict | None:
    """The sample nearest a clip frame if it is at most SAMPLE_HOLD_FRAMES away, else None."""
    near = [s for s in samples if abs(s["frame"] - frame) <= SAMPLE_HOLD_FRAMES]
    return min(near, key=lambda s: abs(s["frame"] - frame)) if near else None


def player_colour(player: dict):
    """Team colour from the name (team_A_left -> team_A), else the slot's colour."""
    name = player.get("name") or ""
    return TEAM.get(name[:6], SLOT.get(player.get("slot"), WHITE))


# ----------------------------------------------------------------- on the court
def draw_court(img: np.ndarray, sample: dict | None) -> None:
    """The floor lines of one court sample ([x1, y1, x2, y2] source px each)."""
    if sample is None:
        return
    layer = img.copy()
    for x1, y1, x2, y2 in sample["lines"]:
        cv2.line(layer, fixed((x1, y1)), fixed((x2, y2)), WHITE, ui(2), cv2.LINE_AA, SUBPIXEL_BITS)
    cv2.addWeighted(layer, 0.7, img, 0.3, 0, dst=img)      # 70% opaque, so the painted lines show through


def draw_players(img: np.ndarray, players: list[dict]) -> None:
    """Each player's box (source px) and name above it."""
    for player in players:
        x1, y1, x2, y2 = player["box"]
        colour = player_colour(player)
        cv2.rectangle(img, px((x1, y1)), px((x2, y2)), colour, ui(2), cv2.LINE_AA)
        x, y = px((x1, y1))
        name = player.get("name") or player.get("slot") or "?"
        # A dark backing: the light team colour is unreadable over the white net tape and the glass.
        shade(img, x - ui(2), max(y - ui(19), 0), x + text_width(name, 0.45) + ui(3), max(y - ui(2), ui(17)), 0.6)
        text(img, name, (x, max(y - ui(6), ui(12))), 0.45, colour, 1)


def blend(img: np.ndarray, bounds: tuple[float, float, float, float], alpha: float, draw) -> None:
    """Run draw(layer, offset) on a copy of the part of img inside bounds (x0, y0, x1, y1, output px) and mix it
    back with the given opacity. offset: the part's top-left corner, to subtract from the drawing's points."""
    x0, y0 = max(int(bounds[0]), 0), max(int(bounds[1]), 0)
    x1, y1 = min(int(bounds[2]) + 1, img.shape[1]), min(int(bounds[3]) + 1, img.shape[0])
    if x1 <= x0 or y1 <= y0 or alpha <= 0:
        return
    part = img[y0:y1, x0:x1]
    layer = part.copy()
    draw(layer, (x0, y0))
    cv2.addWeighted(layer, alpha, part, 1.0 - alpha, 0, dst=part)


def shifted(point, offset) -> tuple[int, int]:
    """A source-pixel point as fixed-point coordinates inside a part of the image whose corner is offset."""
    return fixed((point[0] - offset[0] / SCALE, point[1] - offset[1] / SCALE))


def draw_trail(img: np.ndarray, pieces: list[dict], frame: int, fps: float,
               trail: tuple = (TRAIL_SECONDS, TRAIL_WIDTH_PX)) -> None:
    """Each shown piece's curve over the last trail[0] seconds: one stroke per piece, so a bounce reads as a
    V, older segments fainter and thinner (trail[1]: newest and oldest width, px)."""
    trail_frames = int(round(trail[0] * fps))
    newest, oldest = trail[1]
    for piece in pieces:
        curve = piece["curve"]
        for (_, xa, ya), (f, xb, yb) in zip(curve[:-1], curve[1:]):
            age = frame - f
            if not 0 <= age < trail_frames:
                continue
            fresh = 1.0 - age / trail_frames
            width = max(1, int(round(oldest + (newest - oldest) * fresh)))
            pad = width + 2
            bounds = (min(xa, xb) * SCALE - pad, min(ya, yb) * SCALE - pad,
                      max(xa, xb) * SCALE + pad, max(ya, yb) * SCALE + pad)
            blend(img, bounds, fresh, lambda layer, o, a=(xa, ya), b=(xb, yb), w=width: cv2.line(
                layer, shifted(a, o), shifted(b, o), BALL, w, cv2.LINE_AA, SUBPIXEL_BITS))


def draw_ring(img: np.ndarray, ring: dict, frame: int) -> None:
    """The one ring, at its strength for this frame (padel.viz.ball_pieces.ring_frames); none if absent."""
    if frame not in ring:
        return
    x, y, alpha = ring[frame]
    reach = RING_RADIUS_PX + RING_WIDTH_PX + 2
    bounds = (x * SCALE - reach, y * SCALE - reach, x * SCALE + reach, y * SCALE + reach)
    radius = int(round(RING_RADIUS_PX * (1 << SUBPIXEL_BITS)))
    blend(img, bounds, alpha, lambda layer, o: cv2.circle(layer, shifted((x, y), o), radius, BALL, RING_WIDTH_PX,
                                                          cv2.LINE_AA, SUBPIXEL_BITS))


def draw_bounce_marks(img: np.ndarray, marks: list[dict], frame: int) -> None:
    """A floor ellipse at each floor bounce in its call's colour, for BOUNCE_MARK_FRAMES, fading at the end."""
    for mark in marks:
        age = frame - mark["frame"]
        if not 0 <= age < BOUNCE_MARK_FRAMES:
            continue
        points = np.array(mark["px"], dtype=float) * SCALE
        bounds = (*(points.min(axis=0) - 4), *(points.max(axis=0) + 4))
        colour = BOUNCE.get(mark["colour"], BOUNCE["abstain"])
        alpha = min(1.0, (BOUNCE_MARK_FRAMES - age) / BOUNCE_MARK_FADE_FRAMES)
        blend(img, bounds, alpha, lambda layer, o, p=mark["px"], c=colour: cv2.polylines(
            layer, [np.array([shifted(q, o) for q in p], dtype=np.int32)], True, c, 3, cv2.LINE_AA, SUBPIXEL_BITS))


def draw_clean_ball(img: np.ndarray, index: dict, frame: int, fps: float) -> None:
    """Session G's ball: floor-bounce ellipses, then the fitted trail, then the ring on top."""
    draw_bounce_marks(img, index["bounces"], frame)
    draw_trail(img, index["pieces"], frame, fps, index.get("trail", (TRAIL_SECONDS, TRAIL_WIDTH_PX)))
    draw_ring(img, index["ring"], frame)


# ----------------------------------------------------------------- event panel
def live_badges(rows: list[dict], frame: int) -> list[dict]:
    """Rows whose line is in the event panel at this frame: the newest MAX_BADGES, oldest first (drawn top to
    bottom), so the newest line sits on the panel's fixed bottom edge from its own frame (session J; newest on top,
    a tag reached that edge only as older lines expired, a median 1.4 to 1.8 s late). Only rows whose tag shows
    (padel.viz.tags, session H3: no untyped contacts, one per burst); rows without a tag field show."""
    live = [row for row in rows if row.get("badge") and row.get("tag", "shown") == "shown"
            and row["frame"] <= frame < row["frame"] + BADGE_FRAMES]
    return live[-MAX_BADGES:]


def kind_colour(row: dict):
    """The marker colour of a row's kind (bounce, hit, wall, serve, point; grey otherwise)."""
    return KIND.get(row.get("kind"), KIND["other"])


def panel_header(calibrated: bool) -> str:
    """The event panel's header: says once, for every line, that the leanings are uncalibrated."""
    return "Event log" if calibrated else "Event log · leanings uncalibrated"


def draw_event_panel(img: np.ndarray, rows: list[dict], frame: int, calibrated: bool,
                     stats: str | None = None) -> None:
    """The event panel: the header, the rally-stats line (padel.viz.events_data.stats_line) when inside a
    rally, then up to MAX_BADGES lines, newest at the bottom in white and older ones grey, each after its kind's
    marker; none when all are empty."""
    live = live_badges(rows, frame)
    if not live and stats is None:
        return
    stats_px = PANEL_STATS_PX if stats else 0
    width = max([PANEL_MIN_WIDTH] + [text_width(row["badge"], PANEL_TEXT_SCALE) + ui(36) for row in live]
                + [text_width(stats, PANEL_STATS_SCALE) + ui(16) if stats else 0])
    top = PANEL_BOTTOM - 2 * PANEL_PAD_PX - PANEL_HEADER_PX - stats_px - PANEL_LINE_PX * len(live)
    shade(img, PANEL_LEFT, top, PANEL_LEFT + width, PANEL_BOTTOM, 0.6)
    text(img, panel_header(calibrated), (PANEL_LEFT + ui(8), top + PANEL_PAD_PX + ui(15)), 0.45, (200, 200, 200), 1)
    if stats:
        text(img, stats, (PANEL_LEFT + ui(8), top + PANEL_PAD_PX + PANEL_HEADER_PX + ui(18)), PANEL_STATS_SCALE,
             WHITE, 1)
    newest = live[-1]["frame"] if live else None
    for i, row in enumerate(live):
        slot_top = top + PANEL_PAD_PX + PANEL_HEADER_PX + stats_px + PANEL_LINE_PX * i
        cv2.circle(img, (PANEL_LEFT + ui(14), slot_top + ui(14)), ui(6), kind_colour(row), -1, cv2.LINE_AA)
        colour = WHITE if row["frame"] == newest else OLDER_LINE_COLOUR
        text(img, row["badge"], (PANEL_LEFT + ui(28), slot_top + ui(21)), PANEL_TEXT_SCALE, colour, 1)


# ----------------------------------------------------------------- frame furniture
def draw_top_strip(img: np.ndarray, words: str) -> None:
    """A dark strip across the top with one line of text."""
    shade(img, 0, 0, img.shape[1], ui(26), 0.65)
    text(img, words, (ui(10), ui(18)), 0.5, WHITE, 1)


def court_to_minimap(x: float, y: float) -> tuple[int, int]:
    """Court metres -> minimap pixel, near end (y = 0) at the bottom."""
    ox, oy = MINIMAP_ORIGIN
    return (int(round(ox + MINIMAP_MARGIN_PX + x * MINIMAP_PX_PER_M)),
            int(round(oy + MINIMAP_MARGIN_PX + (COURT_L - y) * MINIMAP_PX_PER_M)))


def draw_minimap_court(img: np.ndarray) -> None:
    """The minimap's background and court lines (outline, service lines, centre line, net)."""
    ox, oy = MINIMAP_ORIGIN
    cv2.rectangle(img, (ox, oy), (ox + MINIMAP_SIZE[0], oy + MINIMAP_SIZE[1]), MINIMAP_BG, -1)
    lines = [(0, 0, COURT_W, 0), (0, COURT_L, COURT_W, COURT_L), (0, 0, 0, COURT_L), (COURT_W, 0, COURT_W, COURT_L),
             (0, SERVICE_NEAR, COURT_W, SERVICE_NEAR), (0, SERVICE_FAR, COURT_W, SERVICE_FAR),
             (COURT_W / 2, SERVICE_NEAR, COURT_W / 2, SERVICE_FAR)]
    for x1, y1, x2, y2 in lines:
        cv2.line(img, court_to_minimap(x1, y1), court_to_minimap(x2, y2), WHITE, ui(1), cv2.LINE_AA)
    cv2.line(img, court_to_minimap(0, NET_Y), court_to_minimap(COURT_W, NET_Y), WHITE, ui(2), cv2.LINE_AA)


def recent_markers(items: list[dict], frame: int) -> list[tuple[dict, float]]:
    """The markers the minimap shows at a clip frame, each with its opacity (0 to 1).

    items have a clip "frame". Kept: the newest MAX_BOUNCES_SHOWN of those
    in the last BOUNCE_KEEP_FRAMES; each fades out over its last
    BOUNCE_FADE_FRAMES, so old bounces leave instead of piling up.
    """
    past = sorted((item for item in items if frame - BOUNCE_KEEP_FRAMES < item["frame"] <= frame),
                  key=lambda item: item["frame"])
    return [(item, min(1.0, (BOUNCE_KEEP_FRAMES - (frame - item["frame"])) / BOUNCE_FADE_FRAMES))
            for item in past[-MAX_BOUNCES_SHOWN:]]


def faded(colour, opacity: float) -> tuple[int, int, int]:
    """A colour mixed towards the minimap's background: the look of a transparent marker on it."""
    return tuple(int(round(opacity * c + (1.0 - opacity) * b)) for c, b in zip(colour, MINIMAP_BG))


def draw_cross(img: np.ndarray, centre: tuple[int, int], colour, half: int = BOUNCE_CROSS_PX) -> None:
    """A small diagonal cross (x) centred on a pixel: the minimap's bounce marker."""
    x, y = centre
    cv2.line(img, (x - half, y - half), (x + half, y + half), colour, ui(2), cv2.LINE_AA)
    cv2.line(img, (x - half, y + half), (x + half, y - half), colour, ui(2), cv2.LINE_AA)


def draw_minimap(img: np.ndarray, rows: list[dict], players: list[dict], landings: list[dict], frame: int) -> None:
    """The minimap: players now (filled dots), recent floor bounces (crosses by call), C3 landing points (rings).

    A player is drawn only when the build marked it "shown" (padel.viz.overlay_data.minimap_status).
    Bounces go on top, so one under a player's dot stays visible.
    """
    draw_minimap_court(img)
    for player in players:
        if player.get("minimap") == "shown":
            cv2.circle(img, court_to_minimap(*player["foot_m"]), PLAYER_DOT_PX, player_colour(player), -1, cv2.LINE_AA)
    bounces = [row for row in rows if row.get("minimap") and row.get("court_m")]
    for row, opacity in recent_markers(bounces, frame):
        draw_cross(img, court_to_minimap(*row["court_m"][:2]), faded(BOUNCE[row["minimap"]], opacity))
    for landing, opacity in recent_markers(landings, frame):
        cv2.circle(img, court_to_minimap(*landing["court_m"]), LANDING_RING_PX, faded(WHITE, opacity), ui(1),
                   cv2.LINE_AA)
    draw_minimap_legend(img)


def draw_minimap_legend(img: np.ndarray) -> None:
    """Under the minimap: "● players  ✕ bounces" and "○ landing (3D fit)", the symbols drawn as on the minimap.

    Right-aligned with the minimap; Hershey fonts have no ● ✕ ○ glyphs.
    """
    ox, oy = MINIMAP_ORIGIN
    right, top, scale, grey = ox + MINIMAP_SIZE[0], oy + MINIMAP_SIZE[1] + ui(4), 0.42, (230, 230, 230)
    width = ui(18) + text_width("players", scale) + ui(14) + ui(10) + text_width("bounces", scale) + ui(6)
    left = right - width
    shade(img, left, top, right, top + ui(42), 0.65)
    first, second = top + ui(13), top + ui(31)                # centre heights of the two lines
    cv2.circle(img, (left + ui(9), first), PLAYER_DOT_PX - 1, grey, -1, cv2.LINE_AA)
    text(img, "players", (left + ui(18), first + ui(5)), scale, WHITE)
    cross_x = left + ui(18) + text_width("players", scale) + ui(14)
    draw_cross(img, (cross_x, first), grey)
    text(img, "bounces", (cross_x + ui(10), first + ui(5)), scale, WHITE)
    cv2.circle(img, (left + ui(9), second), LANDING_RING_PX, grey, ui(1), cv2.LINE_AA)
    text(img, "landing (3D fit)", (left + ui(18), second + ui(5)), scale, WHITE)


# What the ball layer shows, in words, per drawing (padel.viz.ball_track.BALL_MODE); also in the strip and title.
BALL_WORDS = {"track": "where its track is consistent", "strict": "confirmed path pieces only"}[BALL_MODE]
LEGEND_LINES = [
    (f"ball: {BALL_WORDS}", BALL),
    ("floor bounce: green in, red out, grey abstained", BOUNCE["abstain"]),
    ("boxes: amber team A, blue team B", TEAM["team_A"]),
    ("calls calibrated on dev; abstain under 0.90", WHITE),
]


def draw_legend(img: np.ndarray) -> None:
    """A small legend in the bottom-right corner, over the sponsor boards."""
    width = max(text_width(words, 0.42) for words, _ in LEGEND_LINES) + ui(16)
    x0, y0 = img.shape[1] - width - ui(8), img.shape[0] - ui(8) - ui(18) * len(LEGEND_LINES) - ui(6)
    shade(img, x0, y0, img.shape[1] - ui(8), img.shape[0] - ui(8), 0.65)
    for i, (words, colour) in enumerate(LEGEND_LINES):
        text(img, words, (x0 + ui(8), y0 + ui(18) * (i + 1)), 0.42, colour, 1)


def draw_frame(img: np.ndarray, index: dict, events: dict, frame: int, strip: str, fps: float) -> np.ndarray:
    """Every overlay of one clip frame, drawn in place on an OUTPUT_SIZE_PX BGR image; returns the image.

    events: the clip's events.json (its "rows", whether its calls are "calibrated", its "rally_stats").
    """
    rows = events["rows"]
    draw_court(img, nearest_sample(index["court"], frame))
    players = index["players"].get(frame, [])
    draw_players(img, players)
    draw_clean_ball(img, index, frame, fps)
    stats = stats_line(events["rally_stats"], frame) if events.get("rally_stats") else None
    draw_event_panel(img, rows, frame, events.get("calibrated", False), stats)
    draw_top_strip(img, strip)
    draw_minimap(img, rows, players, index["landings"], frame)
    draw_legend(img)
    return img


def title_card(size: tuple[int, int], title: str, lines: list[str]) -> np.ndarray:
    """A dark card (width, height px) with a big title and smaller lines under it."""
    card = np.full((size[1], size[0], 3), 24, dtype=np.uint8)
    text(card, title, ((size[0] - text_width(title, 1.4, 2)) // 2, size[1] // 2 - ui(30)), 1.4, WHITE, 2)
    for i, line in enumerate(lines):
        text(card, line, ((size[0] - text_width(line, 0.6)) // 2, size[1] // 2 + ui(20) + ui(30) * i), 0.6,
             (200, 200, 200), 1)
    return card


class VideoWriter:
    """An ffmpeg libx264 pipe for BGR frames of one size (width, height px).

    Lossless (-qp 0): the rendered frames are kept exactly, so the final
    file can be encoded once at the lowest CRF that fits the size limit
    (src/scripts/render_demo_video.py), without drawing everything again per try.
    """

    def __init__(self, path: Path, size: tuple[int, int], fps: Fraction):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.size = size
        self.process = subprocess.Popen(
            ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{size[0]}x{size[1]}",
             "-r", f"{fps.numerator}/{fps.denominator}", "-i", "-", "-c:v", "libx264", "-qp", "0",
             "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(path)],
            stdin=subprocess.PIPE)

    def write(self, frame: np.ndarray) -> None:
        """Append one BGR frame of the writer's size."""
        if (frame.shape[1], frame.shape[0]) != self.size:
            raise ValueError(f"frame is {frame.shape[1]}x{frame.shape[0]}, writer expects {self.size}")
        self.process.stdin.write(np.ascontiguousarray(frame).tobytes())

    def close(self) -> None:
        """Finish the file and wait for ffmpeg."""
        self.process.stdin.close()
        if self.process.wait() != 0:
            raise RuntimeError("ffmpeg failed to write the lossless render")


def encode(lossless: Path, out: Path, crf: int) -> int:
    """Encode a lossless render as a browser-friendly H.264 MP4 at one CRF; returns the file's size in bytes."""
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(lossless), "-c:v", "libx264", "-crf", str(crf),
                    "-preset", "slow", "-g", str(KEYFRAME_INTERVAL_FRAMES), "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart", str(out)], check=True)
    return out.stat().st_size
