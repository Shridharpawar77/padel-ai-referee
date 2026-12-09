"""Check that MP4 files can start playing before they finish downloading: the moov box must come before mdat.

A browser needs the moov box (the index of every frame) before it can play
anything; if it sits after the media data, the whole file has to arrive
first. With --fix, a file that fails is remuxed in place with
`ffmpeg -c copy -movflags +faststart` (no re-encode, the frames stay the same).

Usage:
    python src/scripts/check_faststart.py [--fix] FILE_OR_FOLDER ...
"""

from __future__ import annotations

import argparse
import struct
import subprocess
from pathlib import Path

HEADER_BYTES = 8           # a box starts with its size (4 bytes, big-endian) and its type (4 bytes)
LARGE_SIZE_BYTES = 8       # size 1 means a 64-bit size follows the type


def top_level_boxes(path: Path) -> list[str]:
    """The types of an MP4 file's top-level boxes, in file order."""
    types, offset, end = [], 0, path.stat().st_size
    with path.open("rb") as f:
        while offset + HEADER_BYTES <= end:
            f.seek(offset)
            size, kind = struct.unpack(">I4s", f.read(HEADER_BYTES))
            if size == 1:
                size = struct.unpack(">Q", f.read(LARGE_SIZE_BYTES))[0]
            elif size == 0:                     # the box runs to the end of the file
                size = end - offset
            types.append(kind.decode("latin-1"))
            offset += size
    return types


def moov_first(path: Path) -> bool:
    """Does the moov box come before the mdat box?"""
    boxes = top_level_boxes(path)
    return "moov" in boxes and "mdat" in boxes and boxes.index("moov") < boxes.index("mdat")


def remux_faststart(path: Path) -> None:
    """Rewrite a file with its moov box first, copying the streams (no re-encode)."""
    temporary = path.with_name(path.stem + ".faststart" + path.suffix)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(path), "-c", "copy", "-movflags", "+faststart",
                    str(temporary)], check=True)
    temporary.replace(path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument("--fix", action="store_true", help="remux the files that fail")
    args = parser.parse_args()
    files = sorted(f for p in args.paths for f in ([p] if p.is_file() else p.rglob("*.mp4")))
    for f in files:
        ok = moov_first(f)
        if not ok and args.fix:
            remux_faststart(f)
            print(f"{f}: moov after mdat, remuxed; now moov first: {moov_first(f)}")
        else:
            print(f"{f}: {'moov first' if ok else 'moov AFTER mdat'} ({' '.join(top_level_boxes(f))})")


if __name__ == "__main__":
    main()
