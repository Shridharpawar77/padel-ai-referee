"""The dev fits leave out candidates matched to an "other" label (padel.events.review_fit)."""

from padel.events import review_fit


def rally(contacts):
    return {"rally_id": "r001000", "shot_id": 7, "start_frame": 1000, "end_frame": 1100, "split": "dev",
            "contacts": contacts}


def test_a_candidate_matched_to_an_other_label_is_left_out_of_the_contact_fit(monkeypatch):
    candidates = [{"frame": 1010, "type": "racket"}, {"frame": 1040, "type": "floor"}, {"frame": 1070, "type": "floor"}]
    monkeypatch.setattr(review_fit, "candidates_in", lambda r: candidates)
    labels = [{"frame": 1011, "type": "racket"}, {"frame": 1041, "type": "other"}]
    kept, real, left_out = review_fit.sure_candidates(rally(labels))
    assert [c["frame"] for c in kept] == [1010, 1070]
    assert real == [True, False] and left_out == 1


def test_the_type_fit_never_learns_the_type_other(monkeypatch):
    candidates = [{"frame": 1010, "type": "racket"}, {"frame": 1040, "type": "floor"}]
    monkeypatch.setattr(review_fit, "candidates_in", lambda r: candidates)
    matched, types = review_fit.matched_types(rally([{"frame": 1010, "type": "racket"},
                                                     {"frame": 1040, "type": "other"}]))
    assert [c["frame"] for c in matched] == [1010] and types == ["racket"]
