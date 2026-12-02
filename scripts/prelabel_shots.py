"""Zero-shot pre-labels per shot, to speed up hand labelling (never reported as results).

Reads data/derived/shot_features.npz and writes data/derived/shot_prelabels.json:
    {meta, shots: [{shot_id, prelabel, p_live, scores: {live, replay, closeup, graphic, other},
                    main_camera, slow_motion, motion}]}
The scores are not calibrated probabilities (padel.shots.prelabel).

Usage:
    python scripts/prelabel_shots.py
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

import numpy as np

from padel.io.derived import add_data_argument, derived_dir, set_data_dir
from padel.io.meta import make_meta
from padel.shots import prelabel

REPO_ROOT = Path(__file__).resolve().parents[1]
CLIP_CACHE = REPO_ROOT / "weights" / "open_clip"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    add_data_argument(parser)
    args = parser.parse_args()
    set_data_dir(args.data)
    features = np.load(derived_dir() / "shot_features.npz")
    model, _, tokenizer = prelabel.load_clip(str(CLIP_CACHE))
    class_embeddings = prelabel.class_text_embeddings(model, tokenizer)
    logit_scale = float(model.logit_scale.exp())
    clip_probs = prelabel.clip_class_probabilities(features["clip"], class_embeddings, logit_scale)
    slow = prelabel.slow_motion(features["motion"])
    scores = prelabel.combine_scores(clip_probs, features["main_camera"], slow)

    shots = []
    for i, shot_id in enumerate(features["shot_id"]):
        shots.append({"shot_id": int(shot_id), "prelabel": prelabel.CLASSES[int(scores[i].argmax())],
                      "p_live": round(float(scores[i, 0]), 4),
                      "scores": {c: round(float(scores[i, k]), 4) for k, c in enumerate(prelabel.CLASSES)},
                      "main_camera": bool(features["main_camera"][i]), "slow_motion": bool(slow[i]),
                      "motion": round(float(features["motion"][i]), 3)})
    feature_meta = json.loads(str(features["meta"]))
    meta = make_meta(feature_meta["models"], note="zero-shot pre-labels for labelling only; scores are uncalibrated",
                     prompts=prelabel.CLASS_PROMPTS, slow_motion_ratio=prelabel.SLOW_MOTION_RATIO,
                     still_motion_ratio=prelabel.STILL_MOTION_RATIO,
                     main_camera_live_bonus=prelabel.MAIN_CAMERA_LIVE_BONUS,
                     slow_motion_replay_bonus=prelabel.SLOW_MOTION_REPLAY_BONUS)
    (derived_dir() / "shot_prelabels.json").write_text(json.dumps({"meta": meta, "shots": shots}, indent=1) + "\n")
    print(Counter(s["prelabel"] for s in shots))


if __name__ == "__main__":
    main()
