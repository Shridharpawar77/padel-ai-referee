"""Name the 4 players of every live shot (padel.scouting.identity), with a QA montage.

Samples every 15th frame of each live shot, measures each slot's torso
colour, clusters the pairs into two teams across all shots, and names each
slot team_A_left ... team_B_right. Writes data/derived/events/identities.json
({shot: {slot: {identity, confidence}}} plus the team colour centres) and
data/qa/events/identities_montage.jpg (one crop per identity per shot).

Usage:
    python src/scripts/build_identities.py
"""

from __future__ import annotations

import argparse
import json
import time

import cv2
import numpy as np

from padel.io.derived import (add_data_argument, candidate_live_shot_ids, events_dir, load_court_samples,
                              load_players, load_shots, qa_dir, set_data_dir, source_video)
from padel.io.meta import make_meta
from padel.io.video import iter_frames
from padel.qa import caption, montage
from padel.scouting import identity

TILE = (64, 128)                 # width, height of one player crop in the montage
SHOTS_PER_ROW = 2


def montage_path() -> Path:
    """data/qa/events/identities_montage.jpg (or under --data)."""
    return qa_dir() / "events" / "identities_montage.jpg"


def shot_samples(shot: dict, players: dict) -> tuple[dict[str, list[np.ndarray]], dict[str, np.ndarray]]:
    """Torso colours per slot over the sampled frames, and one player crop per slot (for QA)."""
    colours, crops = {}, {}
    sample_frames = set(range(shot["start_frame"] + 1, shot["end_frame"], identity.SAMPLE_EVERY_FRAMES))
    for frame, image in iter_frames(source_video(), shot["start_frame"], shot["end_frame"]):
        if frame not in sample_frames:
            continue
        for player in players.get(frame, []):
            box = identity.torso_box(player)
            if player.get("slot") and box:
                colours.setdefault(player["slot"], []).append(identity.torso_colour(image, box))
                x1, y1, x2, y2 = (int(v) for v in player["box"])
                crops[player["slot"]] = cv2.resize(image[max(y1, 0):y2, max(x1, 0):x2], TILE)
    return colours, crops


def qa_row(shot_id: int, crops: dict, names: dict, confidence: float) -> np.ndarray:
    """Four crops in identity order (team_A_left, team_A_right, team_B_left, team_B_right)."""
    by_identity = {names[slot]: crop for slot, crop in crops.items() if slot in names}
    order = [f"{team}_{side}" for team in identity.TEAM_NAMES for side in ("left", "right")]
    tiles = [by_identity.get(name, np.zeros((TILE[1], TILE[0], 3), np.uint8)).copy() for name in order]
    row = np.hstack(tiles)
    caption(row, f"{shot_id} {confidence:.2f}", (2, 12), 0.35)
    return row


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    add_data_argument(parser)
    args = parser.parse_args()
    set_data_dir(args.data)
    started = time.perf_counter()
    shots = load_shots()
    live = [s for s in candidate_live_shot_ids() if load_court_samples(s)[1]]
    samples, crops = {}, {}
    for shot_id in live:
        samples[shot_id], crops[shot_id] = shot_samples(shots[shot_id], load_players(shot_id))
    shot_pairs = {s: identity.pair_colours(samples[s]) for s in live if identity.pair_colours(samples[s])}
    centres = identity.fit_team_centres(shot_pairs)
    spread = identity.colour_spread(shot_pairs, centres)
    result, rows = {}, []
    for shot_id, pairs in shot_pairs.items():
        teams, confidence = identity.assign_teams(pairs, centres, spread)
        names = {slot: identity.identity_of(slot, teams[slot.split("_")[0]])
                 for slot in ("near_left", "near_right", "far_left", "far_right")}
        result[str(shot_id)] = {slot: {"identity": name, "confidence": round(confidence, 3)} for slot, name in names.items()}
        rows.append(qa_row(shot_id, crops[shot_id], names, confidence))
    out = {"meta": make_meta(seed=identity.SEED, sample_every_frames=identity.SAMPLE_EVERY_FRAMES,
                             assumption="partners keep their sides; the two teams' shirts differ in colour",
                             confidence_note="uncalibrated (no identity labels)"),
           "team_centres_lab": {name: np.round(c, 1).tolist() for name, c in zip(identity.TEAM_NAMES, centres)},
           "colour_spread_lab": round(spread, 2), "shots": result,
           "seconds": round(time.perf_counter() - started, 1)}
    (events_dir() / "identities.json").write_text(json.dumps(out, indent=1) + "\n")
    pairs_of_rows = [np.hstack(rows[i:i + SHOTS_PER_ROW]) if len(rows[i:i + SHOTS_PER_ROW]) == SHOTS_PER_ROW
                     else np.hstack([rows[i], np.zeros_like(rows[i])]) for i in range(0, len(rows), SHOTS_PER_ROW)]
    montage_path().parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(montage_path()), montage(pairs_of_rows, 1), [cv2.IMWRITE_JPEG_QUALITY, 85])
    print(f"{len(result)} shots named in {out['seconds']} s; centres {out['team_centres_lab']}, spread {spread:.1f}")


if __name__ == "__main__":
    main()
