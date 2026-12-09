"""One step to fetch everything git does not hold: the Rotterdam video and every weights file, each checked.

- Weights go to weights/ (gitignored) and must match the SHA-256 pinned here
  (the same as SOURCES.md). A mismatch stops the script: results would change.
- The video goes to data/raw/MO6ZyevAtdU.mp4 (gitignored). Frame numbers in
  every label and output depend on the exact file, so it is fetched as the
  same yt-dlp format the pipeline used (270, 1080p H.264, plus audio 140-7)
  and checked for 27,835 frames at 30000/1001 fps. Its SHA-256 is printed
  beside the one we had; YouTube can re-mux a file without changing a frame,
  so only the frame count and rate are required to match.
- TransNetV2's weights ship inside the transnetv2-pytorch wheel
  (requirements.txt); only their checksum is checked here.

Usage (from the repo root, with the venv):
    python src/scripts/download.py              # fetch what is missing, then check everything
    python src/scripts/download.py --check      # check only, no network
    python src/scripts/download.py --skip-video
    python src/scripts/download.py --kuwait     # also the Kuwait 2026 window, another match (never tuned on)
    python src/scripts/download.py --app        # only what the web app loads (a server's build: Dockerfile, Modal)
Needs ffmpeg and ffprobe (the video checks) and node (yt-dlp's YouTube challenge solver).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

# Not padel.paths: the app's image (Dockerfile) runs this file before src/padel/ is copied in.
REPO_ROOT = Path(__file__).resolve().parents[2]      # src/scripts/download.py -> the repo root
WEIGHTS = REPO_ROOT / "weights"
VIDEO = REPO_ROOT / "data" / "raw" / "MO6ZyevAtdU.mp4"
VIDEO_URL = "https://www.youtube.com/watch?v=MO6ZyevAtdU"
# The yt-dlp format of the file every label and output was made on (2026-12-01).
VIDEO_FORMAT_USED = "270+140-7"
VIDEO_FRAMES, VIDEO_FPS, VIDEO_SIZE = 27835, "30000/1001", (1920, 1080)
VIDEO_SHA256_OURS = "fc0f271f81ca33aee7f40e456c71e4450649906c354b1dee453a3ce522efb539"

RTMPOSE_ZIP_URL = ("https://download.openmmlab.com/mmpose/v1/projects/rtmposev1/onnx_sdk/"
                   "rtmpose-m_simcc-body7_pt-body7_420e-256x192-e48f03d0_20230504.zip")
RTMPOSE_ONNX = ("rtmpose/20230831/rtmpose_onnx/rtmpose-m_simcc-body7_pt-body7_420e-256x192-e48f03d0_20230504/"
                "end2end.onnx")
OPEN_CLIP_REPO = "laion/CLIP-ViT-B-32-laion2B-s34B-b79K"
OPEN_CLIP_FILE = "open_clip_model.safetensors"

# (file under weights/, how it is fetched, where from, SHA-256). Sources and licences: SOURCES.md.
WEIGHT_FILES = [
    ("tracknetv3/TrackNet_best.pt", "gdown_zip", "1CfzE87a0f6LhBp0kniSl1-89zaLCZ8cA",
     "df867641a02712b021f04548ff4b1208ddfdb47f629ab2094ceb978667e83b1a"),
    ("tracknetv3/InpaintNet_best.pt", "gdown_zip", "1CfzE87a0f6LhBp0kniSl1-89zaLCZ8cA",
     "5749b66b8002f3ad9e0af841604004706fc796df30599e6bf01952696009688c"),
    ("wasb/wasb_tennis_best.pth.tar", "gdown", "14AeyIOCQ2UaQmbZLNQJa1H_eSwxUXk7z",
     "9d391239ab10c733f8e5bfadf16ab72838e7a8ebc88e8ae2038501c03d42b4bb"),
    ("rfdetr/rf-detr-small.pth", "url", "https://repo.roboflow.com/rfdetr/small_coco/checkpoint_best_regular.pth",
     "d81979a9213a2109345158ce9232668df4c1ae52e9b8db3f2ec0a8cbad959b33"),
    (RTMPOSE_ONNX, "url_zip", RTMPOSE_ZIP_URL, "5c0a4bf67953e6d2ac43ce15e77dc9d5d354ae18430a47d2c5963a7bc5683e3c"),
    (f"open_clip/models--laion--CLIP-ViT-B-32-laion2B-s34B-b79K/blobs/"
     f"ac4f8c4b88af6d963118cbf40ad93176d092abbedfcb752601ae1866352656e6", "huggingface", OPEN_CLIP_REPO,
     "ac4f8c4b88af6d963118cbf40ad93176d092abbedfcb752601ae1866352656e6"),
]
TRANSNETV2_SHA256 = "a313d0b3bebfa9a71914b375bfdf918a30b5c3b1e6be51972d35dd8078b442de"
# What the web app's pipeline loads (session M; --app): all but TrackNetV3, which only the ball bake-off ran (the
# pipeline's ball stage is WASB).
APP_WEIGHT_FILES = [entry for entry in WEIGHT_FILES if not entry[0].startswith("tracknetv3/")]

# Another match, never tuned on (session E's item 9): the Kuwait 2026 men's final highlights, the window
# 60-240 s fixed before anyone looked at it. 1080p at the highest frame rate, no audio; YouTube gave
# format 137 (1080p H.264, 29.97 fps) on 2026-12-02.
KUWAIT_URL = "https://www.youtube.com/watch?v=FqOTXaY-i_w"
KUWAIT_DIR = REPO_ROOT / "data" / "external" / "kuwait_2026"
KUWAIT_DOWNLOAD = KUWAIT_DIR / "FqOTXaY-i_w_060-240s_ytdlp.mp4"
KUWAIT_VIDEO = KUWAIT_DIR / "FqOTXaY-i_w_060-240s.mp4"
KUWAIT_FRAMES, KUWAIT_FPS = 5395, "30000/1001"
# The section download copies whole GOPs, so it starts at the keyframe before 60 s and hides the 69
# pre-roll frames with an edit list: OpenCV then reports 5,464 frames but decodes 5,395, and a seek can
# land on the wrong frame. The pipeline counts frames from the container, so the window is rewritten
# losslessly (x264 -qp 0: the same yuv420p pixels the decoder gives) as exactly the 5,395 frames shown.
KUWAIT_FFMPEG_THREADS = 4          # leave cores free while other work runs


def sha256_of(path: Path) -> str:
    """SHA-256 of a file, read in 1 MB chunks."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fetch_url(url: str, dest: Path) -> None:
    """Download a URL to a file (written to .part first, so an interrupted download is not mistaken for a file)."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    with urllib.request.urlopen(url, timeout=120) as response, part.open("wb") as f:
        for chunk in iter(lambda: response.read(1 << 20), b""):
            f.write(chunk)
    part.replace(dest)


def fetch_weight(relative: str, how: str, source: str) -> None:
    """Fetch one weights file the way its source serves it."""
    dest = WEIGHTS / relative
    dest.parent.mkdir(parents=True, exist_ok=True)     # a fresh machine (the app's image) has no weights/ yet
    if how == "gdown":
        subprocess.run([sys.executable, "-m", "gdown", source, "-O", str(dest)], check=True)
    elif how == "gdown_zip":           # TrackNetV3: one zip with both checkpoints, unpacked flat
        archive = dest.parent / "TrackNetV3_ckpts.zip"
        subprocess.run([sys.executable, "-m", "gdown", source, "-O", str(archive)], check=True)
        with zipfile.ZipFile(archive) as z:
            for name in z.namelist():
                if name.endswith(".pt"):
                    (dest.parent / Path(name).name).write_bytes(z.read(name))
        archive.unlink()
    elif how == "url":
        fetch_url(source, dest)
    elif how == "url_zip":             # RTMPose: the zip holds 20230831/rtmpose_onnx/<model>/...
        archive = WEIGHTS / "rtmpose" / "rtmpose-m_body7.zip"
        fetch_url(source, archive)
        with zipfile.ZipFile(archive) as z:
            z.extractall(WEIGHTS / "rtmpose")       # extractall drops absolute paths and ".." parts
    elif how == "huggingface":         # open_clip reads the Hugging Face cache layout under weights/open_clip/
        from huggingface_hub import hf_hub_download
        hf_hub_download(source, OPEN_CLIP_FILE, cache_dir=str(WEIGHTS / "open_clip"))
    else:
        raise ValueError(f"unknown way to fetch {relative}: {how}")


def check_weights(fetch: bool, files: list[tuple] = WEIGHT_FILES) -> list[str]:
    """Fetch missing weights (if asked), then check every SHA-256; returns the problems."""
    problems = []
    for relative, how, source, expected in files:
        path = WEIGHTS / relative
        if not path.exists() and fetch:
            fetch_weight(relative, how, source)
        actual = sha256_of(path) if path.exists() else "missing"
        print(f"{'ok ' if actual == expected else 'BAD'}  {relative}  {actual}")
        if actual != expected:
            problems.append(f"{relative}: {actual}, expected {expected}")
    return problems + check_transnetv2()


def check_transnetv2() -> list[str]:
    """The TransNetV2 weights inside the installed transnetv2-pytorch package."""
    import transnetv2_pytorch
    path = Path(transnetv2_pytorch.__file__).parent / "transnetv2-pytorch-weights.pth"
    actual = sha256_of(path) if path.exists() else "missing"
    print(f"{'ok ' if actual == TRANSNETV2_SHA256 else 'BAD'}  transnetv2-pytorch-weights.pth (in the package)  {actual}")
    return [] if actual == TRANSNETV2_SHA256 else [f"transnetv2-pytorch-weights.pth: {actual}"]


def fetch_video() -> None:
    """The video in the exact format the pipeline used (falls back to download_data.py's rule if YouTube
    no longer offers it; the frame check below then says whether the file still matches)."""
    import yt_dlp
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from download_data import VIDEO_FORMAT
    options = {"format": f"{VIDEO_FORMAT_USED}/{VIDEO_FORMAT}", "merge_output_format": "mp4", "noplaylist": True,
               "outtmpl": str(VIDEO.parent / "%(id)s.%(ext)s"), "js_runtimes": {"node": {}}}
    VIDEO.parent.mkdir(parents=True, exist_ok=True)
    with yt_dlp.YoutubeDL(options) as ydl:
        info = ydl.extract_info(VIDEO_URL, download=True)
        print(f"yt-dlp picked format {info['format_id']} (the pipeline used {VIDEO_FORMAT_USED})")


def check_video() -> list[str]:
    """Frame count, frame rate and size by ffprobe (packets counted, not decoded); the SHA-256 for information."""
    if not VIDEO.exists():
        return [f"{VIDEO.relative_to(REPO_ROOT)} is missing"]
    probe = json.loads(subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
         "stream=nb_read_packets,r_frame_rate,width,height", "-of", "json", str(VIDEO)],
        check=True, capture_output=True, text=True).stdout)["streams"][0]
    found = (int(probe["nb_read_packets"]), probe["r_frame_rate"], (probe["width"], probe["height"]))
    wanted = (VIDEO_FRAMES, VIDEO_FPS, VIDEO_SIZE)
    sha = sha256_of(VIDEO)
    print(f"{'ok ' if found == wanted else 'BAD'}  video: {found[0]} frames at {found[1]}, {found[2][0]}x{found[2][1]}"
          f"; sha256 {sha} ({'the same file' if sha == VIDEO_SHA256_OURS else 'a different file from ours'})")
    return [] if found == wanted else [f"video: {found}, expected {wanted}: frame numbers would not match the labels"]


def fetch_kuwait() -> None:
    """The Kuwait window: yt-dlp's section download, then the lossless rewrite (see KUWAIT_FRAMES)."""
    KUWAIT_DIR.mkdir(parents=True, exist_ok=True)
    if not KUWAIT_DOWNLOAD.exists():
        subprocess.run([sys.executable, "-m", "yt_dlp", "-f", "bv*[height<=1080]", "-S", "fps,res,vcodec:h264",
                        "--download-sections", "*60-240", "--js-runtimes", "node", "--no-playlist",
                        "-o", str(KUWAIT_DOWNLOAD), KUWAIT_URL], check=True)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(KUWAIT_DOWNLOAD), "-an", "-c:v", "libx264", "-qp", "0",
                    "-preset", "veryfast", "-pix_fmt", "yuv420p", "-threads", str(KUWAIT_FFMPEG_THREADS),
                    str(KUWAIT_VIDEO)], check=True)


def check_kuwait() -> list[str]:
    """The Kuwait window's frame count (decoded and reported must agree) and frame rate."""
    if not KUWAIT_VIDEO.exists():
        return [f"{KUWAIT_VIDEO.relative_to(REPO_ROOT)} is missing"]
    import cv2
    capture = cv2.VideoCapture(str(KUWAIT_VIDEO))
    reported = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
    decoded = 0
    while capture.grab():
        decoded += 1
    rate = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                      "stream=r_frame_rate", "-of", "json", str(KUWAIT_VIDEO)],
                                     check=True, capture_output=True, text=True).stdout)["streams"][0]["r_frame_rate"]
    good = reported == decoded == KUWAIT_FRAMES and rate == KUWAIT_FPS
    print(f"{'ok ' if good else 'BAD'}  Kuwait window: {decoded} frames decoded, {reported} reported, at {rate}")
    return [] if good else [f"Kuwait window: {decoded} decoded, {reported} reported at {rate}"]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="check what is there; download nothing")
    parser.add_argument("--skip-video", action="store_true")
    parser.add_argument("--kuwait", action="store_true", help="also the Kuwait 2026 window (another match)")
    parser.add_argument("--app", action="store_true",
                        help="only the weights the web app's pipeline loads (no TrackNetV3), and no video")
    args = parser.parse_args()
    problems = check_weights(fetch=not args.check, files=APP_WEIGHT_FILES if args.app else WEIGHT_FILES)
    if not args.skip_video and not args.app:
        if not VIDEO.exists() and not args.check:
            fetch_video()
        problems += check_video()
    if args.kuwait:
        if not KUWAIT_VIDEO.exists() and not args.check:
            fetch_kuwait()
        problems += check_kuwait()
    if problems:
        sys.exit("Problems:\n  " + "\n  ".join(problems))
    print("Everything is in place.")


if __name__ == "__main__":
    main()
