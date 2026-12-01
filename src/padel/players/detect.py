"""People in each frame: RF-DETR Small (person class) and ByteTrack.

RF-DETR Small's code and weights are Apache-2.0 (SOURCES.md). ByteTrack
comes from Roboflow's `trackers` package, where supervision moved it
(supervision 0.32 no longer has sv.ByteTrack). A new tracker is made for
every shot, so track ids never carry across a cut. Boxes are in source
pixels (1920x1080).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import supervision as sv
from rfdetr import RFDETRSmall
from trackers import ByteTrackTracker

from padel.io.video import iter_frames

REPO_ROOT = Path(__file__).resolve().parents[3]
WEIGHTS = REPO_ROOT / "weights" / "rfdetr" / "rf-detr-small.pth"
PERSON_CLASS_ID = 1            # COCO id of "person" (rfdetr.assets.coco_classes)
DETECTION_THRESHOLD = 0.3      # plan: RF-DETR score threshold for a person
# ByteTrack starts a track, and matches in its first stage, only above these
# scores. On 4 checked frames far players scored 0.74-0.80 and near players
# 0.85-0.90, so the library default of 0.7 would leave far players little
# margin. Ball kids, the umpire and glass reflections (0.30-0.61) can still
# get tracks; the court filter removes them later.
TRACK_ACTIVATION_THRESHOLD = 0.5
HIGH_CONFIDENCE_THRESHOLD = 0.5
LOST_TRACK_FRAMES = 30         # keep a lost track for 1 s at 29.97 fps before dropping it


def load_detector(device: str) -> RFDETRSmall:
    """RF-DETR Small with its COCO weights (downloaded to weights/rfdetr/ on first use, MD5-checked)."""
    WEIGHTS.parent.mkdir(parents=True, exist_ok=True)
    return RFDETRSmall(pretrain_weights=str(WEIGHTS), device=device)


def detect_people(model: RFDETRSmall, frame_bgr: np.ndarray) -> sv.Detections:
    """Person detections (score >= DETECTION_THRESHOLD) in one BGR frame; RF-DETR wants RGB."""
    detections = model.predict(np.ascontiguousarray(frame_bgr[..., ::-1]), threshold=DETECTION_THRESHOLD)
    return detections[detections.class_id == PERSON_CLASS_ID]


def new_tracker(fps: float) -> ByteTrackTracker:
    """A fresh ByteTrack with this module's thresholds."""
    return ByteTrackTracker(frame_rate=fps, lost_track_buffer=LOST_TRACK_FRAMES,
                            track_activation_threshold=TRACK_ACTIVATION_THRESHOLD,
                            high_conf_det_threshold=HIGH_CONFIDENCE_THRESHOLD)


def track_shot(model: RFDETRSmall, video: Path, start: int, end: int, fps: float) -> list[dict]:
    """Tracked people for every frame start <= frame < end: [{frame, people: [{track_id, box, score}]}]."""
    tracker = new_tracker(fps)   # a fresh tracker per shot: ids reset at every cut
    rows = []
    for index, frame in iter_frames(video, start, end):
        tracked = tracker.update(detect_people(model, frame))
        # tracker_id -1 marks a track that is not confirmed yet (seen in fewer than 2 frames).
        people = [{"track_id": int(t), "box": [round(float(v), 1) for v in box], "score": round(float(s), 3)}
                  for t, box, s in zip(tracked.tracker_id, tracked.xyxy, tracked.confidence) if t >= 0]
        rows.append({"frame": index, "people": people})
    return rows
