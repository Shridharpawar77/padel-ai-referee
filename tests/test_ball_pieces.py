"""Session G's clean ball (padel.viz.ball_pieces) on synthetic tracks."""

import numpy as np
import pytest

from padel.viz import ball_pieces as bp


def parabola(frames, x0=500.0, vx=8.0, y0=600.0, vy=-20.0, g=1.2, kind="detected"):
    """Track points of a ball flying on a clean image parabola, one per frame."""
    return [[f, x0 + vx * (f - frames[0]), y0 + vy * (f - frames[0]) + g * (f - frames[0]) ** 2, kind] for f in frames]


def test_split_at_long_gaps_and_at_contacts_only():
    points = parabola(range(0, 10)) + parabola(range(15, 25)) + parabola(range(32, 40))
    pieces = bp.split_pieces(points, contact_frames=[20])
    # a 5-frame gap (10-14) keeps one piece; the contact at 20 splits; a 7-frame gap (25-31) splits
    assert [(p["points"][0][0], p["points"][-1][0]) for p in pieces] == [(0, 19), (20, 24), (32, 39)]
    assert pieces[0]["end_contact"] == 20 and pieces[1]["start_contact"] == 20
    longer = bp.split_pieces(parabola(range(0, 10)) + parabola(range(17, 25)), [])
    assert len(longer) == 2 and longer[1]["start_contact"] is None             # a 7-frame gap splits


def test_rejoin_keeps_a_bounce_apart_and_mends_a_contact_that_bent_nothing():
    straight = parabola(range(0, 20))
    mended = bp.rejoin_unbent(bp.split_pieces(straight, [10]))
    assert len(mended) == 1                                                    # one smooth flight across frame 10
    down = parabola(range(0, 10), vy=20.0, g=0.0)
    up = parabola(range(10, 20), x0=down[-1][1] + 8, y0=down[-1][2], vy=-20.0, g=0.0)
    bounced = bp.rejoin_unbent(bp.split_pieces(down + up, [10]))
    assert len(bounced) == 2 and bounced[1]["start_contact"] == 10             # the V stays two pieces


def test_a_clean_flight_passes_every_gate():
    piece = bp.split_pieces(parabola(range(0, 12)), [])[0]
    curve = bp.fit_curve(piece, [])
    assert curve["source"] == "quadratic" and curve["rms_px"] < 1e-6
    assert bp.failed_gates(piece, curve, {}, continues_shown=False) == []


def test_each_gate_hides_what_it_should():
    short = bp.split_pieces(parabola(range(0, 6)), [])[0]
    assert "fewer than 8 detected frames" in bp.failed_gates(short, bp.fit_curve(short, []), {}, False)
    filled = parabola(range(0, 10)) + parabola(range(10, 20), kind="interpolated")
    sparse = bp.split_pieces(filled, [])[0]
    assert "under 60% of its frames detected" in bp.failed_gates(sparse, bp.fit_curve(sparse, []), {}, False)
    rng = np.random.default_rng(0)
    noisy = [[f, x + rng.normal(0, 12), y + rng.normal(0, 12), k] for f, x, y, k in parabola(range(0, 12))]
    piece = bp.split_pieces(noisy, [])[0]
    assert "off its fitted curve" in bp.failed_gates(piece, bp.fit_curve(piece, []), {}, False)
    still = bp.split_pieces([[f, 300.0 + (f % 2), 200.0, "detected"] for f in range(12)], [])[0]
    assert "does not move" in bp.failed_gates(still, bp.fit_curve(still, []), {}, False)


def test_a_start_on_a_head_is_hidden_unless_it_carries_on_a_shown_piece():
    piece = bp.split_pieces(parabola(range(0, 12)), [])[0]
    head = {0: [[480.0, 590.0, 520.0, 800.0]]}                    # the first point (500, 600) is in the top 18%
    curve = bp.fit_curve(piece, [])
    assert "starts on a player's head or feet" in bp.failed_gates(piece, curve, head, continues_shown=False)
    assert bp.failed_gates(piece, curve, head, continues_shown=True) == []
    body = {0: [[480.0, 500.0, 520.0, 800.0]]}                    # the point is mid-body: not a head or a shoe
    assert bp.failed_gates(piece, curve, body, continues_shown=False) == []


def test_a_3d_flight_spanning_the_piece_gives_the_curve():
    points = parabola(range(5, 15))
    flight = {"first": 0, "last": 20, "points_px": [[500.0 + 8 * (f - 5), 600.0 - 20 * (f - 5) + 1.2 * (f - 5) ** 2]
                                                    for f in range(0, 21)],
              "points_m": [[5.0, 12.0, 1.0]] * 21}
    curve = bp.fit_curve(bp.split_pieces(points, [])[0], [flight])
    assert curve["source"] == "flight" and curve["rms_px"] < 1e-6
    behind = dict(flight, points_m=[[5.0, 21.0, 1.0]] * 21)
    assert bp.reflection_note(bp.fit_curve(bp.split_pieces(points, [])[0], [behind])) == "3D fit behind the glass"


def test_ring_is_full_on_the_curve_dims_through_a_short_gap_then_fades():
    assert bp.ring_alpha(0) == 1.0
    assert bp.ring_alpha(1) == bp.ring_alpha(3) == bp.RING_DIM_ALPHA
    assert 0 < bp.ring_alpha(4) < bp.RING_DIM_ALPHA and bp.ring_alpha(10) == 0.0
    points = parabola(range(0, 10)) + parabola(range(10, 13), kind="interpolated")
    piece = bp.split_pieces(points, [])[0]
    ring = bp.ring_frames(bp.fit_curve(piece, []), piece)
    alphas = {int(f): a for f, _, _, a in ring}
    assert alphas[9] == 1.0 and alphas[10] == alphas[12] == bp.RING_DIM_ALPHA
    assert max(alphas) == 12                                       # no ring past the curve's last frame


def test_clean_ball_on_a_synthetic_clip():
    overlay = {"source_start_frame": 100, "ball": parabola(range(0, 12)) + parabola(range(30, 34)),
               "flights": [], "players": []}
    rows = [{"event": "contact", "frame": 5, "source_frame": 105, "surface": "floor", "court_m": [5.0, 15.0],
             "minimap": "in"}]
    H = np.diag([0.01, 0.02, 1.0])                                # image px -> court m
    clean = bp.clean_ball(overlay, rows, np.array([100]), [H])
    # the contact at 5 bends nothing on this parabola, so only the gap (12-29) splits
    assert clean["counts"]["pieces"] == 2 and clean["counts"]["shown"] == 1
    assert clean["counts"]["hidden_by_gate"]["fewer than 8 detected frames"] >= 1
    mark = clean["bounces"][0]
    assert mark["frame"] == 5 and mark["colour"] == "in"
    assert np.allclose(np.mean(mark["px"], axis=0), [500.0, 750.0], atol=1.0)   # court (5, 15) m through H^-1


def v_shape():
    """A bounce the rally log missed: 12 frames down, then 12 up, with no contact between them."""
    down = parabola(range(0, 12), vy=20.0, g=0.0)
    return down + parabola(range(12, 24), x0=down[-1][1] + 8, y0=down[-1][2], vy=-20.0, g=0.0)


def test_a_missed_bounce_is_cut_where_the_path_bends(monkeypatch):
    piece = bp.split_pieces(v_shape(), [])[0]
    parts = bp.split_at_bends(piece)
    assert [(p["points"][0][0], p["points"][-1][0]) for p in parts] == [(0, 11), (12, 23)]
    assert parts[1]["start_contact"] == 12 and parts[1]["start_bend"] and parts[0]["end_contact"] == 12
    overlay = {"source_start_frame": 0, "ball": v_shape(), "flights": [], "players": []}
    clean = bp.clean_ball(overlay, [])
    assert clean["counts"]["shown"] == 2 and clean["counts"]["bend_cuts"] == 1
    assert [p["starts_at_bend"] for p in clean["pieces"]] == [False, True]
    gap = [p if not 10 <= p[0] <= 12 else p[:3] + ["interpolated"] for p in v_shape()]   # the turn is unseen
    left, right = bp.split_at_bends(bp.split_pieces(gap, [])[0])
    assert left["points"][-1][0] == 9 and right["points"][0][0] == 13      # the gap belongs to neither side
    assert bp.curve_frames(left)[-1] == 9                                  # 4 frames from the cut: no carry
    monkeypatch.setattr(bp, "SPLIT_AT_BENDS", False)                       # the switch brings back G's drawing
    assert bp.clean_ball(overlay, [])["counts"] == {"pieces": 1, "shown": 0, "bend_cuts": 0, "reflection_notes": 0,
                                                    "hidden_by_gate": {"off its fitted curve": 1}}


def test_no_cut_without_a_turn():
    rng = np.random.default_rng(1)
    noisy = [[f, x + rng.normal(0, 12), y + rng.normal(0, 12), k] for f, x, y, k in parabola(range(0, 30), g=0.0)]
    piece = bp.split_pieces(noisy, [])[0]
    assert bp.split_at_bends(piece) == [piece]                              # noise, not a bend: one piece, hidden
    straight = np.array([[f, 10.0 * f, 5.0 * f] for f in range(20)])
    assert not bp.path_turns(straight[:10], straight[10:], 10)
    slower = np.array([[f, 10.0 * f if f < 10 else 90 + 5.0 * (f - 9), 0.0] for f in range(20)])
    assert bp.path_turns(slower[:10], slower[10:], 10)                      # half the speed: a glass bounce


def test_the_rms_limit_grows_with_speed_up_to_ten_px(monkeypatch):
    slow = np.array([[f, 4.0 * f, 0.0] for f in range(10)])
    fast = np.array([[f, 30.0 * f, 0.0] for f in range(10)])
    very_fast = np.array([[f, 80.0 * f, 0.0] for f in range(10)])
    assert bp.rms_limit(slow) == bp.MAX_FIT_RMS_PX
    assert bp.rms_limit(fast) == pytest.approx(7.5)                         # a quarter of 30 px per frame
    assert bp.rms_limit(very_fast) == bp.MAX_FAST_RMS_PX
    monkeypatch.setattr(bp, "SPEED_SCALED_RMS", False)
    assert bp.rms_limit(fast) == bp.MAX_FIT_RMS_PX


@pytest.mark.parametrize("gap", [6, 7])
def test_gap_limit_is_six_missing_frames(gap):
    points = parabola(range(0, 10)) + parabola(range(10 + gap, 20 + gap))
    assert len(bp.split_pieces(points, [])) == (1 if gap <= bp.MAX_GAP_FRAMES else 2)
