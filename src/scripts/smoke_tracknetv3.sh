#!/usr/bin/env bash
# Smoke test: run TrackNetV3's own predict.py, unmodified and untuned, on
# 10 seconds of live play from the primary clip.
#
# The stretch was picked by eye on 2026-12-01: source frames 5845 to 6144
# (300 frames, 195.03 s to 205.03 s at 29.97 fps) of data/raw/MO6ZyevAtdU.mp4.
# It is one main-camera shot in the middle of a rally (score 2-2, 15-15), and
# ffmpeg's scene-change score stays below 0.1 across it, so it holds no cut.
#
# Outputs, all gitignored:
#   data/smoke/input/rotterdam_f5845-6144.mp4         the 300-frame clip
#   data/smoke/tracknetv3/rotterdam_f5845-6144_ball.csv  Frame, Visibility, X, Y
#   data/smoke/tracknetv3/rotterdam_f5845-6144.mp4       overlay video
#
# Frame f in the CSV is source frame 5845 + f. X and Y are pixels in the
# 1920x1080 source.
#
# Usage, from the repo root with the venv active, after download_data.py and
# download_weights.sh:
#   bash src/scripts/smoke_tracknetv3.sh
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"   # src/scripts/ -> the repo root
SOURCE_VIDEO="$REPO_ROOT/data/raw/MO6ZyevAtdU.mp4"
START_FRAME=5845
END_FRAME=6145  # exclusive
CLIP_NAME="rotterdam_f5845-6144"
INPUT_DIR="$REPO_ROOT/data/smoke/input"
OUTPUT_DIR="$REPO_ROOT/data/smoke/tracknetv3"
WEIGHTS_DIR="$REPO_ROOT/weights/tracknetv3"

mkdir -p "$INPUT_DIR" "$OUTPUT_DIR"

# Cut by frame index rather than by time, so the clip maps back to exact source
# frames. Re-encoding is needed for a frame-exact cut; CRF 12 keeps the extra
# compression loss small. Audio is dropped because TrackNetV3 does not use it.
ffmpeg -y -v error -i "$SOURCE_VIDEO" \
  -vf "trim=start_frame=$START_FRAME:end_frame=$END_FRAME,setpts=PTS-STARTPTS" \
  -an -c:v libx264 -crf 12 -preset slow -pix_fmt yuv420p \
  "$INPUT_DIR/$CLIP_NAME.mp4"

# predict.py imports its sibling modules (test.py, dataset.py, ...), so it has
# to run from its own folder. PYTHONDONTWRITEBYTECODE keeps __pycache__ out of
# the submodule. The input clip and --save_dir must be different folders:
# predict.py names its overlay video after the input and would overwrite it.
#
# --batch_size 1 is not tuning. predict.py sets num_workers = batch_size
# (default 16). On macOS, DataLoader workers are spawned, not forked, so each
# one receives a pickled copy of every full-resolution frame (300 x 1080p is
# about 1.9 GB). With 16 workers a 16 GB machine pages and the run stalls.
# Batch size does not change the output: the temporal ensemble keeps a rolling
# buffer across batches. On Linux (Colab, Kaggle) the default is fine.
cd "$REPO_ROOT/src/third_party/TrackNetV3"
PYTHONDONTWRITEBYTECODE=1 python predict.py \
  --video_file "$INPUT_DIR/$CLIP_NAME.mp4" \
  --tracknet_file "$WEIGHTS_DIR/TrackNet_best.pt" \
  --inpaintnet_file "$WEIGHTS_DIR/InpaintNet_best.pt" \
  --save_dir "$OUTPUT_DIR" \
  --batch_size 1 \
  --output_video
