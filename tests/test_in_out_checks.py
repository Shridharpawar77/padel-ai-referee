"""In/out where the labels can check it (padel.evaluation.in_out_checks), on synthetic rallies and logs."""

import numpy as np

from padel.evaluation.in_out_checks import (behind_service_line, out_calls_followed_by_play, play_continued,
                                            serve_bounce, serve_bounce_agreement, service_line_rows)
from padel.io.event_log import Call, Event, RallyLog

CHECKS_YES = {"below_waist": "yes", "bounce_behind_line": "yes", "server_behind_line": "yes", "lands_in_box": "yes"}


def rally(contacts, box="yes", shot=5):
    serve = {"hit_frame": 100, "x": 1.0, "y": 1.0, "server_slot": "near_left",
             "checks": {**CHECKS_YES, "lands_in_box": box}}
    return {"shot_id": shot, "start_frame": 100, "end_frame": 300, "serve": serve, "contacts": contacts}


def contact(frame, kind, in_out=None, x=None, y=None):
    c = {"frame": frame, "type": kind, "x": x, "y": y}
    return {**c, "in_out": in_out} if in_out else c


def test_the_serve_bounce_is_the_first_contact_after_the_hit_with_the_net_skipped():
    assert serve_bounce(rally([contact(100, "racket"), contact(110, "net"), contact(120, "floor", "in")]))["frame"] == 120
    assert serve_bounce(rally([contact(100, "racket"), contact(118, "glass"), contact(125, "floor", "in")])) is None
    assert serve_bounce(dict(rally([contact(120, "floor", "in")]), serve=None)) is None


def test_serve_bounce_agreement_compares_in_with_lands_in_box():
    rallies = [rally([contact(120, "floor", "in")], "yes"),          # agree
               rally([contact(120, "floor", "in")], "no"),           # disagree
               rally([contact(120, "floor", "out")], "no"),          # agree
               rally([contact(120, "floor", "unclear")], "yes"),     # no in/out answer: not compared
               rally([contact(120, "floor", "in")], "unclear")]      # no box answer: not compared
    result = serve_bounce_agreement(rallies)
    assert (result["serves_labelled"], result["compared"], result["agree"]) == (5, 3, 2)


def test_behind_the_service_line_means_within_3_05_m_of_a_back_wall():
    assert behind_service_line(2.0) and behind_service_line(18.0)
    assert not behind_service_line(5.0) and not behind_service_line(15.0)


def test_service_line_rows_map_each_labelled_bounce_through_the_homography():
    H = np.diag([0.01, 0.01, 1.0])                         # 100 px per metre, origin at the top-left
    court = (np.array([100, 130]), [H, H])
    rallies = [rally([contact(120, "floor", "out", 500, 200),     # y = 2 m: behind, labelled out: agree
                      contact(130, "floor", "out", 500, 1000),    # y = 10 m: in front, labelled out: disagree
                      contact(140, "floor", "in", 500, 1000),     # agree
                      contact(150, "glass", None, 500, 1000)])]   # not a floor bounce
    rows = service_line_rows(rallies, lambda shot: court)
    assert [(r["frame"], r["behind_service_line"], r["agree"]) for r in rows] == [
        (120, True, True), (130, False, False), (140, False, True)]
    assert rows[0]["court_m"] == [5.0, 2.0]


def test_play_continued_ignores_contacts_the_reviewer_could_not_tell():
    r = rally([contact(120, "floor", "in"), contact(130, "other")])
    assert not play_continued(r, r["contacts"][0])
    r["contacts"].append(contact(140, "racket"))
    assert play_continued(r, r["contacts"][0])


def floor(frame, p_in, p_real=0.9, decision="abstain"):
    return Event(f"e{frame}", "contact", frame, frame / 30, p_real, "floor", "near",
                 calls=[Call("in_out", decision, p_in, max(p_in, 1 - p_in), {})])


def hit(frame, p_real):
    return Event(f"h{frame}", "contact", frame, frame / 30, p_real, "racket", "near")


def test_out_calls_followed_by_an_asserted_contact_are_counted_without_labels():
    log = RallyLog({}, "r", 5, 100, 300, 0, 0, events=[
        floor(110, 0.2), hit(120, 0.8),                    # leans out, then an asserted hit: counted
        floor(150, 0.1, decision="out"), hit(160, 0.3),    # called out, then only a doubtful hit: not followed
        floor(200, 0.9, p_real=0.4),                       # leans in (a doubtful floor)
        floor(250, 0.3, p_real=0.2)])                      # a doubtful floor leaning out, nothing after
    result = out_calls_followed_by_play([log], 0.5)
    every, asserted = result["every_floor_candidate"], result["asserted_floor_contacts"]
    assert (every["in_out_calls"], every["leaning_out"], every["leaning_out_followed_by_play"]) == (4, 3, 1)
    assert (every["called_out"], every["called_out_followed_by_play"]) == (1, 0)
    assert (asserted["in_out_calls"], asserted["leaning_out"]) == (2, 2)
    assert every["rows"] == [{"shot_id": 5, "frame": 110, "followed_by_play": True, "called_out": False}]
