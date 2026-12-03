"""Zero-shot shot pre-labels: CLIP prompts, the main-camera cluster and slow motion.

These pre-labels only order and pre-fill the hand labelling of shots
(session B's label_shots tool). They are never reported as results: the
real live-play classifier is trained on hand labels later. The scores are
not calibrated probabilities.

Three signals:
  1. CLIP: each shot's averaged image embedding against text prompts per
     class (live, replay, closeup, graphic, other).
  2. Main camera: k-means on the shot embeddings. Broadcast main-camera
     shots all show the same court from the same place, so they form one
     tight cluster. We take the tight cluster whose centroid best matches a
     "wide broadcast view of a padel court" prompt.
  3. Motion: slow-motion replays change less from frame to frame than live
     play from the same camera.
"""

from __future__ import annotations

import numpy as np
import open_clip
import torch
from sklearn.cluster import KMeans

CLIP_ARCH = "ViT-B-32"
CLIP_PRETRAINED = "laion2b_s34b_b79k"   # MIT (Hugging Face model card); SOURCES.md

CLASSES = ["live", "replay", "closeup", "graphic", "other"]
CLASS_PROMPTS = {
    "live": ["a wide television view of a whole padel court from behind and above, with four players",
             "a broadcast of a padel match showing the full blue court and the glass walls"],
    "replay": ["a slow motion replay of a padel shot",
               "a slow motion television replay from a low camera angle beside a padel court"],
    "closeup": ["a close-up of a padel player",
                "a television close-up of a player celebrating a point"],
    "graphic": ["a television graphic with a scoreboard and player names",
                "a sponsor logo animation filling the screen"],
    "other": ["spectators in the stands of an arena",
              "a wide view of an arena from far away"],
}
WIDE_VIEW_PROMPT = "a wide broadcast view of a padel court"

N_CLUSTERS = 8               # more than the 5 classes, so a camera angle gets its own cluster
KMEANS_SEED = 0
MIN_MAIN_CLUSTER_SHOTS = 5   # a main camera that appears fewer times than this is not "the" main camera
# Cosine to the main cluster's centre. On this clip main-camera shots were
# all at 0.857 or more and every other shot at 0.714 or less (looked at
# with no labels, 2026-12-02); 0.80 sits in that gap.
MAIN_CAMERA_MIN_COSINE = 0.80
# Slow-motion replays from high-speed cameras change much less between
# frames than live play. Below this share of the main-camera motion we call
# a shot slow motion. Picked by looking at the motion values, with no labels.
SLOW_MOTION_RATIO = 0.5
# A still picture (a static graphic) barely changes at all; it is not slow motion.
STILL_MOTION_RATIO = 0.1
MAIN_CAMERA_LIVE_BONUS = 0.5  # added to the live score of fast main-camera shots, then renormalised
SLOW_MOTION_REPLAY_BONUS = 0.5


def load_clip(cache_dir: str, device: str = "cpu"):
    """open_clip ViT-B-32 (LAION-2B weights), its image preprocessing and its tokenizer."""
    model, _, preprocess = open_clip.create_model_and_transforms(
        CLIP_ARCH, pretrained=CLIP_PRETRAINED, cache_dir=cache_dir, device=device)
    return model.eval(), preprocess, open_clip.get_tokenizer(CLIP_ARCH)


def normalise_rows(x: np.ndarray) -> np.ndarray:
    """Scale each row to unit length, so dot products are cosine similarities."""
    return x / np.linalg.norm(x, axis=1, keepdims=True)


@torch.no_grad()
def embed_texts(model, tokenizer, texts: list[str]) -> np.ndarray:
    """Unit-length CLIP text embeddings, shape (len(texts), 512)."""
    return normalise_rows(model.encode_text(tokenizer(texts)).float().numpy())


def class_text_embeddings(model, tokenizer) -> np.ndarray:
    """One unit-length embedding per class in CLASSES: the mean of its prompts' embeddings."""
    rows = [embed_texts(model, tokenizer, CLASS_PROMPTS[c]).mean(axis=0) for c in CLASSES]
    return normalise_rows(np.stack(rows))


def clip_class_probabilities(shot_embeddings: np.ndarray, class_embeddings: np.ndarray,
                             logit_scale: float) -> np.ndarray:
    """Softmax over classes of scaled cosine similarity, shape (n_shots, n_classes)."""
    logits = logit_scale * shot_embeddings @ class_embeddings.T
    logits -= logits.max(axis=1, keepdims=True)
    exp = np.exp(logits)
    return exp / exp.sum(axis=1, keepdims=True)


def cluster_table(embeddings: np.ndarray, wide_view: np.ndarray) -> tuple[np.ndarray, list[dict]]:
    """k-means the shot embeddings; return each shot's cluster and per-cluster stats.

    Stats per cluster: size, tightness (mean cosine of members to the
    unit-length centroid) and match (cosine of the centroid to the wide-view prompt).
    """
    labels = KMeans(N_CLUSTERS, random_state=KMEANS_SEED, n_init=10).fit_predict(embeddings)
    table = []
    for k in range(N_CLUSTERS):
        members = embeddings[labels == k]
        centroid = members.mean(axis=0)
        centroid /= np.linalg.norm(centroid)
        table.append({"cluster": k, "size": int(len(members)),
                      "tightness": float((members @ centroid).mean()),
                      "match": float(centroid @ wide_view)})
    return labels, table


def pick_main_cluster(table: list[dict]) -> int | None:
    """Among clusters of at least MIN_MAIN_CLUSTER_SHOTS shots, the tighter half's best prompt match; None
    when no cluster is that big (a short video: see main_camera_by_prompt).

    The median tightness is taken over the big clusters only: a one-shot
    cluster has tightness 1.0 by definition and would push the median up.
    """
    big = [c for c in table if c["size"] >= MIN_MAIN_CLUSTER_SHOTS]
    if not big:
        return None
    median_tightness = float(np.median([c["tightness"] for c in big]))
    eligible = [c for c in big if c["tightness"] >= median_tightness]
    return max(eligible, key=lambda c: c["match"])["cluster"]


def main_camera_shots(embeddings: np.ndarray, cluster: np.ndarray, main_cluster: int) -> np.ndarray:
    """Boolean per shot: cosine to the main cluster's unit centroid is at least MAIN_CAMERA_MIN_COSINE.

    k-means can split the main camera over two clusters (on this clip the
    ad boards change colour between points), so membership is by distance
    to the main cluster's centre rather than by cluster label.
    """
    centroid = embeddings[cluster == main_cluster].mean(axis=0)
    centroid /= np.linalg.norm(centroid)
    return embeddings @ centroid >= MAIN_CAMERA_MIN_COSINE


def main_camera_by_prompt(embeddings: np.ndarray, wide_view: np.ndarray) -> np.ndarray:
    """Boolean per shot, for a video with too few shots to cluster (fewer than N_CLUSTERS, or no cluster of
    MIN_MAIN_CLUSTER_SHOTS): the shot most like the wide-view prompt, and every shot at least
    MAIN_CAMERA_MIN_COSINE from it, the same bar as main_camera_shots.

    Added in session G for the local app's short uploads (the clustering
    stopped a 60 s clip with 5 shots). Rotterdam (91 shots) and the Kuwait
    window (27) both cluster, so neither ever reaches this rule.
    """
    reference = embeddings[int(np.argmax(embeddings @ wide_view))]
    return embeddings @ reference >= MAIN_CAMERA_MIN_COSINE


def slow_motion(motion: np.ndarray) -> np.ndarray:
    """Boolean per shot: moving, but much less than main-camera play (motion is that ratio)."""
    return (motion >= STILL_MOTION_RATIO) & (motion < SLOW_MOTION_RATIO)


def combine_scores(clip_probs: np.ndarray, main_camera: np.ndarray, slow: np.ndarray) -> np.ndarray:
    """Add the main-camera and slow-motion evidence to the CLIP scores and renormalise rows to 1."""
    scores = clip_probs.copy()
    live, replay = CLASSES.index("live"), CLASSES.index("replay")
    scores[main_camera & ~slow, live] += MAIN_CAMERA_LIVE_BONUS
    scores[slow, replay] += SLOW_MOTION_REPLAY_BONUS
    return scores / scores.sum(axis=1, keepdims=True)
