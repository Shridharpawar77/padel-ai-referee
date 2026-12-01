"""Tests for the rally-labelling tool (padel.labelling.rally), driven by key names as the window would."""

import numpy as np
import pytest

from conftest import load_script
from padel.io.labels import load_rallies
from padel.labelling.rally import RallyLabelSession, inferred_side
from padel.labelling.rally_store import RallyStore
from padel.labelling.view import FrameView

# Frames 0-3596 are dev, 3597-7192 eval.
DEV_SHOT = {"shot_id": 5, "start_frame": 500, "end_frame": 800}
STRADDLE_SHOT = {"shot_id": 20, "start_frame": 3550, "end_frame": 3650}
EVAL_SHOT = {"shot_id": 31, "start_frame": 4000, "end_frame": 4300}
SHOTS = [DEV_SHOT, STRADDLE_SHOT, EVAL_SHOT]


def new_session(tmp_path, nearest_slot=None):
    store = RallyStore(tmp_path / "labels", "video.mp4")
    return RallyLabelSession(SHOTS, store, nearest_slot), store


def press(session, *keys):
    for key in keys:
        session.handle(key)


def go(session, frame):
    session.go_to_shot(session.shot_index_of(frame))
    session.set_frame(frame)


def test_a_whole_rally_on_eval(tmp_path):
    session, store = new_session(tmp_path)
    go(session, 4010)
    session.click = (900.04, 650.0)
    press(session, "v", "w", "y", "y", "y", "n")            # serve by near_right, lands_in_box = no
    press(session, *["d"] * 20)                              # frame 4030
    session.click = (830.0, 350.0)
    press(session, "1", "i")                                 # floor, inferred far, in
    press(session, "w")                                      # +10: frame 4040
    session.click = (760.0, 300.0)
    press(session, "5", "e")                                 # racket by far_left (e is a slot here)
    press(session, *["w"] * 4)                               # frame 4080
    press(session, "1", "u")                                 # hidden floor contact: no click
    press(session, "e", "n", "1")                            # end: near won, double bounce
    rally = load_rallies(store.path("eval"))["rallies"][0]
    assert (rally["start_frame"], rally["end_frame"], rally["split"]) == (4010, 4081, "eval")
    assert rally["serve"]["server_slot"] == "near_right"
    assert rally["serve"]["checks"]["lands_in_box"] == "no"
    kinds = [(c["frame"], c["type"], c["side"]) for c in rally["contacts"]]
    assert kinds == [(4010, "racket", "near"), (4030, "floor", "far"), (4040, "racket", "far"), (4080, "floor", "near")]
    assert rally["contacts"][3]["x"] is None and rally["contacts"][3]["in_out"] == "unclear"
    assert (rally["point_won_by"], rally["end_reason"]) == ("near", "double_bounce")
    assert session.last_change.startswith("rally r004010 ended")


def test_nothing_is_saved_until_a_multi_key_action_completes_and_esc_cancels(tmp_path):
    session, store = new_session(tmp_path)
    go(session, 520)
    press(session, "b")
    press(session, "d", "1")
    assert session.mode == "in_out"
    press(session, "w")                    # not a navigation key in this mode
    assert session.frame == 521
    press(session, "esc")
    assert session.mode == "normal"
    assert load_rallies(store.path("dev"))["rallies"][0]["contacts"] == []


def test_contacts_need_a_rally(tmp_path):
    session, _ = new_session(tmp_path)
    press(session, "2")
    assert "no rally here" in session.message and session.mode == "normal"


def test_side_inference_and_toggle(tmp_path):
    assert inferred_side([]) == "near"
    assert inferred_side([{"type": "racket", "side": "far"}, {"type": "floor", "side": "near"}]) == "near"
    session, store = new_session(tmp_path)
    go(session, 520)
    press(session, "b", "5", "q", "d", "2")                  # near_left hits; glass inferred far
    assert session.target_rally()["contacts"][1]["side"] == "far"
    press(session, "t")                                       # it was the hitter's own glass
    assert load_rallies(store.path("dev"))["rallies"][0]["contacts"][1]["side"] == "near"


def test_delete_contact_and_serve_then_undo(tmp_path):
    session, store = new_session(tmp_path)
    go(session, 520)
    session.click = (100.0, 100.0)
    press(session, "v", "q", "y", "y", "y", "y", "d", "d", "3")
    press(session, "a", "a", "x")                             # nearest to 520 is the serve hit
    rally = load_rallies(store.path("dev"))["rallies"][0]
    assert rally["serve"] is None and [c["type"] for c in rally["contacts"]] == ["mesh"]
    press(session, "backspace")
    assert load_rallies(store.path("dev"))["rallies"][0]["serve"] is not None


def test_delete_rally_and_undo(tmp_path):
    session, store = new_session(tmp_path)
    go(session, 520)
    press(session, "b", "X")
    assert load_rallies(store.path("dev"))["rallies"] == []
    press(session, "backspace")
    assert len(load_rallies(store.path("dev"))["rallies"]) == 1


def test_straddling_rally_is_saved_apart_with_a_warning(tmp_path):
    session, store = new_session(tmp_path)
    go(session, 3590)
    press(session, "B", *["d"] * 10, "E", "u", "u")
    assert "WARNING" in session.message
    rally = load_rallies(store.path("straddle"))["rallies"][0]
    assert rally["starts_mid_rally"] and rally["cut_before_end"] and rally["split"] == "straddle"
    assert load_rallies(store.path("dev"))["rallies"] == []


def test_rally_rules_on_start_and_end(tmp_path):
    session, _ = new_session(tmp_path)
    go(session, 520)
    press(session, "b", "w", "w", "1", "i", "a", "e")         # end before the floor contact at 540
    assert "contacts after this frame" in session.message and session.mode == "normal"
    press(session, "d", "e", "f", "2")                        # end at 540
    go(session, 530)
    press(session, "b")                                       # inside the finished rally
    assert "inside a finished rally" in session.message
    go(session, 510)
    press(session, "b", "w", "w", "w", "e")                   # 540 is inside the finished rally 520-540
    assert "a later rally is in the way" in session.message and session.mode == "normal"


# ---------------------------------------------- regressions from the code review

def test_playback_stops_while_an_action_is_half_entered(tmp_path):
    session, store = new_session(tmp_path)
    go(session, 600)
    press(session, *["b"] + ["d"] * 10, "e", "n", "1")         # finished rally 600-610
    go(session, 609)
    session.playing = True
    press(session, "1")                                        # floor contact: waits for in/out
    assert session.mode == "in_out" and not session.playing
    session.frame = 612                                        # even if the frame moved on...
    press(session, "i")                                        # ...the contact goes to its own rally
    rally = load_rallies(store.path("dev"))["rallies"][0]
    assert [c["frame"] for c in rally["contacts"]] == [609]


def test_open_rally_does_not_reach_across_a_cut(tmp_path):
    session, _ = new_session(tmp_path)
    go(session, 600)
    press(session, "b", "]", "2")                              # next live shot: a different shot
    assert "no rally here" in session.message
    press(session, "E")
    assert "no open rally here" in session.message and session.mode == "normal"


def test_open_rally_does_not_reach_past_a_later_rally(tmp_path):
    session, _ = new_session(tmp_path)
    go(session, 650)
    press(session, "b", *["d"] * 10, "e", "n", "1")            # finished rally 650-660
    go(session, 600)
    press(session, "b")                                        # open rally at 600
    go(session, 700)
    press(session, "2")
    assert "no rally here" in session.message
    assert session.open_rally()["contacts"] == []


def test_side_flip_refused_when_a_player_slot_fixes_it(tmp_path):
    session, _ = new_session(tmp_path)
    go(session, 520)
    press(session, "b", "5", "q", "t")
    assert "follows its player slot" in session.message
    assert session.target_rally()["contacts"][0]["side"] == "near"


def test_refused_save_changes_no_file(tmp_path):
    session, store = new_session(tmp_path)
    go(session, 520)
    press(session, "b", "w", "e", "n", "1")                    # dev rally 520-530 saved
    before = store.path("dev").read_text()
    session.rallies[0]["contacts"].append({"frame": 9999, "type": "glass", "x": 1.0, "y": 1.0, "side": "far"})
    with pytest.raises(ValueError):
        store.save(session.rallies)
    assert store.path("dev").read_text() == before


def test_navigation_stays_in_the_shot_and_moves_between_live_shots(tmp_path):
    session, _ = new_session(tmp_path)
    assert session.frame == 500
    press(session, "s")
    assert session.frame == 500 and session.message == "start of shot"
    press(session, "]")
    assert session.shot()["shot_id"] == 20 and session.frame == 3550
    session.set_frame(10_000)
    assert session.frame == 3649
    press(session, "[")
    assert session.frame == 500


def test_resume_after_the_last_rally(tmp_path):
    session, _ = new_session(tmp_path)
    go(session, 4010)
    press(session, "b", "w", "e", "n", "3")
    resumed, _ = new_session(tmp_path)
    assert resumed.frame == 4021 and resumed.shot()["shot_id"] == 31


def test_resume_stays_inside_a_shot(tmp_path):
    session, _ = new_session(tmp_path)
    go(session, 790)
    press(session, "b", *["d"] * 9, "e", "n", "1")            # ends on the shot's last frame, 799
    resumed, _ = new_session(tmp_path)
    assert resumed.shot()["shot_id"] == 5 and resumed.frame == 799
    # The rally's shot is no longer live: resume at a valid frame of the first live shot.
    store = RallyStore(tmp_path / "labels", "video.mp4")
    elsewhere = RallyLabelSession([STRADDLE_SHOT, EVAL_SHOT], store)
    assert elsewhere.shot()["shot_id"] == 20 and 3550 <= elsewhere.frame < 3650


def test_resume_inside_an_open_rally(tmp_path):
    session, _ = new_session(tmp_path)
    go(session, 600)
    press(session, "b", "w", "w", "2")
    resumed, _ = new_session(tmp_path)
    assert resumed.frame == 620 and resumed.open_rally()["start_frame"] == 600


def test_nearest_player_only_on_dev_frames(tmp_path):
    session, _ = new_session(tmp_path, nearest_slot=lambda frame, x, y: "far_right")
    go(session, 520)
    session.click = (10.0, 10.0)
    press(session, "b", "6", "enter")
    assert session.target_rally()["contacts"][0]["player_slot"] == "far_right"
    press(session, "e", "n", "6")                              # close it before moving to another shot
    go(session, 4010)
    session.click = (10.0, 10.0)
    press(session, "b", "5", "enter")
    assert "off on eval frames" in session.message and session.mode == "contact_slot"


def test_live_shots_prefer_hand_labels_over_prelabels():
    tool = load_script("label_rally")
    shots = [{"shot_id": i, "start_frame": i * 10, "end_frame": i * 10 + 10} for i in range(3)]
    labels = {"shots": [{"shot_id": 0, "class": "replay"}]}
    prelabels = {0: {"prelabel": "live"}, 1: {"prelabel": "live"}, 2: {"prelabel": "graphic"}}
    assert [s["shot_id"] for s in tool.live_shots(shots, labels, prelabels)] == [1]


def test_render_and_zoom(tmp_path):
    tool = load_script("label_rally")
    session, _ = new_session(tmp_path)
    press(session, "b")
    session.click = (960.0, 540.0)
    press(session, "2", "z", "h")
    view = FrameView(1920, 1080, 1120)
    tool.sync_zoom(session, view)
    assert view.zoom == 2 and view.view_size == (960, 540)
    canvas = tool.render(session, view, np.full((1080, 1920, 3), 100, np.uint8), None, 29.97)
    assert canvas.shape[1] == 1120 + 320
    press(session, "z")
    tool.sync_zoom(session, view)
    assert view.zoom == 1 and view.view_origin == (0, 0)
