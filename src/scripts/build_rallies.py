"""Write one rally log per live shot (padel.events.write_rallies), validated, where score_eval.py reads them.

Output: data/derived/events/rallies/shot_NNN.json (padel.io.event_log
format) for every live shot with contacts (dev, eval and straddle), and
data/derived/events/rallies_run.json with the stage's speed. Run
src/scripts/detect_contacts.py first.

Usage:
    python src/scripts/build_rallies.py [--shots 30 32]
"""

from __future__ import annotations

import argparse

from padel.events.shot_contacts import load_calibration
from padel.events.write_rallies import write_all
from padel.io.derived import add_data_argument, ball_model_name, candidate_live_shot_ids, set_data_dir


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--shots", type=int, nargs="*")
    add_data_argument(parser)
    args = parser.parse_args()
    set_data_dir(args.data)
    run = write_all(args.shots or candidate_live_shot_ids(), ball_model_name(), load_calibration(),
                    remove_stale=not args.shots)
    print(f"{run['rally_logs']} rally logs, {run['frames']} frames in {run['seconds']} s")


if __name__ == "__main__":
    main()
