#!/usr/bin/env bash
# Fetch pretrained ball-tracking weights into weights/ (gitignored).
#
#   weights/tracknetv3/TrackNet_best.pt, InpaintNet_best.pt
#       TrackNetV3, trained on badminton (shuttlecock), MIT.
#       Link from the "Inference" section of src/third_party/TrackNetV3/README.md.
#   weights/wasb/wasb_tennis_best.pth.tar
#       WASB-SBDT, trained on tennis, MIT. Our ball-tracking baseline.
#       Link from src/third_party/WASB-SBDT/MODEL_ZOO.md (same id as its
#       src/setup_scripts/setup_weights.sh).
#
# Both live on Google Drive. We use gdown (in requirements.txt) rather than the
# upstream wget lines, because Drive serves a confirmation page instead of the
# file for large downloads and gdown handles that.
#
# Usage, from the repo root with the venv active:
#   bash src/scripts/download_weights.sh
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"   # src/scripts/ -> the repo root
WEIGHTS_DIR="$REPO_ROOT/weights"

TRACKNETV3_ZIP_ID="1CfzE87a0f6LhBp0kniSl1-89zaLCZ8cA"
WASB_TENNIS_ID="14AeyIOCQ2UaQmbZLNQJa1H_eSwxUXk7z"

# SHA-256 of each file as downloaded on 2026-12-01. If upstream replaces a
# file, the check fails loudly instead of letting results change silently.
TRACKNET_SHA256="df867641a02712b021f04548ff4b1208ddfdb47f629ab2094ceb978667e83b1a"
INPAINTNET_SHA256="5749b66b8002f3ad9e0af841604004706fc796df30599e6bf01952696009688c"
WASB_TENNIS_SHA256="9d391239ab10c733f8e5bfadf16ab72838e7a8ebc88e8ae2038501c03d42b4bb"

sha256_of() {
  python -c 'import hashlib, sys; print(hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest())' "$1"
}

check_sha256() {
  local file="$1" expected="$2" actual
  actual="$(sha256_of "$file")"
  if [ "$actual" != "$expected" ]; then
    echo "SHA-256 mismatch for $file" >&2
    echo "  expected $expected" >&2
    echo "  got      $actual" >&2
    exit 1
  fi
  echo "ok  $actual  ${file#"$REPO_ROOT"/}"
}

# TrackNetV3: one zip holding both checkpoints.
mkdir -p "$WEIGHTS_DIR/tracknetv3"
if [ ! -f "$WEIGHTS_DIR/tracknetv3/TrackNet_best.pt" ]; then
  zip_path="$WEIGHTS_DIR/tracknetv3/TrackNetV3_ckpts.zip"
  gdown "$TRACKNETV3_ZIP_ID" -O "$zip_path"
  # -j drops the folder inside the zip so both files land in tracknetv3/.
  unzip -o -j "$zip_path" -d "$WEIGHTS_DIR/tracknetv3"
  rm "$zip_path"
fi
check_sha256 "$WEIGHTS_DIR/tracknetv3/TrackNet_best.pt" "$TRACKNET_SHA256"
check_sha256 "$WEIGHTS_DIR/tracknetv3/InpaintNet_best.pt" "$INPAINTNET_SHA256"

# WASB tennis.
mkdir -p "$WEIGHTS_DIR/wasb"
if [ ! -f "$WEIGHTS_DIR/wasb/wasb_tennis_best.pth.tar" ]; then
  gdown "$WASB_TENNIS_ID" -O "$WEIGHTS_DIR/wasb/wasb_tennis_best.pth.tar"
fi
check_sha256 "$WEIGHTS_DIR/wasb/wasb_tennis_best.pth.tar" "$WASB_TENNIS_SHA256"
