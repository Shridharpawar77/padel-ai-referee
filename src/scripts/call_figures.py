"""Deck figures for the calls of one split, from score_eval.py's JSON: reliability diagrams and the coverage curve.

- docs/figures/reliability_<split>.png: per call type (the serve's lands in
  box, which is its in/out; the other three serve checks pooled; serve
  legality), the share of calls whose leading answer was
  right against their mean confidence, per confidence bin, for the stored
  confidence and for the confidence if the event is real. Points are sized
  and labelled by their number of calls: the sets are small.
- docs/figures/coverage_<split>.png: accuracy against the share of calls made
  as the threshold moves (the serve calls pooled), both confidences, with the
  frozen threshold marked.

In/out on rally bounces is not scored (session F): the reviewer's in/out
answers mean in front of or behind the service line, the rule for a serve.

Colours: slots 1 and 2 of the dataviz skill's validated reference palette
(light mode); every series is named in a legend, so colour is never the only cue.

Usage:
    python src/scripts/call_figures.py --split eval [--results docs/results] [--figures docs/figures]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402  (after choosing the file-only backend)

STORED, IF_REAL = "#2a78d6", "#eb6834"
INK, MUTED, GRID = "#0b0b0b", "#52514e", "#e5e5e5"
SERVE_CHECKS = ("below_waist", "bounce_behind_line", "server_behind_line", "lands_in_box")
PANELS = {"serve lands in box (its in/out)": ("lands_in_box",), "other serve checks (3 pooled)": SERVE_CHECKS[:3],
          "serve legality": ("legality",)}
SERIES = {"stored": ("stored confidence", STORED), "if_event_real": ("confidence if the event is real", IF_REAL)}


def pooled_bins(reliability: dict, kinds: tuple[str, ...], which: str) -> list[dict]:
    """Bins of several call types merged: calls summed, confidence and share right weighted by calls."""
    merged = {}
    for kind in kinds:
        for row in reliability.get(kind, {}).get(which, []):
            m = merged.setdefault(row["low"], {"low": row["low"], "n": 0, "conf": 0.0, "right": 0.0})
            m["n"] += row["n"]
            m["conf"] += row["n"] * row["mean_confidence"]
            m["right"] += row["n"] * row["share_right"]
    return [{"n": m["n"], "mean_confidence": m["conf"] / m["n"], "share_right": m["right"] / m["n"]}
            for _, m in sorted(merged.items())]


def style(ax, title: str) -> None:
    """Recessive grid and spines, a left-aligned title."""
    ax.set_title(title, fontsize=10, loc="left", color=INK)
    ax.grid(color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.tick_params(labelsize=8, colors=MUTED)


def reliability_figure(result: dict, split: str, path: Path) -> None:
    """One panel per call group: share right against mean confidence per bin, both confidences."""
    reliability = result["report"]["reliability"]
    fig, axes = plt.subplots(1, len(PANELS), figsize=(10, 3.6), dpi=150, sharey=True)
    for ax, (title, kinds) in zip(axes, PANELS.items()):
        ax.plot([0, 1], [0, 1], color=MUTED, linewidth=1, linestyle="--", label="perfectly calibrated")
        for which, (name, colour) in SERIES.items():
            bins = pooled_bins(reliability, kinds, which)
            x, y = [b["mean_confidence"] for b in bins], [b["share_right"] for b in bins]
            ax.plot(x, y, color=colour, linewidth=2, marker="o", markersize=8, label=name)
            for b in bins:
                ax.annotate(str(b["n"]), (b["mean_confidence"], b["share_right"]), textcoords="offset points",
                            xytext=(6, -10), fontsize=7, color=MUTED)
        n = sum(b["n"] for b in pooled_bins(reliability, kinds, "stored"))
        style(ax, f"{title} (n={n})")
        ax.set_xlim(0, 1.02)
        ax.set_ylim(-0.02, 1.05)
        ax.set_xlabel("mean confidence in the leading answer", fontsize=8, color=MUTED)
    axes[0].set_ylabel("share of calls whose leading answer was right", fontsize=8, color=MUTED)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, frameon=False, fontsize=8, loc="lower center", ncol=3)
    fig.suptitle(f"Reliability of the calls ({split}); numbers are calls per bin", fontsize=11, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path)
    plt.close(fig)


def coverage_figure(result: dict, split: str, threshold: float, path: Path) -> None:
    """Accuracy against the share of calls made, all calls pooled, both confidences; the frozen threshold marked."""
    report = result["report"]
    fig, ax = plt.subplots(figsize=(6, 4), dpi=150)
    for key, (name, colour) in (("coverage", SERIES["stored"]), ("coverage_if_event_real", SERIES["if_event_real"])):
        rows = [r for r in report[key]["all calls"] if r["accuracy"] is not None]
        ax.plot([r["coverage"] for r in rows], [r["accuracy"] for r in rows], color=colour, linewidth=2,
                marker="o", markersize=5, label=name)
        frozen = next((r for r in rows if abs(r["threshold"] - threshold) < 1e-9), None)
        if frozen:
            ax.annotate(f"threshold {threshold:.2f}: {frozen['calls_made']} calls", (frozen["coverage"],
                        frozen["accuracy"]), textcoords="offset points", xytext=(8, 6), fontsize=8, color=INK)
    n = report["coverage"]["all calls"][0]["calls_made"] if report["coverage"]["all calls"] else 0
    style(ax, f"Accuracy against the share of serve calls made ({split}, {n} pooled)")
    ax.set_xlim(0, 1.05)
    ax.set_ylim(0, 1.05)
    ax.set_xlabel("share of calls made (threshold from 1.00 on the left down to 0.50, then 0: answer all)",
                  fontsize=8, color=MUTED)
    ax.set_ylabel("accuracy on the calls made", fontsize=8, color=MUTED)
    ax.legend(frameon=False, fontsize=8, loc="lower left")
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--split", choices=["dev", "eval"], required=True)
    parser.add_argument("--results", type=Path, default=Path("docs/results"))
    parser.add_argument("--figures", type=Path, default=Path("docs/figures"))
    parser.add_argument("--json", type=Path, help="score_eval.py's JSON (default <results>/eval_<split>.json)")
    args = parser.parse_args()
    result = json.loads((args.json or args.results / f"eval_{args.split}.json").read_text())
    reliability_figure(result, args.split, args.figures / f"reliability_{args.split}.png")
    coverage_figure(result, args.split, result["meta"]["threshold"], args.figures / f"coverage_{args.split}.png")
    print(f"wrote {args.figures}/reliability_{args.split}.png and coverage_{args.split}.png")


if __name__ == "__main__":
    main()
