"""Tests for the meta block helper (padel.io.meta)."""

import hashlib

from padel.io.meta import make_meta, model_entry, sha256_file


def test_sha256_matches_hashlib(tmp_path):
    path = tmp_path / "weights.bin"
    path.write_bytes(b"padel" * 1000)
    assert sha256_file(path) == hashlib.sha256(b"padel" * 1000).hexdigest()


def test_model_entry_records_name_version_and_hash(tmp_path):
    path = tmp_path / "w.pt"
    path.write_bytes(b"abc")
    entry = model_entry("Model", "1.0", path)
    assert entry == {"name": "Model", "version": "1.0", "weights": "w.pt",
                     "weights_sha256": hashlib.sha256(b"abc").hexdigest()}


def test_meta_has_commit_time_models_and_extras():
    meta = make_meta([{"name": "m", "version": "1"}], threshold=0.5)
    assert len(meta["code"]["commit"]) == 40
    assert isinstance(meta["code"]["dirty"], bool)
    assert meta["created_utc"].endswith("Z")
    assert meta["models"] == [{"name": "m", "version": "1"}]
    assert meta["threshold"] == 0.5
