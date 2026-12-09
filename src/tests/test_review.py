"""The review: plan determinism, labels from answers (SCHEMA format), the store's save/load/resume, the
time-to-frame mapping against ffprobe, and the server's range requests. Never touches docs/labels/: tmp folders only."""

import json
import subprocess
from fractions import Fraction

import pytest

from conftest import load_script
from padel.io.labels import load_rallies, load_shot_labels, validate_rallies
from padel.review import media
from padel.review.labels_from_answers import rallies_by_split, rally_label, shot_entries
from padel.review.plan import QUOTA, make_plan
from padel.review.store import ReviewStore

FPS = 30000 / 1001


def synthetic_shots() -> list[dict]:
    """30 shots of 10 s spread over the first 4 blocks (two dev, two eval), plus one short and one straddling."""
    shots = [{"shot_id": i, "start_frame": i * 450, "end_frame": i * 450 + 300} for i in range(30)]
    shots.append({"shot_id": 30, "start_frame": 14000, "end_frame": 14050})          # 1.7 s: too short
    shots.append({"shot_id": 31, "start_frame": 3500, "end_frame": 3700})            # crosses the 120 s edge
    return shots


def test_plan_is_deterministic_and_rule_based():
    shots = synthetic_shots()
    first, second = make_plan(shots, [0, 3, 9]), make_plan(shots, [0, 3, 9])
    assert first == second
    order = [item["shot_id"] for item in first["part2_order"]]
    assert 30 not in order and 31 not in order and len(order) == len(set(order)) == 30
    assert [item["split"] for item in first["part2_order"][:4]] == ["eval", "eval", "eval", "dev"]
    assert first["quota"] == QUOTA and first["part1_shots"] == list(range(32))
    assert make_plan(shots, [0, 3, 9], seed=1)["part2_order"] != first["part2_order"]


def test_plan_spreads_each_split_over_its_blocks():
    plan = make_plan(synthetic_shots(), [])
    eval_order = [item["shot_id"] for item in plan["part2_order"] if item["split"] == "eval"]
    blocks = [450 * s // 3596 for s in eval_order[:2]]          # first two eval picks come from different blocks
    assert blocks[0] != blocks[1]


def test_part3_frames_come_from_candidate_live_eval_shots_only():
    plan = make_plan(synthetic_shots(), [9, 10])                  # 9 and 10 start in block 1 (eval)
    assert {row["shot_id"] for row in plan["part3_frames"]} <= {9, 10}
    assert len(plan["part3_frames"]) == 100


def pool_entry() -> dict:
    """Proposals for one dev shot (frames 450-750)."""
    return {"contacts": [
        {"id": 0, "frame": 470, "ball_px": [900.0, 650.0], "type": "racket", "side": "near", "player_slot": "near_right"},
        {"id": 1, "frame": 500, "ball_px": [800.0, 350.0], "type": "floor", "side": "far", "player_slot": None},
        {"id": 2, "frame": 520, "ball_px": [700.0, 300.0], "type": "other", "side": "far", "player_slot": None},
        {"id": 3, "frame": 540, "ball_px": [600.0, 320.0], "type": "glass", "side": "far", "player_slot": None}],
        "rally": {"start_frame": 470, "end_frame": 600, "serve": {"frame": 470, "ball_px": [900.0, 650.0],
                                                                  "player_slot": "near_right"}},
        "track": [], "H": None}


def finished_answer() -> dict:
    return {"status": "done", "contacts_done": True, "misses_done": True,
            "contacts": {"0": {"verdict": "yes"}, "1": {"verdict": "yes", "in_out": "in"},
                         "2": {"verdict": "not_contact"}, "3": {"verdict": "mesh"}},
            "added": [{"frame": 560, "x": 650.0, "y": 600.0, "type": "floor", "side": "near", "in_out": "unclear"}],
            "serve": {"hit_frame": 471, "x": 905.0, "y": 640.0,
                      "checks": {"below_waist": "yes", "bounce_behind_line": "unclear",
                                 "server_behind_line": "yes", "lands_in_box": "yes"}},
            "start_frame": 471, "end_frame": 561, "cut_before_end": False, "winner": "far", "end_reason": "double_bounce"}


def test_rally_label_follows_the_schema():
    rally = rally_label(1, finished_answer(), pool_entry())
    assert validate_rallies({"meta": {}, "rallies": [rally]}, "dev") == []
    assert rally["rally_id"] == "r000471" and rally["start_frame"] == 471 and rally["end_frame"] == 561
    kinds = [(c["frame"], c["type"]) for c in rally["contacts"]]
    assert kinds == [(471, "racket"), (500, "floor"), (540, "mesh"), (560, "floor")]   # 2 rejected; serve snapped
    assert rally["contacts"][0]["player_slot"] == "near_right" and rally["contacts"][-1]["source"] == "added"
    assert rally["serve"]["server_slot"] == "near_right" and not rally["starts_mid_rally"]


def test_unconfirmed_or_skipped_rallies_are_not_labels_and_unfinished_ones_have_no_end():
    assert rally_label(1, {"status": "open", "contacts": {"0": {"verdict": "yes"}}}, pool_entry()) is None
    assert rally_label(1, {**finished_answer(), "status": "skipped"}, pool_entry()) is None
    partial = {**finished_answer(), "end_reason": None, "status": "open"}
    rally = rally_label(1, partial, pool_entry())
    assert rally["end_frame"] is None and rally["point_won_by"] is None
    assert validate_rallies({"meta": {}, "rallies": [rally]}, "dev") == []


def test_no_serve_starts_mid_rally_at_the_confirmed_start():
    answer = {**finished_answer(), "serve": {"none": True}, "start_frame": 480}
    rally = rally_label(1, answer, pool_entry())
    assert rally["starts_mid_rally"] and rally["serve"] is None and rally["start_frame"] == 480
    assert all(c["frame"] >= 480 for c in rally["contacts"])


def test_shot_entries_keep_the_prelabel_and_split():
    shots = [{"shot_id": 1, "start_frame": 450, "end_frame": 750, "prelabel": "live"},
             {"shot_id": 2, "start_frame": 4000, "end_frame": 4100, "prelabel": "replay"}]
    entries = shot_entries({"shot:1": {"class": "live", "missed_cuts": 1, "false_cut": False},
                            "shot:2": {"class": None, "missed_cuts": 1}}, shots)
    assert entries == [{"shot_id": 1, "start_frame": 450, "end_frame": 750, "split": "dev", "class": "live",
                        "missed_cuts": 1, "false_cut": False, "prelabel": "live"}]


def make_review_dir(tmp_path) -> tuple:
    """A review folder with a plan and proposals for two shots (one dev, one eval), and an empty labels folder."""
    review, labels = tmp_path / "review", tmp_path / "labels"
    review.mkdir()
    shots = [{"shot_id": 1, "start_frame": 450, "end_frame": 750, "split": "dev", "prelabel": "live", "p_live": 0.9},
             {"shot_id": 2, "start_frame": 4000, "end_frame": 4300, "split": "eval", "prelabel": "live", "p_live": 0.9}]
    plan = {"seed": 7, "quota": {"eval": 1, "dev": 1}, "part1_shots": [1, 2],
            "part2_order": [{"shot_id": 2, "split": "eval"}, {"shot_id": 1, "split": "dev"}], "part3_frames": []}
    eval_entry = {**pool_entry(), "contacts": [], "rally": None}
    proposals = {"meta": {"proposals_commit": "abc123"}, "shots": shots, "part3": [],
                 "pool": {"1": pool_entry(), "2": eval_entry}}
    (review / "plan.json").write_text(json.dumps(plan))
    (review / "proposals.json").write_text(json.dumps(proposals))
    shots_file = tmp_path / "shots.json"
    shots_file.write_text("{}")
    return review, labels, shots_file


def test_store_saves_each_answer_at_once_and_resumes(tmp_path):
    review, labels, shots_file = make_review_dir(tmp_path)
    store = ReviewStore(review, labels, shots_file)
    assert store.answer("shot:1", {"class": "live", "missed_cuts": 0, "false_cut": False}) == []
    assert store.answer("rally:1", finished_answer()) == []
    saved = load_shot_labels(labels / "shots_rotterdam.json")
    assert saved["meta"]["model_assisted"] is True and saved["meta"]["proposals_commit"] == "abc123"
    dev = load_rallies(labels / "dev" / "rallies.json")
    assert [r["rally_id"] for r in dev["rallies"]] == ["r000471"] and dev["meta"]["model_assisted"]
    assert load_rallies(labels / "eval" / "rallies.json")["rallies"] == []
    resumed = ReviewStore(review, labels, shots_file)                    # a restart reads the answers back
    assert resumed.answers == store.answers
    assert resumed.answer("rally:1", None) == [] and "rally:1" not in resumed.answers


def test_store_reports_a_refused_label_file_but_keeps_the_answer(tmp_path):
    review, labels, shots_file = make_review_dir(tmp_path)
    store = ReviewStore(review, labels, shots_file)
    problems = store.answer("shot:1", {"class": "not-a-class", "missed_cuts": 0, "false_cut": False})
    assert problems and "not-a-class" in problems[0]
    assert ReviewStore(review, labels, shots_file).answers["shot:1"]["class"] == "not-a-class"


def test_time_to_frame_mapping_matches_ffprobe_on_a_cut_clip(tmp_path):
    source = tmp_path / "source.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=320x180:rate=30000/1001",
                    "-frames:v", "120", "-pix_fmt", "yuv420p", str(source)], check=True)
    clip = tmp_path / "clip.mp4"
    media.cut_clip(source, 37, 97, clip)
    timing = media.check_clip_timing(clip, 60)
    assert timing["ok"], timing
    times = media.frame_times(clip)
    assert [media.time_to_frame(t, 37) for t in times] == list(range(37, 97))
    # The page seeks to the middle of a frame's display time; that time maps back to the same frame.
    assert all(media.time_to_frame((i + 0.5) / FPS, 37) in (37 + i, 38 + i) for i in range(60))
    assert media.time_to_frame((5 + 0.4) / FPS, 37) == 42


def test_range_requests_are_parsed_for_video_seeking():
    server = load_script("review_server")
    assert server.byte_range("bytes=0-99", 1000) == (0, 99)
    assert server.byte_range("bytes=500-", 1000) == (500, 999)
    assert server.byte_range("bytes=-200", 1000) == (800, 999)
    assert server.byte_range("bytes=900-5000", 1000) == (900, 999)
    assert server.byte_range(None, 1000) is None


def test_media_paths_cannot_escape_their_folder(tmp_path):
    server = load_script("review_server")
    (tmp_path / "a.txt").write_text("x")
    assert server.inside(tmp_path, "a.txt") == (tmp_path / "a.txt").resolve()
    assert server.inside(tmp_path, "../" + tmp_path.name + "/a.txt") is not None
    assert server.inside(tmp_path / "sub", "../a.txt") is None
