"""The demo clip rule (padel.viz.clips) on a synthetic shot list."""

from fractions import Fraction

from padel.viz.clips import choose_clips, eligible_shots, is_good_court_fit, not_a_point

FPS = Fraction(30000, 1001)
BLOCK_FRAMES = 3596      # first frame of the eval block at 120 s: ceil(120 * 30000 / 1001)


def shot(shot_id: int, start: int, seconds: float) -> dict:
    return {"shot_id": shot_id, "start_frame": start, "end_frame": start + round(seconds * float(FPS))}


def test_court_verdicts():
    assert is_good_court_fit("ok") and is_good_court_fit("ok (montage)")
    assert not is_good_court_fit("not ok") and not is_good_court_fit(None)


def test_rule_keeps_dev_live_well_fitted_long_shots_longest_first():
    shots = [
        shot(1, 0, 10.0),                     # dev, eligible
        shot(2, 400, 20.0),                   # dev, eligible, longest
        shot(3, 1100, 5.0),                   # too short
        shot(4, 1400, 15.0),                  # not live
        shot(5, 2000, 15.0),                  # court not ok
        shot(6, BLOCK_FRAMES - 100, 12.0),    # straddles the 120 s edge
        shot(7, BLOCK_FRAMES + 10, 30.0),     # eval
        shot(8, 2500, 12.0),                  # dev, eligible
    ]
    live = {1, 2, 3, 5, 6, 7, 8}
    verdicts = {i: "ok (montage)" for i in range(1, 9)}
    verdicts[5] = "not ok"
    eligible = eligible_shots(shots, live, verdicts, FPS)
    assert [s["shot_id"] for s in eligible] == [2, 8, 1]
    main, spares = choose_clips(eligible)
    assert [s["shot_id"] for s in main] == [2, 8, 1] and spares == []


def test_shots_the_reviewer_marked_as_not_a_point_are_left_out():
    answers = {"rally:2": {"status": "skipped"}, "rally:8": {"status": "done"}, "shot:2": {"class": "live"}}
    shot_labels = [{"shot_id": 1, "class": "live"}, {"shot_id": 8, "class": "replay"}]
    left_out = not_a_point(answers, shot_labels)
    assert left_out == {2, 8}                      # 2: rally skipped (Z); 8: labelled a replay
    shots = [shot(1, 0, 10.0), shot(2, 400, 20.0), shot(8, 2500, 12.0)]
    eligible = eligible_shots(shots, {1, 2, 8}, {1: "ok", 2: "ok", 8: "ok"}, FPS, left_out=left_out)
    assert [s["shot_id"] for s in eligible] == [1]
    assert not_a_point({}, []) == set()            # a video nobody reviewed: nothing left out


def test_an_app_run_has_a_clip_for_every_shot_with_a_rally_log_in_time_order():
    # Session S (build_demo.py --every-rally, the web app's runs): no length, court or live rule beyond the log.
    from padel.viz.clips import every_rally_shots
    shots = [shot(1, 900, 3.0), shot(2, 0, 20.0), shot(3, 400, 10.0), shot(4, 1500, 8.0)]
    chosen = every_rally_shots(shots, rally_ids={1, 2, 3}, verdicts={2: "ok (self-check)"}, fps=FPS)
    assert [s["shot_id"] for s in chosen] == [2, 3, 1]                  # every rally log, by time; 4 has no log
    assert chosen[0]["split"] == "unseen" and chosen[0]["court_verdict"] == "ok (self-check)"
    assert chosen[2]["seconds"] == 3.0 and chosen[1]["court_verdict"] is None
