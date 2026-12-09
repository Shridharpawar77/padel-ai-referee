"""The bounce funnel (padel.evaluation.bounce_funnel, src/scripts/bounce_funnel.py) on a synthetic dev shot."""

import json

from conftest import load_script
from padel.io.ball_candidates import candidate_rows, write_candidates
from padel.io.ball_tracks import write_track
from padel.io.labels import save_rallies

SHOT = 31


def label(frame, kind, side, x, y, **extra):
    return {"frame": frame, "type": kind, "x": x, "y": y, "side": side, **extra}


def write_world(root):
    """One dev rally with five labelled bounces, each stopped at a different stage (one added on the second
    look), and an unfinished rally."""
    derived = root / "derived"
    write_candidates(derived / "ball" / "wasb_tennis" / f"shot_{SHOT:03d}.csv",
                     candidate_rows(150, [(502.0, 601.0, 0.9)]) + candidate_rows(250, [(1003.0, 282.0, 0.6)])
                     + candidate_rows(350, [(1003.0, 282.0, 0.7)]))
    write_candidates(derived / "ball" / "tracknetv3" / f"shot_{SHOT:03d}.csv", candidate_rows(201, [(905.0, 300.0, 0.7)]))
    track = [{"frame": f, "visible": 1, "x": 500.0 if f < 200 else 1000.0, "y": 600.0 if f < 200 else 280.0,
              "score": 0.9, "source": "detected"} for f in range(100, 400)]
    write_track(derived / "events" / "ball_tracks" / "wasb_tennis" / f"shot_{SHOT:03d}.csv", track)
    # A court fit every 10 frames: image y 600 px maps to court y 8.9 m (near half), 300 px to 14.4 m (far half).
    H = [[0.01, 0.0, 0.0], [0.0, -1 / 54, 20.0], [0.0, 0.0, 1.0]]
    (derived / "court").mkdir(parents=True)
    samples = [{"frame": f, "ok": True, "H": H} for f in range(100, 401, 10)]
    (derived / "court" / f"shot_{SHOT:03d}.json").write_text(json.dumps({"samples": samples}))
    contacts = [{"frame": 151, "type": "floor", "p": 0.8}, {"frame": 252, "type": "floor", "p": 0.6},
                {"frame": 349, "type": "floor", "p": 0.2}]
    (derived / "events" / "contacts").mkdir(parents=True)
    (derived / "events" / "contacts" / f"shot_{SHOT:03d}.json").write_text(json.dumps({"contacts": contacts}))
    rally = {"rally_id": "r000100", "shot_id": SHOT, "start_frame": 100, "end_frame": 400, "starts_mid_rally": True,
             "cut_before_end": False, "split": "dev", "serve": None, "point_won_by": "near",
             "end_reason": "double_bounce", "contacts": [
                 label(150, "floor", "near", 500.0, 600.0, in_out="in"),       # kept to the end
                 label(200, "floor", "far", 900.0, 300.0, in_out="out"),       # WASB never saw it (TrackNetV3 did)
                 label(250, "glass", "near", 1000.0, 280.0),                   # typed floor; guessed side wrong
                 label(300, "floor", "near", None, None, in_out="unclear"),    # hidden: no candidate either
                 label(350, "floor", "far", 1000.0, 280.0, in_out="in", source="added")]}   # found, typed, but P(real) 0.2
    unfinished = dict(rally, rally_id="r000500", start_frame=500, end_frame=None, contacts=[])
    save_rallies(root / "labels" / "dev" / "rallies.json", {"meta": {"video": "v"}, "rallies": [rally, unfinished]})


def test_each_bounce_is_lost_at_its_first_failing_stage(tmp_path, monkeypatch):
    write_world(tmp_path)
    out = tmp_path / "results" / "funnel_dev"
    monkeypatch.setattr("sys.argv", ["bounce_funnel.py", "--split", "dev", "--labels-dir", str(tmp_path / "labels"),
                                     "--derived", str(tmp_path / "derived"), "--out", str(out),
                                     "--figure", str(tmp_path / "funnel.png")])
    load_script("bounce_funnel").main()
    result = json.loads(out.with_suffix(".json").read_text())
    lost = {b["frame"]: b["lost_at"] for b in result["bounces"]}
    assert lost == {150: None, 200: "wasb_peak", 250: "type_right", 300: "candidate", 350: "asserted"}
    by_frame = {b["frame"]: b for b in result["bounces"]}
    assert by_frame[200]["tracknet_peak"] and by_frame[150]["asserted"]
    assert by_frame[300]["wasb_peak"] is None and by_frame[300]["asserted"] is False
    assert by_frame[350]["nearest_candidate"] == {"frame": 349, "type": "floor", "p": 0.2, "type_source": None,
                                                  "physical_rule": None}
    added = result["table"]["added far"]
    assert added["bounces"] == 1 and added["lost_at"]["asserted"] == 1 and "added near" in result["table"]
    far, near = result["table"]["far"], result["table"]["near"]
    assert far["bounces"] == 2 and far["lost_at"]["wasb_peak"] == 1 and near["kept_to_the_end"] == 1
    # The half comes from the labelled pixel, not the label's side; a bounce with no pixel is unplaced.
    assert by_frame[250]["half"] == "far" and by_frame[250]["side_in_label"] == "near"
    assert by_frame[300]["half"] == "unplaced" and result["table"]["unplaced"]["bounces"] == 1
    assert result["half_vs_label_side"] == {"compared": 4, "disagree": 1}
    assert near["asked"]["wasb_peak"] == 1 and result["unfinished_rallies"] == 1
    assert "Lost at" in out.with_suffix(".md").read_text() and (tmp_path / "funnel.png").stat().st_size > 0
