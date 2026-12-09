"""Find and type the ball contacts of every live shot (padel.events.shot_contacts).

Reads the ball tracks (src/scripts/build_ball_tracks.py), court and camera
samples, and players; writes data/derived/events/contacts/shot_NNN.json:
every candidate with its motion and geometry features, the rule-based
type, side and player slot, ambiguity notes, and P(real contact) from the
learned step in src/configs/calibration.yaml (0.5 until it is trained), the
learned type step where calibration.yaml says to use it, plus
run.json with the stage's speed.

Usage:
    python src/scripts/detect_contacts.py [--shots 30 32]
"""

from __future__ import annotations

import argparse

from padel.events.shot_contacts import detect_all, load_calibration
from padel.io.derived import add_data_argument, ball_model_name, candidate_live_shot_ids, set_data_dir


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--shots", type=int, nargs="*")
    add_data_argument(parser)
    args = parser.parse_args()
    set_data_dir(args.data)
    calibration = load_calibration()
    run = detect_all(args.shots or candidate_live_shot_ids(), ball_model_name(), calibration.get("contact_model"),
                     calibration.get("sigma_multiplier", 1.0), calibration.get("type_model"))
    print(f"{run['frames']} frames in {run['seconds']} s; types {run['types']}")


if __name__ == "__main__":
    main()
