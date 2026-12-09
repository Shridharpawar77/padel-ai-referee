"""Tests for the rules engine (padel.events) on small hand-made inputs with known answers."""

import numpy as np
import pytest

from padel.events import calibration, in_out, rally, score, serve
from padel.events.decision import abstain_threshold, binary_call
from padel.io.event_log import ABSTAIN, Call

THRESHOLD = 0.9
# Image px -> court m for a top-down camera: x_m = (x_px - 460) / 100, y_m = (1040 - y_px) / 50.
TOP_DOWN = np.array([[0.01, 0.0, -4.6], [0.0, -0.02, 20.8], [0.0, 0.0, 1.0]])
# A broadcast-like perspective: court corners where the main camera sees them.
CORNERS_M = np.float32([[0, 0], [10, 0], [0, 20], [10, 20]])
CORNERS_PX = np.float32([[223, 926], [1697, 926], [591, 300], [1346, 300]])


def broadcast_h():
    import cv2
    return cv2.getPerspectiveTransform(CORNERS_PX, CORNERS_M)


# ---------------------------------------------------------------- decision

def test_abstain_threshold_from_costs():
    assert abstain_threshold(1.0, 0.1) == pytest.approx(0.9)
    assert abstain_threshold(1.0, 0.5) == pytest.approx(0.5)


def test_binary_call_keeps_p_when_abstaining():
    call = binary_call("in_out", 0.7, ("in", "out"), 0.9, {})
    assert call.decision == ABSTAIN and call.p == 0.7 and call.confidence == pytest.approx(0.7)
    assert binary_call("in_out", 0.05, ("in", "out"), 0.9, {}).decision == "out"


# ------------------------------------------------------------------ in/out

def test_homography_and_jacobian():
    assert in_out.apply_homography(TOP_DOWN, (960, 540)) == pytest.approx((5.0, 10.0))
    h, point, eps = broadcast_h(), (900.0, 600.0), 1e-3
    numeric = np.column_stack([
        (np.array(in_out.apply_homography(h, (point[0] + eps, point[1]))) - in_out.apply_homography(h, point)) / eps,
        (np.array(in_out.apply_homography(h, (point[0], point[1] + eps))) - in_out.apply_homography(h, point)) / eps])
    assert in_out.homography_jacobian(h, point) == pytest.approx(numeric, rel=1e-3)


def test_far_side_points_are_less_certain():
    h = broadcast_h()
    near = in_out.court_sigma(h, (960, 900), 4.0)
    far = in_out.court_sigma(h, (960, 320), 4.0)
    assert far[1] > 3 * near[1]


def test_p_inside_known_values():
    rect = in_out.COURT_RECT
    assert in_out.p_inside((5.0, 10.0), (0.01, 0.01), rect) == pytest.approx(1.0)
    assert in_out.p_inside((10.0, 10.0), (0.1, 0.1), rect) == pytest.approx(0.5)      # on the side line
    assert in_out.p_inside((0.0, 0.0), (0.1, 0.1), rect) == pytest.approx(0.25)       # on a corner
    assert in_out.p_inside((5.0, 10.0), (0.0, 0.0), rect) == pytest.approx(1.0)       # zero sigma is safe


def test_in_out_call_decides_clear_bounces_and_abstains_on_the_line():
    clear = in_out.in_out_call(100, (960, 540), TOP_DOWN, 4.0, THRESHOLD)
    assert clear.decision == "in" and clear.evidence["court_m"] == [5.0, 10.0]
    on_line = in_out.in_out_call(100, (1460, 540), TOP_DOWN, 4.0, THRESHOLD)        # x = 10 m
    assert on_line.decision == ABSTAIN and on_line.p == pytest.approx(0.5)
    outside = in_out.in_out_call(100, (1500, 540), TOP_DOWN, 4.0, THRESHOLD)        # x = 10.4 m
    assert outside.decision == "out"


def test_diagonal_box():
    assert in_out.diagonal_box("near_right") == "far_left"
    assert in_out.diagonal_box("far_left") == "near_right"
    assert in_out.SERVICE_BOXES["far_left"] == (0.0, 5.0, 10.0, 16.95)


# ------------------------------------------------------------ calibration

def test_sigma_multiplier_recovers_a_known_factor():
    rng = np.random.default_rng(0)
    true_x = rng.uniform(9.5, 10.5, 3000)                    # bounces near the x = 10 m side line
    predicted_x = true_x + rng.normal(0, 0.2, true_x.size)   # real error 0.2 m; assumed 0.1 m
    k = calibration.fit_sigma_multiplier(
        [100] * true_x.size, [(x, 10.0) for x in predicted_x], [(0.1, 0.1)] * true_x.size,
        [in_out.COURT_RECT] * true_x.size, list(true_x <= 10.0))
    assert 1.7 < k < 2.3


def test_calibration_refuses_eval_frames():
    with pytest.raises(ValueError, match="dev frames"):
        calibration.fit_platt([100, 5000], [0.1, 0.9], [False, True])     # 5000 is eval


def test_platt_recovers_a_known_curve():
    rng = np.random.default_rng(1)
    scores = rng.uniform(0, 1, 20000)
    correct = rng.uniform(0, 1, scores.size) < 1 / (1 + np.exp(-(4 * scores - 2)))
    a, b = calibration.fit_platt([100] * scores.size, list(scores), list(correct))
    assert a == pytest.approx(4, abs=0.3) and b == pytest.approx(-2, abs=0.2)
    assert calibration.platt_probability(0.5, a, b) == pytest.approx(0.5, abs=0.05)


def test_risk_coverage_curve():
    curve = calibration.risk_coverage([0.9, 0.8, 0.8, 0.6], [True, False, True, False])
    assert curve == [{"threshold": 0.9, "coverage": 0.25, "risk": 0.0},
                     {"threshold": 0.8, "coverage": 0.75, "risk": pytest.approx(1 / 3)},
                     {"threshold": 0.6, "coverage": 1.0, "risk": 0.5}]


# ------------------------------------------------------------------ rally

def c(frame, kind, side=None, p=1.0):
    return {"frame": frame, "type": kind, "side": side, "p": p}


def outcome(contacts, mesh_ends_point=True):
    call = rally.rally_outcome(contacts, THRESHOLD, mesh_ends_point)
    return call.decision, call.evidence.get("end_reason")


def test_double_bounce():
    assert outcome([c(1, "racket", "near"), c(2, "floor", "far"), c(3, "floor", "far")]) == ("near", "double_bounce")


def test_double_bounce_at_the_back_wall_glass_does_not_reset_it():
    contacts = [c(1, "racket", "near"), c(2, "floor", "far"), c(3, "glass", "far"), c(4, "floor", "far")]
    assert outcome(contacts) == ("near", "double_bounce")


def test_ball_off_the_glass_after_the_bounce_stays_live_and_is_returned():
    contacts = [c(1, "racket", "near"), c(2, "floor", "far"), c(3, "glass", "far"), c(4, "racket", "far"),
                c(5, "floor", "near"), c(6, "floor", "near")]
    assert outcome(contacts) == ("far", "double_bounce")


def test_ball_into_the_mesh_after_the_bounce():
    contacts = [c(1, "racket", "near"), c(2, "floor", "far"), c(3, "mesh", "far")]
    assert outcome(contacts) == ("near", "mesh_dead")
    # Under FIP the ball would still be in play: nothing decides the point yet.
    assert outcome(contacts, mesh_ends_point=False) == (ABSTAIN, None)


def test_wall_before_the_bounce_loses_the_point():
    assert outcome([c(1, "racket", "near"), c(2, "glass", "far")]) == ("far", "wall_first")
    assert outcome([c(1, "racket", "far"), c(2, "mesh", "near")]) == ("near", "wall_first")


def test_own_glass_is_allowed():
    contacts = [c(1, "racket", "near"), c(2, "glass", "near"), c(3, "floor", "far"), c(4, "floor", "far")]
    assert outcome(contacts) == ("near", "double_bounce")


def test_into_the_net_and_net_cord_over():
    assert outcome([c(1, "racket", "near"), c(2, "net"), c(3, "floor", "near")]) == ("far", "net")
    net_cord = [c(1, "racket", "near"), c(2, "net"), c(3, "floor", "far"), c(4, "floor", "far")]
    assert outcome(net_cord) == ("near", "double_bounce")


def test_player_hit_and_double_hit():
    assert outcome([c(1, "racket", "near"), c(2, "player", "far")]) == ("near", "player_hit")
    assert outcome([c(1, "racket", "near"), c(2, "racket", "near")]) == ("far", "other")


def test_contacts_before_the_first_hit_are_skipped():
    contacts = [c(1, "floor", "far"), c(2, "glass", "near"), c(3, "racket", "far"), c(4, "floor", "near"),
                c(5, "floor", "near")]
    assert outcome(contacts) == ("far", "double_bounce")


def test_confidence_is_the_product_over_the_deciding_chain():
    contacts = [c(1, "racket", "near", 0.99), c(2, "floor", "far", 0.95), c(3, "floor", "far", 0.9)]
    call = rally.rally_outcome(contacts, THRESHOLD, True)
    assert call.confidence == pytest.approx(0.99 * 0.95 * 0.9)
    assert call.decision == ABSTAIN and call.evidence["winner_if_called"] == "near"
    assert call.evidence["contact_frames"] == [1, 2, 3]


def test_no_decisive_contact_abstains():
    assert outcome([c(1, "racket", "near"), c(2, "floor", "far")]) == (ABSTAIN, None)


# ------------------------------------------------------------------ serve

SERVE_CFG = {"ball_sigma_px": 4.0, "hip_sigma_px": 8.0, "min_keypoint_score": 0.3,
             "foot_forward_margin_m": 0.15, "foot_sigma_m": 0.10}


def keypoints_with_hips(hip_y, score_value=0.9):
    points = [[0.0, 0.0, 0.0]] * 17
    points[serve.COCO_LEFT_HIP] = [500.0, hip_y, score_value]
    points[serve.COCO_RIGHT_HIP] = [540.0, hip_y, score_value]
    return points


def test_below_waist():
    assert serve.below_waist_call(1, (520, 650), keypoints_with_hips(600), SERVE_CFG, THRESHOLD).decision == "yes"
    assert serve.below_waist_call(1, (520, 500), keypoints_with_hips(600), SERVE_CFG, THRESHOLD).decision == "no"
    assert serve.below_waist_call(1, (520, 602), keypoints_with_hips(600), SERVE_CFG, THRESHOLD).decision == ABSTAIN
    no_hips = serve.below_waist_call(1, (520, 650), keypoints_with_hips(600, 0.1), SERVE_CFG, THRESHOLD)
    assert no_hips.decision == ABSTAIN and "keypoints" in no_hips.reason


def test_bounce_and_server_behind_the_line():
    assert serve.bounce_behind_line_call(1, (7.0, 1.5), 0.1, "near", THRESHOLD).decision == "yes"
    assert serve.bounce_behind_line_call(1, (7.0, 3.05), 0.1, "near", THRESHOLD).decision == ABSTAIN
    assert serve.bounce_behind_line_call(1, (3.0, 18.0), 0.1, "far", THRESHOLD).decision == "yes"
    assert serve.bounce_behind_line_call(1, None, 0.1, "near", THRESHOLD).decision == ABSTAIN
    assert serve.server_behind_line_call(1, (7.0, 2.0), "near", SERVE_CFG, THRESHOLD).decision == "yes"
    # Ankle midpoint 3.0 m: the front foot is taken at 3.15 m, 1 sigma over the line: too close to call.
    assert serve.server_behind_line_call(1, (7.0, 3.0), "near", SERVE_CFG, THRESHOLD).decision == ABSTAIN
    # Ankle midpoint 3.2 m: front foot at 3.35 m, 3 sigma over: a confident fault.
    assert serve.server_behind_line_call(1, (7.0, 3.2), "near", SERVE_CFG, THRESHOLD).decision == "no"


def test_lands_in_the_diagonal_box():
    # near_right serves to far_left: x 0-5 m, y 10-16.95 m. (2.5, 13) m is pixel (710, 390).
    assert serve.lands_in_box_call(1, (710, 390), TOP_DOWN, 4.0, "near_right", THRESHOLD).decision == "yes"
    assert serve.lands_in_box_call(1, (710, 390), TOP_DOWN, 4.0, "near_left", THRESHOLD).decision == "no"


def checks(**decisions):
    out = {}
    for name in serve.CHECKS:
        decision = decisions.get(name, "yes")
        p = {"yes": 0.99, "no": 0.02, ABSTAIN: 0.6}[decision]
        out[name] = Call(name, decision, p, max(p, 1 - p))
    return out


def test_serve_verdicts():
    assert serve.serve_verdict(1, checks(), False, False).decision == "legal"
    fault = serve.serve_verdict(1, checks(lands_in_box="no"), False, False)
    assert fault.decision == "fault" and fault.confidence == pytest.approx(0.98)
    assert serve.serve_verdict(1, checks(below_waist=ABSTAIN), False, False).decision == ABSTAIN
    # A confident fail wins over an abstained check.
    assert serve.serve_verdict(1, checks(below_waist=ABSTAIN, lands_in_box="no"), False, False).decision == "fault"


def test_net_cord_serve_is_a_let_and_mesh_after_the_bounce_is_a_fault():
    assert serve.serve_verdict(1, checks(), touched_net=True, mesh_after_bounce=False).decision == "let"
    assert serve.serve_verdict(1, checks(lands_in_box="no"), touched_net=True, mesh_after_bounce=False).decision == "fault"
    assert serve.serve_verdict(1, checks(), touched_net=False, mesh_after_bounce=True).decision == "fault"
    assert serve.serve_verdict(1, checks(), False, True, mesh_is_fault=False).decision == "legal"


# ------------------------------------------------------------------ score

ADVANTAGE = score.ScoreRules(deuce_rule="advantage")
GOLDEN = score.ScoreRules(deuce_rule="golden_point")
STAR = score.ScoreRules(deuce_rule="star_point")
DEUCE = [0, 1, 0, 1, 0, 1]          # 40-40


def test_love_game_and_point_text():
    assert score.point_text(score.play([0, 0, 1])) == "30-15"
    assert score.play([0, 0, 0, 0]).games == (1, 0)


def test_advantage_needs_two_clear_points():
    assert score.point_text(score.play(DEUCE + [1], ADVANTAGE)) == "40-AD"
    assert score.play(DEUCE + [1, 0, 0, 1, 1], ADVANTAGE).games == (0, 0)     # still going
    assert score.play(DEUCE + [0, 0], ADVANTAGE).games == (1, 0)


def test_golden_point_decides_at_the_first_deuce():
    assert score.play(DEUCE + [1], GOLDEN).games == (0, 1)


def test_star_point_decides_at_the_third_deuce():
    back_to_deuce = [0, 1]
    second = score.play(DEUCE + back_to_deuce, STAR)
    assert second.deuces == 2 and second.games == (0, 0)
    third = score.play(DEUCE + back_to_deuce * 2, STAR)
    assert third.deuces == 3 and score.point_text(third) == "40-40"
    assert score.play(DEUCE + back_to_deuce * 2 + [1], STAR).games == (0, 1)
    # Before the third deuce, an advantage won still wins the game.
    assert score.play(DEUCE + back_to_deuce + [0, 0], STAR).games == (1, 0)


def games(team_sequence):
    """Point winners for whole love games, one per entry."""
    return [team for team in team_sequence for _ in range(4)]


def test_sets_tiebreak_and_match():
    assert score.play(games([0] * 6)).sets == (1, 0)
    assert score.play(games([0, 1] * 5 + [0])).games == (6, 5)            # no set at 6-5
    assert score.play(games([0, 1] * 5 + [0, 0])).sets == (1, 0)          # 7-5
    at_six_all = score.play(games([0, 1] * 6))
    assert at_six_all.tiebreak and at_six_all.games == (6, 6)
    assert score.play(games([0, 1] * 6) + [1] * 7).sets == (0, 1)
    long_tiebreak = score.play(games([0, 1] * 6) + [0, 1] * 6 + [1])
    assert long_tiebreak.tiebreak and score.point_text(long_tiebreak) == "6-7"
    match = score.play(games([0] * 12))
    assert match.winner == 0 and match.sets == (2, 0)
    with pytest.raises(ValueError):
        score.add_point(match, 1)
