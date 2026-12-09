"""Choose the ball bake-off stretches by a fixed rule, before any ball model sees them.

The rule (also written into bakeoff_stretches.json):
  - candidate shots last at least 6 s;
  - a stretch is 120 frames (about 4 s), starting 1 s after its shot starts;
  - the whole stretch lies in one dev block (src/configs/splits.yaml);
  - candidates are ranked by the zero-shot p_live, highest first, one stretch per shot;
  - to spread over as many dev blocks as possible, the best candidate of each
    not-yet-used block is taken first, then the rest by rank;
  - the first 3 picked are the main stretches, the next 2 are backups.
"""

from __future__ import annotations

from fractions import Fraction

from padel.splits import block_for_frame, split_for_span

STRETCH_FRAMES = 120
MIN_SHOT_SECONDS = 6.0
START_OFFSET_SECONDS = 1.0
LABEL_STEP = 3          # label every 3rd frame: consecutive frames 33 ms apart add little
N_MAIN, N_BACKUP = 3, 2

RULE_TEXT = (f"Shots of at least {MIN_SHOT_SECONDS:g} s, ranked by zero-shot p_live. One {STRETCH_FRAMES}-frame "
             f"stretch per shot, starting {START_OFFSET_SECONDS:g} s after the shot starts, wholly inside one dev "
             f"block. The best candidate of each unused dev block first, then the rest by p_live. The first "
             f"{N_MAIN} are main, the next {N_BACKUP} backups. Label every {LABEL_STEP}rd frame.")


def candidate_stretches(shots: list[dict], p_live: dict[int, float], fps: Fraction) -> list[dict]:
    """Every eligible stretch, one per shot, sorted by p_live (highest first, then shot_id)."""
    offset = round(START_OFFSET_SECONDS * fps)
    candidates = []
    for shot in shots:
        if (shot["end_frame"] - shot["start_frame"]) / fps < MIN_SHOT_SECONDS:
            continue
        start = shot["start_frame"] + offset
        end = start + STRETCH_FRAMES
        if end > shot["end_frame"] or split_for_span(start, end) != "dev":
            continue
        candidates.append({"shot_id": shot["shot_id"], "start_frame": start, "end_frame": end,
                           "p_live": p_live[shot["shot_id"]], "block": block_for_frame(start)})
    return sorted(candidates, key=lambda c: (-c["p_live"], c["shot_id"]))


def pick_stretches(shots: list[dict], p_live: dict[int, float], fps: Fraction) -> list[dict]:
    """Pick N_MAIN + N_BACKUP stretches in the contract format (end_frame exclusive)."""
    candidates = candidate_stretches(shots, p_live, fps)
    picked, used_blocks = [], set()
    for c in candidates:                      # first pass: one per dev block
        if c["block"] not in used_blocks and len(picked) < N_MAIN + N_BACKUP:
            picked.append(c)
            used_blocks.add(c["block"])
    for c in candidates:                      # second pass: fill by rank
        if c not in picked and len(picked) < N_MAIN + N_BACKUP:
            picked.append(c)
    return [{"stretch_id": f"s{k + 1}", "shot_id": c["shot_id"], "start_frame": c["start_frame"],
             "end_frame": c["end_frame"], "label_frames": list(range(c["start_frame"], c["end_frame"], LABEL_STEP)),
             "backup": k >= N_MAIN, "p_live": c["p_live"], "dev_block": c["block"]}
            for k, c in enumerate(picked)]
