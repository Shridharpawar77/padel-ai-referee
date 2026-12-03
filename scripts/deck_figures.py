"""Deck figures that are copies of QA stills, and the per-surface precision and recall plot (eval).

Each figure is at most MAX_WIDTH_PX wide and MAX_BYTES on disk (JPEG
quality stepped down until it fits). Sources:
- an eval demo still with every overlay (demo/qa/e/, scripts/render_demo_video.py);
- the court fit and the camera's walls on eval shot 18 (data/qa/events/camera/, C2);
- one rally's flights from above and from the side (dev shot 80, C3's QA);
- per-surface precision and recall with 95% intervals, from docs/results/eval.json.

Usage:
    python scripts/deck_figures.py
"""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402  (after choosing the file-only backend)
import numpy as np  # noqa: E402

FIGURES = Path("docs/figures")
MAX_WIDTH_PX = 1600
MAX_BYTES = 300 * 1000
COPIES = {
    "demo_still_eval_shot_018.jpg": Path("demo/qa/e/shot_018_0439.jpg"),
    "court_and_walls_shot_018.jpg": Path("data/qa/events/camera/shot_018.jpg"),
    "flights_from_above_and_side_shot_080.jpg": Path("data/qa/events/c3/flights_views_shot_080.png"),
}
SURFACES = ("floor", "glass", "mesh", "net")
COLOURS = {"precision": "#2a78d6", "recall": "#eb6834"}   # dataviz reference palette slots 1 and 2


def save_small(image: np.ndarray, path: Path) -> None:
    """Write a JPEG no wider than MAX_WIDTH_PX and no larger than MAX_BYTES."""
    if image.shape[1] > MAX_WIDTH_PX:
        scale = MAX_WIDTH_PX / image.shape[1]
        image = cv2.resize(image, (MAX_WIDTH_PX, int(image.shape[0] * scale)), interpolation=cv2.INTER_AREA)
    for quality in range(90, 40, -5):
        ok, data = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, quality])
        if ok and len(data) <= MAX_BYTES:
            path.write_bytes(data.tobytes())
            return
    raise RuntimeError(f"{path}: cannot fit {MAX_BYTES} bytes")


def per_surface_figure(result: dict, path: Path) -> None:
    """Two panels (asserted contacts, every candidate): precision and recall per surface with 95% intervals."""
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8), dpi=150, sharey=True)
    report = result["report"]
    for ax, (key, title) in zip(axes, (("bounces", "asserted (P(real) >= 0.5)"),
                                       ("bounces_all_candidates", "every logged candidate"))):
        x = np.arange(len(SURFACES))
        for k, measure in enumerate(("precision", "recall")):
            stats = [report[key]["per_surface"][s][measure] for s in SURFACES]
            values = [s["value"] or 0.0 for s in stats]
            low = [v - (s["ci95"][0] if s["ci95"] else v) for v, s in zip(values, stats)]
            high = [(s["ci95"][1] if s["ci95"] else v) - v for v, s in zip(values, stats)]
            xs = x + (k - 0.5) * 0.38
            ax.bar(xs, values, width=0.36, color=COLOURS[measure], label=measure)
            ax.errorbar(xs, values, yerr=[low, high], fmt="none", ecolor="#333333", capsize=3, linewidth=1)
            for xi, s in zip(xs, stats):
                ax.text(xi, -0.08, f"{s['numerator']}/{s['denominator']}", ha="center", fontsize=7, color="#52514e")
        labelled = [report[key]["per_surface"][s]["labelled"] for s in SURFACES]
        ax.set_xticks(x, [f"{s}\n({n} labelled)" for s, n in zip(SURFACES, labelled)], fontsize=8)
        ax.set_ylim(-0.12, 1.05)
        ax.set_title(title, fontsize=10, loc="left")
        ax.grid(axis="y", color="#e5e5e5")
        ax.set_axisbelow(True)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
    axes[0].set_ylabel("share, with 95% interval over rallies", fontsize=8)
    axes[0].legend(frameon=False, fontsize=8, loc="upper right")
    rallies = result["report"]["label_counts"]["rallies"]
    fig.suptitle(f"Bounce detection per surface (eval, {rallies} rallies; missed bounces added on a second look)",
                 fontsize=10, x=0.01, ha="left")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


DEPTH_BAND_M = 0.8          # C3: depth along the camera's line of sight is known to about 0.8 m
SIDE_KIND_COLOURS = {"bounce": "#ff6ec7", "hit": "#d4a600", "wall": "#00a5cc"}   # the event log's kinds, darkened


def side_view_figure(clip_id: str, path: Path) -> None:
    """The page's side view for a whole clip: every fitted flight as a 0.8 m band, contacts at their 3D point."""
    overlay = json.loads(Path(f"demo/data/{clip_id}/overlay.json").read_text())
    rows = json.loads(Path(f"demo/data/{clip_id}/events.json").read_text())["rows"]
    fig, ax = plt.subplots(figsize=(10, 4), dpi=150)
    ax.plot([0, 20], [0, 0], color="#333333", linewidth=2)
    ax.plot([10, 10], [0, 0.92], color="#777777", linewidth=3)
    for y in (0, 20):
        ax.plot([y, y], [0, 3], color="#00a5cc", linewidth=4)
        ax.plot([y, y], [3, 4], color="#d63384", linewidth=4)
    points_per_m = 72 * 10 / 21              # figure points per metre along the court (10 in for about 21 m)
    for k, flight in enumerate(overlay["flights"], start=1):
        ys, zs = zip(*[(p[1], p[2]) for p in flight["points_m"]])
        ax.plot(ys, zs, color="#ffcf33", linewidth=DEPTH_BAND_M * points_per_m, alpha=0.35, solid_capstyle="round")
        ax.plot(ys, zs, color="#b08800", linewidth=1.2)
        top = flight["points_m"][flight["apex_index"]]
        ax.annotate(str(k), (top[1], top[2]), textcoords="offset points", xytext=(0, 5), ha="center", fontsize=7)
    flight_list(ax, overlay["flights"])
    for row in rows:
        point = side_point(row, overlay["flights"])
        if row["kind"] in SIDE_KIND_COLOURS and point:
            ax.scatter(*point, s=40, facecolors="none", edgecolors=SIDE_KIND_COLOURS[row["kind"]], linewidths=1.8)
    for kind, colour in SIDE_KIND_COLOURS.items():
        ax.scatter([], [], s=40, facecolors="none", edgecolors=colour, linewidths=1.8, label=kind)
    ax.set_xlim(-0.5, 20.5)
    ax.set_ylim(-0.3, 8)
    ax.set_aspect("equal")
    ax.set_xlabel("court length (m), camera end on the left", fontsize=8)
    ax.set_ylabel("height (m)", fontsize=8)
    ax.set_title(f"Side view of the fitted flights, {clip_id} (eval); band = 0.8 m depth uncertainty, gaps = no fit",
                 fontsize=9, loc="left")
    ax.legend(frameon=False, fontsize=7, loc="upper right", bbox_to_anchor=(1.0, 0.8), ncol=3)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def flight_list(ax, flights: list[dict]) -> None:
    """The flights' labels (padel.viz.overlay_data.flight_numbers), numbered as at their highest points, in two
    columns above the flights: labels at the tops themselves would overlap where flights peak near the net."""
    lines = [f"{k}: {flight['label']}" for k, flight in enumerate(flights, start=1)]
    half = (len(lines) + 1) // 2
    ax.text(0.0, 7.8, "Each flight: speed just after the contact that started it · highest point "
            "(\"uncertain\" where the fit's own uncertainty is 15% or more)", fontsize=7, va="top", color="#333333")
    for column, chunk in enumerate((lines[:half], lines[half:])):
        ax.text(0.3 + 6.5 * column, 7.3, "\n".join(chunk), fontsize=7, va="top", color="#333333")


def side_point(row: dict, flights: list[dict]) -> tuple[float, float] | None:
    """A contact's (y, z) as the page places it: its 3D point, a floor bounce on the floor, else the flight."""
    court = row.get("court_m")
    if court and len(court) == 3:
        return court[1], court[2]
    if court and row.get("surface") == "floor":
        return court[1], 0.0
    for f in flights:
        if f["first"] <= row["frame"] <= f["last"]:
            p = f["points_m"][row["frame"] - f["first"]]
            return p[1], p[2]
    return None


def main() -> None:
    FIGURES.mkdir(parents=True, exist_ok=True)
    for name, source in COPIES.items():
        save_small(cv2.imread(str(source)), FIGURES / name)
    per_surface_figure(json.loads(Path("docs/results/eval.json").read_text()), FIGURES / "per_surface_eval.png")
    side_view_figure("shot_018", FIGURES / "side_view_eval_shot_018.png")
    for path in sorted(FIGURES.iterdir()):
        image = cv2.imread(str(path))
        size = path.stat().st_size
        flag = "" if size <= MAX_BYTES and (image is None or image.shape[1] <= MAX_WIDTH_PX) else "  TOO BIG"
        print(f"{path.name}: {size // 1000} KB, {None if image is None else image.shape[1]} px wide{flag}")


if __name__ == "__main__":
    main()
