"""Find and type the ball contacts of every live shot (padel.events.shot_contacts).

Reads the ball tracks (scripts/build_ball_tracks.py), court and camera
samples, and players; writes data/derived/events/contacts/shot_NNN.json:
every candidate with its motion and geometry features, the rule-based
type, side and player slot, ambiguity notes, and P(real contact) from the
learned step in configs/calibration.yaml (0.5 until it is trained).

Usage:
    python scripts/detect_contacts.py [--shots 30 32]
"""

from __future__ import annotations

import argparse
import json
import time
from collections import Counter

from padel.events import contact_type, contacts
from padel.events.shot_contacts import load_calibration, shot_contacts, track_path
from padel.io.derived import EVENTS_DIR, REPO_ROOT, candidate_live_shot_ids, shot_name
from padel.io.meta import make_meta

import yaml

CONTACTS_DIR = EVENTS_DIR / "contacts"


def constants() -> dict:
    """Every threshold of the contact stages, for the output meta."""
    names = {contacts: ("WINDOW_FRAMES", "NMS_FRAMES", "MIN_SPEED_PX", "TURN_MIN_DEG", "FLIP_MIN_VY_PX",
                        "SPEED_RATIO_MIN", "JUMP_MIN_SPEED_PX", "GRAVITY_DV_MAX_PX", "KICK_MIN_PX"),
             contact_type: ("RACKET_REACH", "RACKET_BOX_REACH", "WALL_NEAR_M", "FLOOR_MARGIN_M", "NET_MARGIN_M",
                            "NEAR_GLASS_AMBIGUOUS_Y_M", "FEET_BAND", "MIN_KEYPOINT_SCORE")}
    return {name: getattr(module, name) for module, keys in names.items() for name in keys}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--shots", type=int, nargs="*")
    args = parser.parse_args()
    ball_model = yaml.safe_load((REPO_ROOT / "configs" / "ball.yaml").read_text())["model"]
    contact_model = load_calibration().get("contact_model")
    CONTACTS_DIR.mkdir(parents=True, exist_ok=True)
    started, frames, types = time.perf_counter(), 0, Counter()
    for shot_id in args.shots or candidate_live_shot_ids():
        if not track_path(shot_id, ball_model).exists():
            continue
        found = shot_contacts(shot_id, ball_model, contact_model)
        frames += sum(1 for _ in track_path(shot_id, ball_model).open()) - 1
        types.update(c["type"] for c in found)
        meta = make_meta(ball_model=ball_model, constants=constants(),
                         contact_model="trained" if contact_model else "untrained (p = 0.5)")
        (CONTACTS_DIR / shot_name(shot_id, ".json")).write_text(
            json.dumps({"meta": meta, "shot_id": shot_id, "contacts": found}, indent=1) + "\n")
    seconds = time.perf_counter() - started
    run = {"meta": make_meta(), "device": "cpu", "frames": frames, "seconds": round(seconds, 2),
           "fps": round(frames / seconds, 1), "types": dict(types)}
    (CONTACTS_DIR / "run.json").write_text(json.dumps(run, indent=1) + "\n")
    print(f"{frames} frames in {seconds:.1f} s; types {dict(types)}")


if __name__ == "__main__":
    main()
