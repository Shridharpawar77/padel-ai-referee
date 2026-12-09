"""Deck figures that are copies of QA stills, and the per-surface precision and recall plot (eval).

Each figure is at most MAX_WIDTH_PX wide and MAX_BYTES on disk (JPEG
quality stepped down until it fits). Sources:
- an eval demo still with every overlay (src/demo/qa/g/, src/scripts/render_demo_video.py: session G's clean ball);
- the court fit and the camera's walls on eval shot 18 (data/qa/events/camera/, C2);
- one rally's flights from above and from the side (dev shot 80, C3's QA);
- per-surface precision and recall with 95% intervals, from docs/results/eval.json.

Usage:
    python src/scripts/deck_figures.py
"""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402  (after choosing the file-only backend)
import numpy as np  # noqa: E402

from padel.viz.side_figure import draw_side, passed  # noqa: E402

FIGURES = Path("docs/figures")
MAX_WIDTH_PX = 1600
MAX_BYTES = 300 * 1000
COPIES = {
    "demo_still_eval_shot_018.jpg": Path("src/demo/qa/h3_render/shot_018_0439.jpg"),   # session H3's ball, 1080p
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


def side_view_figure(clip_id: str, path: Path) -> None:
    """The page's side view for a whole clip (session G): flights that passed the physics checks solid and
    numbered at their highest points with their labels listed above, inferred arcs dashed, failed flights left
    out (padel.viz.side_figure)."""
    overlay = json.loads(Path(f"src/demo/data/{clip_id}/overlay.json").read_text())
    rows = json.loads(Path(f"src/demo/data/{clip_id}/events.json").read_text())["rows"]
    counts = overlay["side_view"]["counts"]
    fig, ax = plt.subplots(figsize=(10, 4.6), dpi=150)
    arcs = f"{counts['inferred']} inferred arc" + ("" if counts["inferred"] == 1 else "s")
    title = (f"Side view, {clip_id} (eval): {counts['drawn']} of {counts['flights']} fitted flights pass the physics "
             f"checks ({counts.get('drawn_midair', 0)} picked up mid-air), {counts['hidden']} hidden; {arcs} dashed")
    draw_side(ax, overlay, rows, title, checked=True)
    ax.legend(frameon=False, fontsize=7, loc="upper right", bbox_to_anchor=(1.0, 0.78), ncol=3)   # under the list
    drawn = [f for i, f in enumerate(overlay["flights"]) if passed(overlay, i)]
    for k, flight in enumerate(drawn, start=1):
        top = flight["points_m"][flight["apex_index"]]
        ax.annotate(str(k), (top[1], top[2]), textcoords="offset points", xytext=(0, 5), ha="center", fontsize=7)
    flight_list(ax, drawn)
    ax.set_ylim(-0.3, 9)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def flight_list(ax, flights: list[dict]) -> None:
    """The flights' labels (padel.viz.overlay_data.flight_numbers), numbered as at their highest points, above
    the flights: labels at the tops themselves would overlap where flights peak near the net."""
    lines = [f"{k}: {flight['label']}" for k, flight in enumerate(flights, start=1)]
    ax.text(0.0, 8.9, "Each drawn flight: speed just after the contact that started it · highest point "
            "(\"uncertain\" where the fit's own uncertainty is 15% or more)", fontsize=7, va="top", color="#333333")
    ax.text(0.3, 8.4, "   ".join(lines), fontsize=7, va="top", color="#333333")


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
