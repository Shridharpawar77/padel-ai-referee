"""A whole clip's side view as a still (matplotlib): the deck figure and session G's before/after QA stills.

"before" draws every fitted flight as session E's page did (a band 0.8 m
wide, the depth uncertainty); "after" draws the page's session G side view:
flights that passed the physics checks solid, inferred arcs dashed, failed
flights left out (padel.viz.side_view). Court length across (camera end on
the left), height up, both in metres.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402  (after choosing the file-only backend)

DEPTH_BAND_M = 0.8           # C3: depth along the camera's line of sight is known to about 0.8 m
POINTS_PER_M = 72 * 10 / 21  # figure points per metre along the court (10 in for about 21 m)
KIND_COLOURS = {"bounce": "#ff6ec7", "hit": "#d4a600", "wall": "#00a5cc"}   # the event log's kinds, darkened
FLIGHT, INFERRED = "#b08800", "#b08800"
SERVICE_Y_M = (3.05, 16.95)  # 6.95 m either side of the net
NET_POST_M, NET_CENTRE_M = 0.92, 0.88


def draw_court(ax) -> None:
    """Floor, service-line ticks, the net (post and centre tape), and both back walls (glass 3 m, mesh to 4 m)."""
    ax.plot([0, 20], [0, 0], color="#333333", linewidth=2)
    for y in SERVICE_Y_M:
        ax.plot([y, y], [0, 0.15], color="#333333", linewidth=1.5)
    ax.plot([10, 10], [0, NET_POST_M], color="#999999", linewidth=1.5)
    ax.plot([9.75, 10.25], [NET_CENTRE_M, NET_CENTRE_M], color="#333333", linewidth=2.5)
    for y in (0, 20):
        ax.plot([y, y], [0, 3], color="#00a5cc", linewidth=4)
        ax.plot([y, y], [3, 4], color="#d63384", linewidth=4)


def passed(overlay: dict, i: int) -> bool:
    """Did flight i pass the side view's checks? (Data built before session G has none: every flight passes.)"""
    side = overlay.get("side_view")
    return side is None or not side["checks"][i]["failed"]


def draw_paths(ax, overlay: dict, checked: bool) -> None:
    """The flights (as E drew them, or only those that passed) and, when checked, the inferred arcs."""
    for i, flight in enumerate(overlay["flights"]):
        ys, zs = zip(*[(p[1], p[2]) for p in flight["points_m"]])
        if not checked:
            ax.plot(ys, zs, color="#ffcf33", linewidth=DEPTH_BAND_M * POINTS_PER_M, alpha=0.35,
                    solid_capstyle="round")
            ax.plot(ys, zs, color=FLIGHT, linewidth=1.2)
        elif passed(overlay, i):
            ax.plot(ys, zs, color=FLIGHT, linewidth=2)
            if overlay["side_view"]["checks"][i].get("midair_start"):      # session H: picked up mid-air
                ax.scatter(ys[0], zs[0], s=22, facecolors="none", edgecolors=FLIGHT, linewidths=1.4, zorder=3)
    for arc in overlay["side_view"]["inferred"] if checked else []:
        ys, zs = zip(*[(p[1], p[2]) for p in arc["points_m"]])
        ax.plot(ys, zs, color=INFERRED, linewidth=1.5, linestyle=(0, (4, 3)))


def contact_point(row: dict, overlay: dict, checked: bool) -> tuple[float, float] | None:
    """A contact's (y, z): its 3D point, a floor bounce on the floor, else a (passing, when checked) flight."""
    court = row.get("court_m")
    if court and len(court) == 3:
        return court[1], court[2]
    if court and row.get("surface") == "floor":
        return court[1], 0.0
    for i, f in enumerate(overlay["flights"]):
        if f["first"] <= row["frame"] <= f["last"] and (not checked or passed(overlay, i)):
            p = f["points_m"][row["frame"] - f["first"]]
            return p[1], p[2]
    return None


def side_still(overlay: dict, rows: list[dict], title: str, path: Path, checked: bool) -> None:
    """Write one clip's side view (every flight over the whole clip) as a PNG."""
    fig, ax = plt.subplots(figsize=(10, 4), dpi=150)
    draw_side(ax, overlay, rows, title, checked)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def draw_side(ax, overlay: dict, rows: list[dict], title: str, checked: bool) -> None:
    """One clip's side view on a matplotlib axis: court, paths, contacts, legend and title."""
    draw_court(ax)
    draw_paths(ax, overlay, checked)
    for row in rows:
        point = contact_point(row, overlay, checked)
        if row.get("kind") in KIND_COLOURS and point:
            ax.scatter(*point, s=40, facecolors="none", edgecolors=KIND_COLOURS[row["kind"]], linewidths=1.8)
    for kind, colour in KIND_COLOURS.items():
        ax.scatter([], [], s=40, facecolors="none", edgecolors=colour, linewidths=1.8, label=kind)
    if checked:
        ax.plot([], [], color=FLIGHT, linewidth=2, label="fitted, passed the checks")
        ax.plot([], [], color=INFERRED, linewidth=1.5, linestyle=(0, (4, 3)), label="inferred, no detections")
        ax.scatter([], [], s=22, facecolors="none", edgecolors=FLIGHT, linewidths=1.4,
                   label="hollow circle: the tracker picks the ball up here, not at a logged contact")
    ax.set_xlim(-0.5, 20.5)
    ax.set_ylim(-0.3, 8)
    ax.set_aspect("equal")
    ax.set_xlabel("court length (m), camera end on the left", fontsize=8)
    ax.set_ylabel("height (m)", fontsize=8)
    ax.set_title(title, fontsize=9, loc="left")
    ax.legend(frameon=False, fontsize=7, loc="upper right", ncol=3)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
