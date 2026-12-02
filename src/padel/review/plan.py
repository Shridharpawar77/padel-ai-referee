"""What Thursday's review covers, chosen by rule from the shot list alone, before any pipeline output is looked at.

- Part 1: every shot.
- Part 2: rallies. The pool is every shot at least MIN_RALLY_SECONDS long
  that sits inside one dev/eval block. Each split gets its own random order
  (fixed seed), spread over blocks: shots are shuffled within each block,
  the blocks are shuffled, then shots are taken from the blocks in turn.
  The page takes, in that order, the first shots the reviewer confirmed as
  live in Part 1: 15 eval and 5 dev. Nothing here depends on how well the
  pipeline did on a shot.
- Part 3 (optional): random frames from the candidate live eval shots (the
  pre-label rule, never the reviewed shot labels), to check the ball track.
"""

from __future__ import annotations

import random

from padel.splits import block_for_frame, split_for_span

SEED = 20261203                 # the review day, fixed so the plan can be rebuilt exactly
MIN_RALLY_SECONDS = 4.0         # shorter shots rarely hold a rally worth labelling
FPS = 30000 / 1001
QUOTA = {"eval": 15, "dev": 5}
PART3_FRAMES = 100
# The merged Part 2 order takes 3 eval shots, then 1 dev shot (the 15:5 quota
# ratio), so a review stopped early still has some of both.
MERGE_PATTERN = ("eval", "eval", "eval", "dev")


def rally_pool(shots: list[dict]) -> dict[str, list[dict]]:
    """Shots long enough and inside one block, by split."""
    pool = {"dev": [], "eval": []}
    for shot in shots:
        split = split_for_span(shot["start_frame"], shot["end_frame"])
        if split in pool and (shot["end_frame"] - shot["start_frame"]) / FPS >= MIN_RALLY_SECONDS:
            pool[split].append(shot)
    return pool


def spread_order(shots: list[dict], rng: random.Random) -> list[int]:
    """Shot ids in a random order that visits the blocks in turn."""
    by_block: dict[int, list[int]] = {}
    for shot in sorted(shots, key=lambda s: s["shot_id"]):
        by_block.setdefault(block_for_frame(shot["start_frame"]), []).append(shot["shot_id"])
    blocks = sorted(by_block)
    rng.shuffle(blocks)
    for block in blocks:
        rng.shuffle(by_block[block])
    order = []
    while any(by_block[b] for b in blocks):
        order += [by_block[b].pop(0) for b in blocks if by_block[b]]
    return order


def merge(orders: dict[str, list[int]]) -> list[dict]:
    """One review sequence following MERGE_PATTERN; leftovers of either split go at the end."""
    queues = {split: list(ids) for split, ids in orders.items()}
    merged = []
    while any(queues.values()):
        for split in MERGE_PATTERN:
            if queues[split]:
                merged.append({"shot_id": queues[split].pop(0), "split": split})
    return merged


def part3_frames(shots: list[dict], live_ids: list[int], rng: random.Random) -> list[dict]:
    """PART3_FRAMES distinct frames drawn uniformly from the candidate live eval shots' frames."""
    eval_shots = [s for s in shots if s["shot_id"] in live_ids
                  and split_for_span(s["start_frame"], s["end_frame"]) == "eval"]
    frames = [(f, s["shot_id"]) for s in eval_shots for f in range(s["start_frame"], s["end_frame"])]
    picked = sorted(rng.sample(frames, min(PART3_FRAMES, len(frames))))
    return [{"frame": f, "shot_id": shot_id} for f, shot_id in picked]


def make_plan(shots: list[dict], candidate_live_ids: list[int], seed: int = SEED) -> dict:
    """The whole plan, reproducible from the shot list and the seed."""
    rng = random.Random(seed)
    pool = rally_pool(shots)
    orders = {split: spread_order(pool[split], rng) for split in ("eval", "dev")}
    return {
        "seed": seed,
        "rule": (f"Part 1: all {len(shots)} shots. Part 2: shots of at least {MIN_RALLY_SECONDS} s inside one block; "
                 "a random order per split (shuffle within each block, shuffle the blocks, take one per block in "
                 f"turn), merged 3 eval : 1 dev; the page takes the first {QUOTA['eval']} eval and {QUOTA['dev']} dev "
                 "shots in this order that the reviewer confirmed live in Part 1. Part 3: "
                 f"{PART3_FRAMES} random frames of the candidate live eval shots (pre-label rule)."),
        "quota": QUOTA,
        "part1_shots": [s["shot_id"] for s in shots],
        "part2_order": merge(orders),
        "pool_sizes": {split: len(ids) for split, ids in orders.items()},
        "part3_frames": part3_frames(shots, candidate_live_ids, rng),
    }
