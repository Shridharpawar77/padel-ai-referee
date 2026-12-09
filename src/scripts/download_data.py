"""Download the primary footage and the PadelTracker100 v2 labels.

What it fetches:
  1. The Premier Padel Rotterdam 2026 women's final highlights from YouTube
     into data/raw/<video_id>.mp4, then prints ffprobe info for it.
  2. The PadelTracker100 v2 files from Zenodo into
     data/external/padeltracker100/, unzipping any .zip files.
     The dataset's own videos live on YouTube and are skipped for now.

Usage:
    python src/scripts/download_data.py
    python src/scripts/download_data.py --skip-video
    python src/scripts/download_data.py --skip-padeltracker

Needs ffmpeg and ffprobe on PATH (yt-dlp uses ffmpeg to merge video and audio),
and node on PATH (yt-dlp needs a JavaScript runtime for YouTube).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import urllib.request
import zipfile
from fractions import Fraction
from pathlib import Path

import yt_dlp
from tqdm import tqdm

from padel import paths

REPO_ROOT = paths.ROOT
RAW_DIR = REPO_ROOT / "data" / "raw"
PADELTRACKER_DIR = REPO_ROOT / "data" / "external" / "padeltracker100"

VIDEO_URL = "https://www.youtube.com/watch?v=MO6ZyevAtdU"

# https://zenodo.org/records/14653706/latest resolved to record 17020011
# (the second and newest version, i.e. v2) on 2026-12-01. We pin the record
# id so that a future v3 does not silently change our training data.
PADELTRACKER_RECORD_ID = "17020011"
ZENODO_API = "https://zenodo.org/api/records"

# Format choice, checked against `yt-dlp -F` on 2026-12-01:
#   - Height capped at 1080.
#   - Highest frame rate first: for ball tracking, temporal resolution matters
#     more than 1080p vs 720p. (This video is 29.97 fps at every height, so
#     the rule changes nothing today.)
#   - Prefer H.264 (avc1) so OpenCV and ffmpeg decode it everywhere, including
#     Colab and Kaggle. Fall back to any codec if no H.264 stream exists.
#   - Among the rest, highest listed bitrate wins, aiming for fewer compression
#     artefacts on a small, fast ball. On 2026-12-01 this picked format 270
#     (1080p H.264 over HLS), which yt-dlp listed at about 4.7 Mb/s. The file
#     that arrived is about 1.96 Mb/s, the same as format 137, so the listing
#     was only an estimate and this rule gained nothing for this video.
#   - "lang" first so the audio is the original-language track. The video
#     also carries seven dubbed audio tracks.
VIDEO_FORMAT = (
    "bv*[height<=1080][vcodec^=avc1]+ba[ext=m4a]"
    "/bv*[height<=1080]+ba"
    "/b[height<=1080]"
)
VIDEO_FORMAT_SORT = ["lang", "fps", "res", "br"]


def download_video(url: str, out_dir: Path) -> Path:
    """Download one YouTube video with audio into out_dir and return its path."""
    out_dir.mkdir(parents=True, exist_ok=True)
    options = {
        "format": VIDEO_FORMAT,
        "format_sort": VIDEO_FORMAT_SORT,
        "merge_output_format": "mp4",
        "outtmpl": str(out_dir / "%(id)s.%(ext)s"),
        "noplaylist": True,
        # yt-dlp needs a JavaScript runtime to solve YouTube's challenges.
        # Deno is its default; we use node because it is more often installed.
        "js_runtimes": {"node": {}},
    }
    with yt_dlp.YoutubeDL(options) as ydl:
        info = ydl.extract_info(url, download=True)
        print(f"Picked format {info['format_id']}: {info['format']}")
        return Path(ydl.prepare_filename(info)).with_suffix(".mp4")


def md5_of(path: Path) -> str:
    digest = hashlib.md5()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fetch_json(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=60) as response:
        return json.load(response)


def download_file(url: str, dest: Path) -> None:
    """Stream url to dest with a progress bar."""
    with urllib.request.urlopen(url, timeout=60) as response:
        total = int(response.headers.get("Content-Length", 0))
        with dest.open("wb") as f, tqdm(
            total=total, unit="B", unit_scale=True, desc=dest.name
        ) as bar:
            for chunk in iter(lambda: response.read(1 << 20), b""):
                f.write(chunk)
                bar.update(len(chunk))


def download_padeltracker(record_id: str, out_dir: Path) -> None:
    """Download every file of a Zenodo record, check its md5, unzip zips."""
    out_dir.mkdir(parents=True, exist_ok=True)
    record = fetch_json(f"{ZENODO_API}/{record_id}")
    print(f"Zenodo record {record['id']}: {record['metadata']['title']}")
    print(f"DOI {record['doi']}, licence {record['metadata']['license']['id']}")

    for entry in record["files"]:
        dest = out_dir / entry["key"]
        expected_md5 = entry["checksum"].removeprefix("md5:")
        if dest.exists() and md5_of(dest) == expected_md5:
            print(f"{dest.name}: already downloaded")
        else:
            download_file(entry["links"]["self"], dest)
            if md5_of(dest) != expected_md5:
                raise RuntimeError(f"md5 mismatch for {dest}")

        if dest.suffix == ".zip":
            unzip_dir = out_dir / dest.stem
            # zipfile.extractall drops absolute paths and ".." parts, so a
            # malformed archive cannot write outside unzip_dir.
            with zipfile.ZipFile(dest) as archive:
                archive.extractall(unzip_dir)
            print(f"{dest.name}: unzipped to {unzip_dir.relative_to(REPO_ROOT)}")


def probe_video(path: Path) -> dict:
    """Return ffprobe's view of a video: fps, resolution, duration, frames, audio.

    The frame count comes from counting video packets (-count_packets), which
    reads the whole file but does not decode it. Container metadata alone can
    be missing or wrong.
    """
    command = [
        "ffprobe", "-v", "error", "-count_packets",
        "-show_entries",
        "stream=index,codec_type,codec_name,width,height,r_frame_rate,"
        "avg_frame_rate,nb_read_packets,channels,sample_rate"
        ":format=duration,size,bit_rate",
        "-of", "json", str(path),
    ]
    probe = json.loads(subprocess.run(command, check=True, capture_output=True).stdout)
    video = next(s for s in probe["streams"] if s["codec_type"] == "video")
    audio = [s for s in probe["streams"] if s["codec_type"] == "audio"]
    return {
        "file": str(path.relative_to(REPO_ROOT)),
        "video_codec": video["codec_name"],
        "resolution": f"{video['width']}x{video['height']}",
        # r_frame_rate is the nominal rate; avg_frame_rate is frames / duration.
        # If they differ, the file has a variable frame rate.
        "fps_nominal": float(Fraction(video["r_frame_rate"])),
        "fps_average": round(float(Fraction(video["avg_frame_rate"])), 4),
        "duration_s": round(float(probe["format"]["duration"]), 3),
        "frame_count": int(video["nb_read_packets"]),
        "audio_codec": audio[0]["codec_name"] if audio else None,
        "audio_channels": audio[0].get("channels") if audio else None,
        "audio_sample_rate": audio[0].get("sample_rate") if audio else None,
        "size_mb": round(int(probe["format"]["size"]) / 1e6, 1),
        "bit_rate_kbps": round(int(probe["format"]["bit_rate"]) / 1e3),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--skip-video", action="store_true")
    parser.add_argument("--skip-padeltracker", action="store_true")
    args = parser.parse_args()

    if not args.skip_video:
        video_path = download_video(VIDEO_URL, RAW_DIR)
        print(json.dumps(probe_video(video_path), indent=2))

    if not args.skip_padeltracker:
        download_padeltracker(PADELTRACKER_RECORD_ID, PADELTRACKER_DIR)


if __name__ == "__main__":
    main()
