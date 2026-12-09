"""src/scripts/render_demo_video.py's CRF search: the lowest CRF under the file limit, wherever the search starts."""

import pytest

from conftest import load_script

render = load_script("render_demo_video")
MB = 1000 * 1000


@pytest.mark.parametrize("start", [18, 20, 23, 26])
@pytest.mark.parametrize("fits_from", [18, 21, 25])
def test_the_search_finds_the_lowest_crf_that_fits(tmp_path, monkeypatch, start, fits_from):
    def fake_encode(lossless, out, crf):            # a file shrinks as the CRF rises; it fits from fits_from on
        size = (24 if crf >= fits_from else 30) * MB
        out.write_bytes(b"x")
        return size

    monkeypatch.setattr(render, "encode", fake_encode)
    lossless = tmp_path / "clip.mkv"
    lossless.write_bytes(b"raw")
    result = render.encode_under_limit(lossless, tmp_path / "clip.mp4", start)
    assert result["crf"] == fits_from and not result["over_limit"]
    assert result["outside_brief_range"] == (fits_from > 23)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["clip.mp4"]    # the tries and the lossless file are gone
