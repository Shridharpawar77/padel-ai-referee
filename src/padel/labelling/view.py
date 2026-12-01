"""The labelling window: a scaled frame, a magnifier panel and status text, and exact click mapping.

Canvas layout, in canvas pixels:

    +-------------------------------+------------+
    | frame scaled to display_width | magnifier  |
    |                               | (4x)       |
    |                               | panel text |
    +-------------------------------+------------+
    | status and key help lines                  |
    +--------------------------------------------+

Pixel-centre convention: source pixel i covers [i, i+1) and has its centre
at coordinate i (the convention of the label files). cv2.resize maps
display pixel u to source position (u + 0.5) / scale - 0.5, so clicks are
mapped back the same way and land on the source point the display pixel
shows. Magnifier pixels map the same way with the zoom factor.
"""

from __future__ import annotations

import cv2
import numpy as np

DEFAULT_DISPLAY_WIDTH_PX = 1120     # fits a 1470-point-wide MacBook screen with the panel beside it
MAGNIFIER_SOURCE_PX = 80            # side of the source square the magnifier shows
MAGNIFIER_FACTOR = 4                # so the magnifier is 320 x 320 canvas pixels
PANEL_WIDTH_PX = MAGNIFIER_SOURCE_PX * MAGNIFIER_FACTOR
STATUS_LINE_PX = 22
STATUS_LINES = 3
TEXT_SCALE = 0.5
YELLOW, WHITE, GREEN, CYAN, RED, ORANGE = (0, 255, 255), (255, 255, 255), (0, 220, 0), (255, 255, 0), (0, 0, 255), (0, 165, 255)


def display_to_source(u: float, v: float, scale: float) -> tuple[float, float]:
    """Display pixel (u, v) -> source pixel position, for a frame resized by `scale`."""
    return (u + 0.5) / scale - 0.5, (v + 0.5) / scale - 0.5


def source_to_display(x: float, y: float, scale: float) -> tuple[float, float]:
    """Source pixel position -> display pixel position (inverse of display_to_source)."""
    return (x + 0.5) * scale - 0.5, (y + 0.5) * scale - 0.5


def magnifier_origin(centre: tuple[float, float], frame_shape: tuple[int, ...],
                     size: int = MAGNIFIER_SOURCE_PX) -> tuple[int, int]:
    """Top-left source pixel of the magnified square around `centre`, kept inside the frame."""
    height, width = frame_shape[:2]
    x0 = int(round(centre[0])) - size // 2
    y0 = int(round(centre[1])) - size // 2
    return min(max(x0, 0), width - size), min(max(y0, 0), height - size)


def magnifier_to_source(mu: float, mv: float, origin: tuple[int, int],
                        factor: int = MAGNIFIER_FACTOR) -> tuple[float, float]:
    """Magnifier pixel (mu, mv) -> source pixel position (nearest-neighbour zoom by `factor`)."""
    return origin[0] + (mu + 0.5) / factor - 0.5, origin[1] + (mv + 0.5) / factor - 0.5


def source_to_magnifier(x: float, y: float, origin: tuple[int, int],
                        factor: int = MAGNIFIER_FACTOR) -> tuple[float, float]:
    """Source pixel position -> magnifier pixel position (inverse of magnifier_to_source)."""
    return (x - origin[0] + 0.5) * factor - 0.5, (y - origin[1] + 0.5) * factor - 0.5


class FrameView:
    """Holds the display scale and the magnifier's centre, and draws the canvas.

    Real state: the magnifier follows the mouse while it is over the frame
    and stays put while the mouse is over the panel, so the labeller can move
    into the magnifier and click there for sub-pixel precision.
    """

    def __init__(self, frame_width: int, frame_height: int, display_width: int = DEFAULT_DISPLAY_WIDTH_PX):
        self.frame_shape = (frame_height, frame_width)
        self.display_size = (display_width, round(frame_height * display_width / frame_width))
        self.magnifier_centre = (frame_width / 2, frame_height / 2)
        self.set_zoom(1, self.magnifier_centre)

    def set_zoom(self, zoom: int, centre: tuple[float, float]) -> None:
        """Show the whole frame (zoom 1) or a 1/zoom-size region around `centre` (source px)."""
        height, width = self.frame_shape
        view_width, view_height = width // zoom, height // zoom
        x0 = min(max(round(centre[0] - view_width / 2), 0), width - view_width)
        y0 = min(max(round(centre[1] - view_height / 2), 0), height - view_height)
        self.zoom, self.view_origin, self.view_size = zoom, (x0, y0), (view_width, view_height)
        self.scale = self.display_size[0] / view_width

    def origin(self) -> tuple[int, int]:
        """Top-left source pixel of the magnifier."""
        return magnifier_origin(self.magnifier_centre, self.frame_shape)

    def display_point_to_source(self, u: float, v: float) -> tuple[float, float]:
        """Display pixel -> source position, through the zoomed view's origin."""
        x, y = display_to_source(u, v, self.scale)
        return self.view_origin[0] + x, self.view_origin[1] + y

    def canvas_to_source(self, u: int, v: int) -> tuple[float, float] | None:
        """Source position under canvas pixel (u, v): in the frame, in the magnifier, or None.

        Edge pixels map up to half a source pixel outside [0, width - 1]
        (pixel centres are at whole numbers), so positions are clamped into
        the frame: the label files only accept positions inside it.
        """
        width, height = self.display_size
        if 0 <= u < width and 0 <= v < height:
            return self.clamp_to_frame(self.display_point_to_source(u, v))
        if width <= u < width + PANEL_WIDTH_PX and 0 <= v < PANEL_WIDTH_PX:
            return self.clamp_to_frame(magnifier_to_source(u - width, v, self.origin()))
        return None

    def clamp_to_frame(self, xy: tuple[float, float]) -> tuple[float, float]:
        """Keep a source position inside [0, width - 1] x [0, height - 1]."""
        height, width = self.frame_shape
        return min(max(xy[0], 0.0), width - 1.0), min(max(xy[1], 0.0), height - 1.0)

    def on_mouse_move(self, u: int, v: int) -> None:
        """Move the magnifier to the mouse while the mouse is over the frame."""
        width, height = self.display_size
        if 0 <= u < width and 0 <= v < height:
            self.magnifier_centre = self.display_point_to_source(u, v)

    def to_display(self, x: float, y: float) -> tuple[int, int]:
        """Source position -> integer display pixel, for drawing."""
        u, v = source_to_display(x - self.view_origin[0], y - self.view_origin[1], self.scale)
        return round(u), round(v)

    def to_magnifier(self, x: float, y: float) -> tuple[int, int]:
        """Source position -> integer magnifier pixel, for drawing."""
        u, v = source_to_magnifier(x, y, self.origin())
        return round(u), round(v)

    def scaled_frame(self, frame: np.ndarray) -> np.ndarray:
        """The visible region of the frame (all of it at zoom 1) resized to the display size."""
        (x0, y0), (width, height) = self.view_origin, self.view_size
        interpolation = cv2.INTER_AREA if self.scale < 1 else cv2.INTER_LINEAR
        return cv2.resize(frame[y0:y0 + height, x0:x0 + width], self.display_size, interpolation=interpolation)

    def magnifier(self, frame: np.ndarray) -> np.ndarray:
        """The magnified square with a crosshair at the magnifier centre."""
        x0, y0 = self.origin()
        crop = frame[y0:y0 + MAGNIFIER_SOURCE_PX, x0:x0 + MAGNIFIER_SOURCE_PX]
        zoom = cv2.resize(crop, None, fx=MAGNIFIER_FACTOR, fy=MAGNIFIER_FACTOR, interpolation=cv2.INTER_NEAREST)
        cv2.drawMarker(zoom, self.to_magnifier(*self.magnifier_centre), YELLOW, cv2.MARKER_CROSS, 24, 1)
        return zoom

    def draw_mark(self, display: np.ndarray, zoom: np.ndarray, xy: tuple[float, float],
                  colour: tuple, radius: int) -> None:
        """A hollow circle at a source position on both the scaled frame and the magnifier."""
        cv2.circle(display, self.to_display(*xy), radius, colour, 1, cv2.LINE_AA)
        cv2.circle(zoom, self.to_magnifier(*xy), radius * MAGNIFIER_FACTOR // 2, colour, 1, cv2.LINE_AA)

    def compose(self, display: np.ndarray, zoom: np.ndarray, panel_lines: list[str],
                status_lines: list[str]) -> np.ndarray:
        """Put the scaled frame, the magnifier, panel text and status lines on one canvas."""
        width, height = self.display_size
        canvas_height = max(height, PANEL_WIDTH_PX + STATUS_LINE_PX * len(panel_lines)) + STATUS_LINE_PX * STATUS_LINES
        canvas = np.zeros((canvas_height, width + PANEL_WIDTH_PX, 3), np.uint8)
        canvas[:height, :width] = display
        canvas[:PANEL_WIDTH_PX, width:] = zoom
        for i, line in enumerate(panel_lines):
            put_text(canvas, line, (width + 6, PANEL_WIDTH_PX + STATUS_LINE_PX * (i + 1)), WHITE)
        status_top = canvas_height - STATUS_LINE_PX * STATUS_LINES
        for i, line in enumerate(status_lines[:STATUS_LINES]):
            put_text(canvas, line, (6, status_top + STATUS_LINE_PX * (i + 1) - 6), YELLOW)
        return canvas


def put_text(image: np.ndarray, text: str, origin: tuple[int, int], colour: tuple) -> None:
    """Anti-aliased text with a dark outline, readable on any background."""
    cv2.putText(image, text, origin, cv2.FONT_HERSHEY_SIMPLEX, TEXT_SCALE, (0, 0, 0), 3, cv2.LINE_AA)
    cv2.putText(image, text, origin, cv2.FONT_HERSHEY_SIMPLEX, TEXT_SCALE, colour, 1, cv2.LINE_AA)
