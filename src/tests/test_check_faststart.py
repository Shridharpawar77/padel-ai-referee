"""src/scripts/check_faststart.py: reading an MP4's top-level boxes and telling whether moov comes before mdat."""

import struct

from conftest import load_script

check = load_script("check_faststart")


def write_boxes(path, kinds_and_payloads):
    """A file of top-level boxes: 4-byte size, 4-byte type, payload."""
    with path.open("wb") as f:
        for kind, payload in kinds_and_payloads:
            f.write(struct.pack(">I4s", 8 + len(payload), kind.encode()) + payload)


def test_moov_before_mdat_passes_and_after_fails(tmp_path):
    fast = tmp_path / "fast.mp4"
    write_boxes(fast, [("ftyp", b"isom"), ("moov", b"x" * 20), ("mdat", b"y" * 100)])
    assert check.top_level_boxes(fast) == ["ftyp", "moov", "mdat"] and check.moov_first(fast)
    slow = tmp_path / "slow.mp4"
    write_boxes(slow, [("ftyp", b"isom"), ("mdat", b"y" * 100), ("moov", b"x" * 20)])
    assert not check.moov_first(slow)


def test_a_64_bit_box_size_is_followed(tmp_path):
    path = tmp_path / "large.mp4"
    with path.open("wb") as f:
        f.write(struct.pack(">I4s", 8 + 4, b"ftyp") + b"isom")
        f.write(struct.pack(">I4sQ", 1, b"mdat", 16 + 50) + b"y" * 50)      # size 1: the real size follows
        f.write(struct.pack(">I4s", 8 + 3, b"moov") + b"abc")
    assert check.top_level_boxes(path) == ["ftyp", "mdat", "moov"]
