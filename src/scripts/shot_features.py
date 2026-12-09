"""Per-shot features for the shot classifier: a CLIP embedding and a motion value.

For each shot in data/derived/shots.json:
    clip    open_clip ViT-B-32 embedding of the frames at 25%, 50% and 75% of
            the shot, averaged and scaled to unit length (512 values)
    motion  the median, over consecutive frame pairs in the shot, of the mean
            absolute difference between 160x90 grey frames (frame_diffs.npy,
            written by src/scripts/detect_shots.py), divided by the median of
            that value over main-camera shots (1.0 = typical live play)

Main-camera shots are found here too (padel.shots.prelabel.main_camera_shots),
because the motion value is normalised by them.

Output: data/derived/shot_features.npz with arrays shot_id (N), clip (N x 512),
motion (N), motion_raw (N, grey levels 0-255), main_camera (N, bool),
cluster (N), and meta (a JSON string).

Usage:
    python src/scripts/shot_features.py
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np
import torch
from PIL import Image

from padel import paths
from padel.io.derived import add_data_argument, derived_dir, set_data_dir
from padel.io.meta import make_meta, model_entry
from padel.io.video import read_frame
from padel.shots import prelabel

REPO_ROOT = paths.ROOT
CLIP_CACHE = REPO_ROOT / "weights" / "open_clip"
CLIP_POSITIONS = (0.25, 0.50, 0.75)   # where in each shot the CLIP frames are taken
torch.manual_seed(0)


def clip_frame_indices(shot: dict) -> list[int]:
    """Frame indices at CLIP_POSITIONS of the shot (frames counted from start to end - 1)."""
    last = shot["end_frame"] - 1
    return [int(round(shot["start_frame"] + q * (last - shot["start_frame"]))) for q in CLIP_POSITIONS]


@torch.no_grad()
def embed_shot(model, preprocess, video: Path, shot: dict) -> np.ndarray:
    """The shot's CLIP embedding: mean of its frames' unit embeddings, scaled to unit length."""
    images = [preprocess(Image.fromarray(cv2.cvtColor(read_frame(video, i), cv2.COLOR_BGR2RGB)))
              for i in clip_frame_indices(shot)]
    embeddings = prelabel.normalise_rows(model.encode_image(torch.stack(images)).float().numpy())
    mean = embeddings.mean(axis=0)
    return mean / np.linalg.norm(mean)


def shot_motion(differences: np.ndarray, shot: dict) -> float:
    """Median frame-to-frame difference inside the shot (the first frame's difference crosses the cut)."""
    inside = differences[shot["start_frame"] + 1:shot["end_frame"]]
    return float(np.median(inside)) if len(inside) else 0.0   # a one-frame shot has no pair


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    add_data_argument(parser)
    args = parser.parse_args()
    set_data_dir(args.data)
    shots_doc = json.loads((derived_dir() / "shots.json").read_text())
    shots, video = shots_doc["shots"], REPO_ROOT / shots_doc["video"]
    differences = np.load(derived_dir() / "frame_diffs.npy")
    model, preprocess, tokenizer = prelabel.load_clip(str(CLIP_CACHE))

    clip = np.stack([embed_shot(model, preprocess, video, s) for s in shots])
    motion_raw = np.array([shot_motion(differences, s) for s in shots], dtype=np.float32)
    wide_view = prelabel.embed_texts(model, tokenizer, [prelabel.WIDE_VIEW_PROMPT])[0]
    # A short video has too few shots to cluster: then the main camera comes from the wide-view prompt alone.
    enough = len(shots) >= prelabel.N_CLUSTERS
    cluster, table = prelabel.cluster_table(clip, wide_view) if enough else (np.full(len(shots), -1), [])
    main_cluster = prelabel.pick_main_cluster(table) if enough else None
    main_camera = (prelabel.main_camera_shots(clip, cluster, main_cluster) if main_cluster is not None
                   else prelabel.main_camera_by_prompt(clip, wide_view))
    motion = motion_raw / np.median(motion_raw[main_camera])

    for row in table:
        print(row, "<- main cluster" if row["cluster"] == main_cluster else "")
    weights = next(CLIP_CACHE.rglob("open_clip_model.safetensors"), None) or next(CLIP_CACHE.rglob("*.bin"))
    meta = make_meta([model_entry(f"open_clip {prelabel.CLIP_ARCH}", prelabel.CLIP_PRETRAINED, weights)],
                     clip_positions=CLIP_POSITIONS,
                     # None: too few shots to cluster, so prelabel.main_camera_by_prompt chose the main camera
                     main_cluster=None if main_cluster is None else int(main_cluster), clusters=table,
                     main_camera_min_cosine=prelabel.MAIN_CAMERA_MIN_COSINE,
                     main_camera_motion_median=float(np.median(motion_raw[main_camera])))
    np.savez(derived_dir() / "shot_features.npz", shot_id=np.array([s["shot_id"] for s in shots]), clip=clip,
             motion=motion, motion_raw=motion_raw, main_camera=main_camera, cluster=cluster,
             meta=np.array(json.dumps(meta)))
    print(f"{len(shots)} shots, {int(main_camera.sum())} main-camera; motion ratio quartiles "
          f"{np.percentile(motion, [25, 50, 75]).round(2).tolist()}")


if __name__ == "__main__":
    main()
