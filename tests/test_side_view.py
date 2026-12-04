"""Session G's side-view physics checks and inferred arcs (padel.viz.side_view) on synthetic paths."""

import numpy as np
import pytest

from padel.viz import side_view as sv

FPS = 30.0


def straight(p0, p1, frames):
    """frames + 1 points from p0 to p1 (m), evenly spaced."""
    return np.linspace(p0, p1, frames + 1)


def no_next(frame):
    return None


def test_net_height_sags_from_the_posts_to_the_centre():
    assert sv.net_height_at(0.0) == pytest.approx(0.92) and sv.net_height_at(10.0) == pytest.approx(0.92)
    assert sv.net_height_at(5.0) == pytest.approx(0.88)


def test_a_flight_under_the_net_fails_unless_its_next_contact_is_the_net():
    low = straight([5.0, 6.0, 0.7], [5.0, 14.0, 0.7], 20)
    assert "passes under the net" in sv.failed_checks(low, 30, [30], no_next, False, FPS)
    assert "passes under the net" not in sv.failed_checks(low, 30, [30], lambda f: "net", False, FPS)
    high = straight([5.0, 6.0, 1.5], [5.0, 14.0, 1.5], 20)
    assert sv.failed_checks(high, 30, [30], no_next, False, FPS) == []
    # 0.88 m at the centre is not enough: the ball's centre must clear the tape by its radius
    grazing = straight([5.0, 6.0, 0.90], [5.0, 14.0, 0.90], 20)
    assert "passes under the net" in sv.failed_checks(grazing, 30, [30], no_next, False, FPS)


def test_leaving_the_court_fails_unless_a_player_is_outside():
    behind = straight([5.0, -0.5, 2.0], [5.0, 6.0, 1.0], 20)
    assert sv.failed_checks(behind, 30, [30], no_next, False, FPS) == ["starts behind the near wall"]
    assert sv.failed_checks(behind, 30, [30], no_next, True, FPS) == []
    out = straight([5.0, 15.0, 1.0], [5.0, 20.5, 1.0], 20)
    assert sv.failed_checks(out, 30, [30], no_next, False, FPS) == ["goes behind the far wall"]
    sunk = straight([5.0, 15.0, 0.5], [5.0, 17.0, -0.2], 20)
    assert sv.failed_checks(sunk, 30, [30], no_next, False, FPS) == ["goes below the floor"]
    over = straight([5.0, 15.0, 3.0], [5.0, 19.95, 4.5], 20)       # at the far back wall, above its 4 m top
    assert sv.failed_checks(over, 30, [30], no_next, False, FPS) == ["goes over the wall top"]


def test_a_flight_must_start_at_a_contact_or_the_shots_start_and_stay_under_45_mps(monkeypatch):
    path = straight([5.0, 12.0, 1.5], [5.0, 16.0, 1.5], 20)
    assert not sv.starts_midair(30, [28])                                       # 2 frames off is near enough...
    assert sv.starts_midair(30, [27])                                           # ...3 is not...
    assert not sv.starts_midair(1, [])                                          # ...unless the shot just began
    assert sv.failed_checks(path, 30, [27], no_next, False, FPS) == []          # session H: drawn, marked mid-air
    monkeypatch.setattr(sv, "SHOW_MIDAIR_STARTS", False)                        # G's view hides it
    assert sv.failed_checks(path, 30, [27], no_next, False, FPS) == ["starts away from a contact"]
    assert sv.failed_checks(path, 30, [28], no_next, False, FPS) == []
    fast = straight([5.0, 11.0, 1.5], [5.0, 19.0, 1.5], 5)                     # 8 m in 5 frames: 48 m/s
    assert "faster than 45 m/s" in sv.failed_checks(fast, 30, [30], no_next, False, FPS)
    sky_lob = sv.arc_between([5.0, 9.0, 2.0], [5.0, 15.0, 0.0], 95, FPS)      # 3.2 s in the air: about 13 m up
    assert "higher than 12 m" in sv.failed_checks(sky_lob, 30, [30], no_next, False, FPS)


def test_an_inferred_arc_joins_its_two_contacts_under_gravity():
    path = sv.arc_between([5.0, 2.0, 1.0], [5.0, 15.0, 0.0], 45, FPS)
    assert len(path) == 46
    assert np.allclose(path[0], [5.0, 2.0, 1.0]) and np.allclose(path[-1], [5.0, 15.0, 0.0], atol=0.01)
    assert path[:, 2].max() > 1.5                                               # a 1.5 s flight rises first


def test_the_same_wall_twice_cannot_be_joined():
    glass = {"surface": "glass"}
    assert sv.same_wall_twice(glass, glass, [3.0, 20.0, 1.0], [6.0, 20.0, 2.0])
    assert not sv.same_wall_twice(glass, glass, [3.0, 20.0, 1.0], [10.0, 18.0, 2.0])   # back, then side wall
    assert not sv.same_wall_twice(glass, {"surface": "floor"}, [3.0, 20.0, 1.0], [3.0, 18.0, 0.0])


def synthetic_clip():
    """Two hits and a floor bounce, a passing flight from the first hit, and nothing drawn after the bounce."""
    players = [{"frame": f, "players": [{"name": "team_B_left", "foot_m": [4.0, 3.0]},
                                        {"name": "team_A_left", "foot_m": [6.0, 17.0]}]} for f in range(0, 120)]
    flight_points = [list(p) for p in sv.arc_between([4.0, 3.0, 1.0], [5.0, 14.0, 0.0], 35, FPS)]
    overlay = {"players": players, "flights": [{"first": 10, "last": 45, "points_m": flight_points}]}
    rows = [{"event": "contact", "frame": 10, "surface": "racket", "who": "team_B_left", "event_p": 0.9},
            {"event": "contact", "frame": 45, "surface": "floor", "court_m": [5.0, 14.0], "event_p": 0.8},
            {"event": "contact", "frame": 65, "surface": "racket", "who": "team_A_left", "event_p": 0.7}]
    return overlay, rows


def test_side_view_checks_each_flight_and_infers_the_lost_one():
    overlay, rows = synthetic_clip()
    block = sv.side_view(overlay, rows, [(0, 120)], {65: 1.2}, [5.0, -17.0, 8.0], FPS)
    assert block["checks"] == [{"failed": [], "midair_start": False}]
    assert block["counts"]["drawn"] == 1 and block["counts"]["inferred"] == 1 and block["counts"]["drawn_midair"] == 0
    overlay["flights"][0]["first"] = 20                                         # picked up 10 frames after the hit
    picked_up = sv.side_view(overlay, rows, [(0, 120)], {}, None, FPS)
    assert picked_up["checks"] == [{"failed": [], "midair_start": True}] and picked_up["counts"]["drawn_midair"] == 1
    overlay["flights"][0]["first"] = 10
    arc = block["inferred"][0]
    assert (arc["first"], arc["last"], arc["from"], arc["to"]) == (45, 65, "floor", "racket")
    assert arc["points_m"][-1] == pytest.approx([6.0, 17.0, 1.2], abs=0.02)    # above the hitter, at the wrist
    other_rally = sv.side_view(overlay, rows, [(0, 50), (50, 120)], {}, None, FPS)
    assert other_rally["counts"]["inferred"] == 0                               # never across two rallies
    rows[2]["event_p"] = 0.3                                                    # a hit the pipeline does not assert
    assert sv.side_view(overlay, rows, [(0, 120)], {}, None, FPS)["counts"]["inferred"] == 0
