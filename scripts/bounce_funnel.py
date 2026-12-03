"""Where each labelled bounce was lost, near half and far half apart (padel.evaluation.bounce_funnel).

For one split's finished labelled rallies: was the ball among WASB's raw
peaks at the bounce, among TrackNetV3's, in the final track; was a contact
candidate found within 3 frames; was its type right; was the in/out right.
Writes a JSON, a markdown funnel table and a figure for the deck.

Run on eval only after the freeze (it reads labels/eval/): it changes nothing.

Usage:
    python scripts/bounce_funnel.py --split dev [--labels-dir labels] [--derived data/derived]
                                    [--rallies data/derived/events/rallies] [--out docs/results/bounce_funnel_dev]
                                    [--figure docs/figures/bounce_funnel_dev.png]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402  (after choosing the file-only backend)

from padel.evaluation.bounce_funnel import (CHAIN, FUNNEL_FRAMES, FUNNEL_PX, STAGES, funnel_rows,  # noqa: E402
                                           funnel_table, half_disagreements)
from padel.events.shot_contacts import contacts_path, track_path  # noqa: E402
from padel.io.ball_candidates import read_candidates  # noqa: E402
from padel.io.ball_tracks import read_track  # noqa: E402
from padel.io.derived import ball_model_name, derived_dir, load_court_samples, set_derived_dir, shot_name  # noqa: E402
from padel.io.event_log import RallyLog  # noqa: E402
from padel.io.labels import load_rallies  # noqa: E402

STAGE_NAMES = {"wasb_peak": "WASB raw peak", "tracknet_peak": "TrackNetV3 raw peak", "in_track": "in the final track",
               "candidate": "contact candidate (±3 frames)", "type_right": "type right", "in_out_right": "in/out right"}
# Slots 1 and 2 of the dataviz skill's validated categorical palette (light mode): near blue, far orange.
HALF_COLOURS = {"near": "#2a78d6", "far": "#eb6834"}


def peaks_of(model: str, shot_id: int) -> dict:
    """A model's raw peaks for a shot ({frame: [(x, y, score)]}), empty if it never ran there."""
    path = derived_dir() / "ball" / model / shot_name(shot_id, ".csv")
    return read_candidates(path) if path.exists() else {}


def shot_data_reader(rallies_dir: Path):
    """shot_data(shot_id) for the funnel: both models' peaks, the track, the candidates and the logged events."""
    ball_model = ball_model_name()

    def shot_data(shot_id: int) -> dict:
        track = track_path(shot_id, ball_model)
        log = rallies_dir / shot_name(shot_id, ".json")
        return {"wasb": peaks_of("wasb_tennis", shot_id), "tracknet": peaks_of("tracknetv3", shot_id),
                "track": read_track(track) if track.exists() else None,
                "contacts": json.loads(contacts_path(shot_id).read_text())["contacts"]
                if contacts_path(shot_id).exists() else [],
                "events": RallyLog.from_json(log.read_text()).contacts() if log.exists() else [],
                "court": load_court_samples(shot_id)}
    return shot_data


def markdown(table: dict, split: str, unfinished: int, disagreements: dict) -> str:
    """The funnel as a table per half: yes / asked per stage, and where bounces were lost."""
    lines = [f"# Where each labelled bounce was lost ({split})", "",
             f"Labelled bounces (floor, glass, mesh, net) of finished {split} rallies ({unfinished} unfinished rallies "
             f"left out). A peak or track point counts within {FUNNEL_PX:.0f} px of the labelled ball, within "
             f"±{FUNNEL_FRAMES} frame. Each cell: yes / asked (a stage is not asked when the label has no pixel, or, "
             "for in/out, when it is not a floor bounce labelled in or out).", "",
             "A bounce's half comes from its labelled pixel through the shot's homography, not from the label's "
             "side (the pipeline's own guess, which the review page could not correct). The two disagree on "
             f"{disagreements['disagree']} of {disagreements['compared']} near or far bounces. A wall contact is "
             "above the floor, so a near one high up can map to the far half.", "",
             "| Stage | " + " | ".join(table) + " |", "| --- " * (len(table) + 1) + "|"]
    lines += [f"| {STAGE_NAMES[s]} | " + " | ".join(f"{t['yes'][s]} / {t['asked'][s]}" for t in table.values()) + " |"
              for s in STAGES]
    lines += ["", "**Lost at** (the first stage of the chain WASB peak, track, candidate, type, in/out that said no):",
              "", "| Lost at | " + " | ".join(table) + " |", "| --- " * (len(table) + 1) + "|"]
    lines += [f"| {STAGE_NAMES[s]} | " + " | ".join(str(t["lost_at"][s]) for t in table.values()) + " |" for s in CHAIN]
    lines += ["| kept to the end | " + " | ".join(str(t["kept_to_the_end"]) for t in table.values()) + " |",
              "| bounces | " + " | ".join(str(t["bounces"]) for t in table.values()) + " |", ""]
    return "\n".join(lines)


def figure(table: dict, split: str, path: Path) -> None:
    """Horizontal bars: per stage, the share of near and far bounces that passed it (yes / asked), labelled."""
    stages = list(STAGES)[::-1]
    fig, ax = plt.subplots(figsize=(8, 4.2), dpi=150)
    height = 0.38
    for k, half in enumerate(("near", "far")):
        shares = [table[half]["yes"][s] / table[half]["asked"][s] if table[half]["asked"][s] else 0.0 for s in stages]
        y = [i + (0.5 - k) * (height + 0.02) for i in range(len(stages))]
        ax.barh(y, shares, height=height, color=HALF_COLOURS[half], label=f"{half} half ({table[half]['bounces']})")
        for yi, s, share in zip(y, stages, shares):
            ax.text(share + 0.01, yi, f"{table[half]['yes'][s]}/{table[half]['asked'][s]}", va="center", fontsize=8,
                    color="#333333")
    ax.set_yticks(range(len(stages)), [STAGE_NAMES[s] for s in stages], fontsize=9)
    ax.set_xlim(0, 1.12)
    ax.set_xlabel("share of labelled bounces that passed the stage", fontsize=9)
    ax.set_title(f"Where labelled bounces were lost ({split})", fontsize=11, loc="left")
    ax.grid(axis="x", color="#e5e5e5", linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.legend(frameon=False, fontsize=9, loc="lower right", bbox_to_anchor=(1.0, 1.0), ncol=2)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--split", choices=["dev", "eval"], required=True)
    parser.add_argument("--labels-dir", type=Path, default=Path("labels"))
    parser.add_argument("--derived", type=Path, default=Path("data/derived"))
    parser.add_argument("--rallies", type=Path, help="rally logs (default <derived>/events/rallies)")
    parser.add_argument("--out", type=Path, help="JSON and markdown path without suffix")
    parser.add_argument("--figure", type=Path, help="PNG for the deck")
    args = parser.parse_args()
    set_derived_dir(args.derived)
    rallies = load_rallies(args.labels_dir / args.split / "rallies.json")["rallies"]
    rows = funnel_rows(rallies, shot_data_reader(args.rallies or args.derived / "events" / "rallies"))
    table = funnel_table(rows)
    unfinished = sum(r["end_frame"] is None for r in rallies)
    out = args.out or Path("docs/results") / f"bounce_funnel_{args.split}"
    out.parent.mkdir(parents=True, exist_ok=True)
    disagreements = half_disagreements(rows)
    out.with_suffix(".json").write_text(json.dumps({"split": args.split, "unfinished_rallies": unfinished,
                                                    "half_vs_label_side": disagreements, "table": table,
                                                    "bounces": rows}, indent=1) + "\n")
    out.with_suffix(".md").write_text(markdown(table, args.split, unfinished, disagreements))
    figure(table, args.split, args.figure or Path("docs/figures") / f"bounce_funnel_{args.split}.png")
    print(f"{len(rows)} labelled bounces; wrote {out}.json, .md and the figure")


if __name__ == "__main__":
    main()
