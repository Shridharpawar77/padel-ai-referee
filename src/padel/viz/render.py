"""Draw the demo overlays onto 720p clip frames with OpenCV (the demo video; the page draws the same in JS).

Inputs are a clip's overlay.json and events.json (padel.viz.overlay_data,
padel.viz.events_data): clip frames, source pixels at 1920x1080. Here every
pixel is scaled by SCALE (720 / 1080 = 2/3) onto the 1280x720 clip.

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

from padel.viz.events_data import stats_line

SCALE = 720 / 1080                 # source pixels -> 720p clip pixels
TRAIL_FRAMES = 10                  # ball positions in the trail (a third of a second), as on the page
BADGE_FRAMES = 75                  # an event panel line stays about 2.5 s, as on the page
MAX_BADGES = 4                     # lines in the event panel
RING_FRAMES = 30                   # the ring on a contact or a fitted landing point stays about 1 s
SAMPLE_HOLD_FRAMES = 5             # court samples are every 10 frames: use one up to 5 frames away
FLIGHT_HOLD_FRAMES = 15            # a fitted flight stays half a second after its last frame
TITLE_CARD_FRAMES = 30             # about 1 s at 29.97 fps
VIDEO_CRF = 25                     # x264 quality: keeps the 75 s reel under a static host's 25 MB file limit
KEYFRAME_INTERVAL_FRAMES = 15      # a keyframe every half second, so players seek quickly

FONT = cv2.FONT_HERSHEY_SIMPLEX
# OpenCV's Hershey fonts have no middle dot; the page's "Bounce · IN" is drawn "Bounce | IN".
TEXT_REPLACEMENTS = {"·": "|", "–": "-", "×": "x", "≥": ">="}

# BGR colours, matching demo/app.js.
WHITE, BLACK = (255, 255, 255), (0, 0, 0)
BALL, RAW_BALL = (0, 230, 255), (0, 140, 255)
TEAM = {"team_A": (3, 183, 255), "team_B": (230, 202, 142)}
SLOT = {"near_left": (102, 209, 255), "near_right": (160, 214, 6), "far_left": (111, 71, 239), "far_right": (250, 139, 167)}
BOUNCE = {"in": (113, 204, 46), "out": (60, 76, 231), "abstain": (187, 187, 187)}
# The event panel's marker before each line, by the row's kind (pink, yellow, cyan, violet, white, grey).
KIND = {"bounce": (199, 110, 255), "hit": BALL, "wall": (255, 212, 0), "serve": (255, 136, 179),
        "point": WHITE, "other": (158, 158, 158)}
FLIGHT = (120, 255, 120)
COURT_W, COURT_L, NET_Y, SERVICE_NEAR, SERVICE_FAR = 10.0, 20.0, 10.0, 3.05, 16.95

# The event panel (720p px). Its bottom edge sits just above the sponsor
# boards and it grows upwards with its lines. Of the spots in x 12-380,
# y 440-620 (the brief), this lowest one overlapped the fewest player boxes
# and ball points on the three demo clips (docs/demo_report_D2.md).
PANEL_LEFT, PANEL_BOTTOM = 12, 620
PANEL_MIN_WIDTH = 356              # fits the longest usual line, "Point | abstained, leans NEAR WINS 0.75"
PANEL_TEXT_SCALE = 0.6             # Hershey scale: 16 px capitals + 4 px descenders, about 20 px text
PANEL_LINE_PX = 30
PANEL_HEADER_PX = 22
PANEL_PAD_PX = 6
# The rally-stats line under the header ("Rally 1 | 0:12 | hits A 4, B 3 |
# bounces 4 near, 2 far"): a little smaller than the event lines, so its
# usual length fits about 430 px.
PANEL_STATS_PX = 26
PANEL_STATS_SCALE = 0.5

# The minimap: 1.4 x session D's (8 px/m), still beside the right glass wall, below the channel logo.
MINIMAP_PX_PER_M = 11.2            # 10 m x 20 m court -> 112 x 224 px
MINIMAP_MARGIN_PX = 6
MINIMAP_SIZE = (int(COURT_W * MINIMAP_PX_PER_M) + 2 * MINIMAP_MARGIN_PX,
                int(COURT_L * MINIMAP_PX_PER_M) + 2 * MINIMAP_MARGIN_PX)
MINIMAP_ORIGIN = (1280 - 8 - MINIMAP_SIZE[0], 96)   # top-left corner (px): 8 px from the 720p frame's right edge
MINIMAP_BG = (160, 90, 30)
PLAYER_DOT_PX = 6                  # a player's filled dot (radius)
BOUNCE_CROSS_PX = 3                # a bounce cross's half-width: about half a player dot
LANDING_RING_PX = 4                # a fitted landing point's ring (radius)
MAX_BOUNCES_SHOWN = 4              # the minimap shows the last 4 bounces...
BOUNCE_KEEP_FRAMES = 180           # ...of the last 6 s (29.97 fps)...
BOUNCE_FADE_FRAMES = 90            # ...fading out over the last 3 s of that


def text(img: np.ndarray, words: str, org: tuple[int, int], scale: float, colour, thickness: int = 1) -> None:
    """Anti-aliased text at org (bottom left, px)."""
    for old, new in TEXT_REPLACEMENTS.items():
        words = words.replace(old, new)
    cv2.putText(img, words, org, FONT, scale, colour, thickness, cv2.LINE_AA)


def text_width(words: str, scale: float, thickness: int = 1) -> int:
    """Width in px of text drawn with text()."""
    return cv2.getTextSize(words, FONT, scale, thickness)[0][0]


def shade(img: np.ndarray, x0: int, y0: int, x1: int, y1: int, alpha: float = 0.6) -> None:
    """Darken a rectangle in place (alpha 1 = black), clipped to the image."""
    x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, img.shape[1]), min(y1, img.shape[0])
    if x1 > x0 and y1 > y0:
        img[y0:y1, x0:x1] = (img[y0:y1, x0:x1] * (1.0 - alpha)).astype(np.uint8)


def px(point) -> tuple[int, int]:
    """A source-pixel point (1920x1080) as an integer 720p pixel."""
    return int(round(point[0] * SCALE)), int(round(point[1] * SCALE))


def index_overlay(overlay: dict) -> dict:
    """Look-ups by clip frame: ball {frame: (x, y, kind)}, players {frame: [...]}, and the court samples."""
    return {"ball": {f: (x, y, kind) for f, x, y, kind in overlay["ball"]},
            "players": {entry["frame"]: entry["players"] for entry in overlay["players"]},
            "court": overlay["court"], "flights": overlay.get("flights", []),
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
        cv2.line(layer, px((x1, y1)), px((x2, y2)), WHITE, 2, cv2.LINE_AA)
    cv2.addWeighted(layer, 0.7, img, 0.3, 0, dst=img)      # 70% opaque, so the painted lines show through


def draw_players(img: np.ndarray, players: list[dict]) -> None:
    """Each player's box (source px) and name above it."""
    for player in players:
        x1, y1, x2, y2 = player["box"]
        colour = player_colour(player)
        cv2.rectangle(img, px((x1, y1)), px((x2, y2)), colour, 2, cv2.LINE_AA)
        x, y = px((x1, y1))
        name = player.get("name") or player.get("slot") or "?"
        # A dark backing: the light team colour is unreadable over the white net tape and the glass.
        shade(img, x - 2, max(y - 19, 0), x + text_width(name, 0.45) + 3, max(y - 2, 17), 0.6)
        text(img, name, (x, max(y - 6, 12)), 0.45, colour, 1)


def draw_ball(img: np.ndarray, ball: dict, frame: int) -> None:
    """The ball and its trail of the last TRAIL_FRAMES frames; filled-in points (interpolated, flight) hollow."""
    for back in range(TRAIL_FRAMES, -1, -1):
        point = ball.get(frame - back)
        if point is None:
            continue
        x, y, kind = point
        colour = RAW_BALL if kind == "raw" else BALL
        radius = 7 if back == 0 else 4
        fade = 1.0 - back / (TRAIL_FRAMES + 1)
        shaded = tuple(int(c * fade) for c in colour)        # older points darker, like the page's fading alpha
        hollow = kind in ("interpolated", "flight")
        cv2.circle(img, px((x, y)), radius, shaded, 2 if hollow else -1, cv2.LINE_AA)


def draw_flights(img: np.ndarray, flights: list[dict], landings: list[dict], frame: int) -> None:
    """C3's fitted flights (while they last, plus FLIGHT_HOLD_FRAMES) and fitted landing points (for a badge's time)."""
    for flight in flights:
        if flight["first"] <= frame <= flight["last"] + FLIGHT_HOLD_FRAMES:
            points = np.array([px(p) for p in flight["points_px"]], dtype=np.int32)
            cv2.polylines(img, [points], False, FLIGHT, 2, cv2.LINE_AA)
    for landing in landings:
        if landing.get("px") and landing["frame"] <= frame < landing["frame"] + RING_FRAMES:
            cv2.circle(img, px(landing["px"]), 10, WHITE, 2, cv2.LINE_AA)


# ----------------------------------------------------------------- event panel
def live_badges(rows: list[dict], frame: int) -> list[dict]:
    """Rows whose line is in the event panel at this frame: the newest MAX_BADGES, newest first."""
    live = [row for row in rows if row.get("badge") and row["frame"] <= frame < row["frame"] + BADGE_FRAMES]
    return live[::-1][:MAX_BADGES]


def kind_colour(row: dict):
    """The marker colour of a row's kind (bounce, hit, wall, serve, point; grey otherwise)."""
    return KIND.get(row.get("kind"), KIND["other"])


def panel_header(calibrated: bool) -> str:
    """The event panel's header: says once, for every line, that the leanings are uncalibrated."""
    return "Event log" if calibrated else "Event log · leanings uncalibrated"


def draw_event_panel(img: np.ndarray, rows: list[dict], frame: int, calibrated: bool,
                     stats: str | None = None) -> None:
    """The event panel: the header, the rally-stats line (padel.viz.events_data.stats_line) when inside a
    rally, then up to MAX_BADGES lines, newest on top, each after its kind's marker; none when all are empty."""
    live = live_badges(rows, frame)
    if not live and stats is None:
        return
    stats_px = PANEL_STATS_PX if stats else 0
    width = max([PANEL_MIN_WIDTH] + [text_width(row["badge"], PANEL_TEXT_SCALE) + 36 for row in live]
                + [text_width(stats, PANEL_STATS_SCALE) + 16 if stats else 0])
    top = PANEL_BOTTOM - 2 * PANEL_PAD_PX - PANEL_HEADER_PX - stats_px - PANEL_LINE_PX * len(live)
    shade(img, PANEL_LEFT, top, PANEL_LEFT + width, PANEL_BOTTOM, 0.6)
    text(img, panel_header(calibrated), (PANEL_LEFT + 8, top + PANEL_PAD_PX + 15), 0.45, (200, 200, 200), 1)
    if stats:
        text(img, stats, (PANEL_LEFT + 8, top + PANEL_PAD_PX + PANEL_HEADER_PX + 18), PANEL_STATS_SCALE, WHITE, 1)
    for i, row in enumerate(live):
        slot_top = top + PANEL_PAD_PX + PANEL_HEADER_PX + stats_px + PANEL_LINE_PX * i
        cv2.circle(img, (PANEL_LEFT + 14, slot_top + 14), 6, kind_colour(row), -1, cv2.LINE_AA)
        text(img, row["badge"], (PANEL_LEFT + 28, slot_top + 21), PANEL_TEXT_SCALE, WHITE, 1)


def draw_contact_rings(img: np.ndarray, rows: list[dict], frame: int) -> None:
    """A ring in the kind's colour at the pixel position of each badged row of the last RING_FRAMES."""
    for row in rows:
        if row.get("badge") and row.get("position_px") and row["frame"] <= frame < row["frame"] + RING_FRAMES:
            cv2.circle(img, px(row["position_px"]), 15, kind_colour(row), 2, cv2.LINE_AA)


# ----------------------------------------------------------------- frame furniture
def draw_top_strip(img: np.ndarray, words: str) -> None:
    """A dark strip across the top with one line of text."""
    shade(img, 0, 0, img.shape[1], 26, 0.65)
    text(img, words, (10, 18), 0.5, WHITE, 1)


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
        cv2.line(img, court_to_minimap(x1, y1), court_to_minimap(x2, y2), WHITE, 1, cv2.LINE_AA)
    cv2.line(img, court_to_minimap(0, NET_Y), court_to_minimap(COURT_W, NET_Y), WHITE, 2, cv2.LINE_AA)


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
    cv2.line(img, (x - half, y - half), (x + half, y + half), colour, 2, cv2.LINE_AA)
    cv2.line(img, (x - half, y + half), (x + half, y - half), colour, 2, cv2.LINE_AA)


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
        cv2.circle(img, court_to_minimap(*landing["court_m"]), LANDING_RING_PX, faded(WHITE, opacity), 1, cv2.LINE_AA)
    draw_minimap_legend(img)


def draw_minimap_legend(img: np.ndarray) -> None:
    """Under the minimap: "● players  ✕ bounces" and "○ landing (3D fit)", the symbols drawn as on the minimap.

    Right-aligned with the minimap; Hershey fonts have no ● ✕ ○ glyphs.
    """
    ox, oy = MINIMAP_ORIGIN
    right, top, scale, grey = ox + MINIMAP_SIZE[0], oy + MINIMAP_SIZE[1] + 4, 0.42, (230, 230, 230)
    width = 18 + text_width("players", scale) + 14 + 10 + text_width("bounces", scale) + 6
    left = right - width
    shade(img, left, top, right, top + 42, 0.65)
    first, second = top + 13, top + 31                      # centre heights of the two lines
    cv2.circle(img, (left + 9, first), PLAYER_DOT_PX - 1, grey, -1, cv2.LINE_AA)
    text(img, "players", (left + 18, first + 5), scale, WHITE)
    cross_x = left + 18 + text_width("players", scale) + 14
    draw_cross(img, (cross_x, first), grey)
    text(img, "bounces", (cross_x + 10, first + 5), scale, WHITE)
    cv2.circle(img, (left + 9, second), LANDING_RING_PX, grey, 1, cv2.LINE_AA)
    text(img, "landing (3D fit)", (left + 18, second + 5), scale, WHITE)


LEGEND_LINES = [
    ("ball: filled detected, hollow filled-in", BALL),
    ("bounce: green in, red out, grey abstained", BOUNCE["abstain"]),
    ("boxes: amber team A, blue team B", TEAM["team_A"]),
    ("calls calibrated on dev; abstain under 0.90", WHITE),
]


def draw_legend(img: np.ndarray) -> None:
    """A small legend in the bottom-right corner, over the sponsor boards."""
    width = max(text_width(words, 0.42) for words, _ in LEGEND_LINES) + 16
    x0, y0 = img.shape[1] - width - 8, img.shape[0] - 8 - 18 * len(LEGEND_LINES) - 6
    shade(img, x0, y0, img.shape[1] - 8, img.shape[0] - 8, 0.65)
    for i, (words, colour) in enumerate(LEGEND_LINES):
        text(img, words, (x0 + 8, y0 + 18 * (i + 1)), 0.42, colour, 1)


def draw_frame(img: np.ndarray, index: dict, events: dict, frame: int, strip: str) -> np.ndarray:
    """Every overlay of one clip frame, drawn in place on a 720p BGR image; returns the image.

    events: the clip's events.json (its "rows", whether its calls are "calibrated", its "rally_stats").
    """
    rows = events["rows"]
    draw_court(img, nearest_sample(index["court"], frame))
    players = index["players"].get(frame, [])
    draw_players(img, players)
    draw_flights(img, index["flights"], index["landings"], frame)
    draw_ball(img, index["ball"], frame)
    draw_contact_rings(img, rows, frame)
    stats = stats_line(events["rally_stats"], frame) if events.get("rally_stats") else None
    draw_event_panel(img, rows, frame, events.get("calibrated", False), stats)
    draw_top_strip(img, strip)
    draw_minimap(img, rows, players, index["landings"], frame)
    draw_legend(img)
    return img


def title_card(size: tuple[int, int], title: str, lines: list[str]) -> np.ndarray:
    """A dark card (width, height px) with a big title and smaller lines under it."""
    card = np.full((size[1], size[0], 3), 24, dtype=np.uint8)
    text(card, title, ((size[0] - text_width(title, 1.4, 2)) // 2, size[1] // 2 - 30), 1.4, WHITE, 2)
    for i, line in enumerate(lines):
        text(card, line, ((size[0] - text_width(line, 0.6)) // 2, size[1] // 2 + 20 + 30 * i), 0.6, (200, 200, 200), 1)
    return card


class VideoWriter:
    """An ffmpeg libx264 pipe for BGR frames of one size (width, height px): browser-friendly MP4.

    Like padel.io.h264.H264Writer, but with a chosen quality and keyframe
    interval: at H264Writer's fixed CRF 23 the reel would be about 24 MB,
    too close to a static host's 25 MB file limit.
    """

    def __init__(self, path: Path, size: tuple[int, int], fps: Fraction, crf: int = VIDEO_CRF):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.size = size
        self.process = subprocess.Popen(
            ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{size[0]}x{size[1]}",
             "-r", f"{fps.numerator}/{fps.denominator}", "-i", "-", "-c:v", "libx264", "-crf", str(crf),
             "-g", str(KEYFRAME_INTERVAL_FRAMES), "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(path)],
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
            raise RuntimeError("ffmpeg failed to encode the demo video")
