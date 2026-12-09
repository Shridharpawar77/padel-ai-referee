"""Tests for padel.viz.tags (session H3): untyped contacts hidden, one tag per burst, calls kept."""

import padel.viz.tags as tags


def row(frame, event="contact", surface=None, p=0.5, badge="x"):
    """A minimal event row."""
    return {"frame": frame, "event": event, "surface": surface, "event_p": p, "badge": badge}


def test_untyped_contacts_are_hidden_and_counted():
    rows = [row(10, surface="racket"), row(20, surface="other"), row(30, surface="floor")]
    counts = tags.mark_tags(rows)
    assert [r["tag"] for r in rows] == ["shown", "untyped", "shown"]
    assert counts == {"mode": "typed", "shown": 2, "untyped_hidden": 1, "merged": 0}


def test_body_contacts_are_hidden_like_untyped_ones():
    rows = [row(10, surface="player"), row(20, surface="racket")]
    tags.mark_tags(rows)
    assert [r["tag"] for r in rows] == ["untyped", "shown"]


def test_a_burst_of_one_family_shows_its_most_probable_contact():
    rows = [row(100, surface="mesh", p=0.2), row(103, surface="mesh", p=0.6), row(106, surface="glass", p=0.4),
            row(108, surface="floor", p=0.3)]
    tags.mark_tags(rows)
    assert [r["tag"] for r in rows] == ["merged", "shown", "merged", "shown"]


def test_contacts_further_apart_than_the_burst_window_each_show():
    rows = [row(100, surface="glass"), row(100 + tags.BURST_FRAMES + 1, surface="glass")]
    tags.mark_tags(rows)
    assert [r["tag"] for r in rows] == ["shown", "shown"]


def test_serves_and_points_always_show():
    rows = [row(5, event="serve"), row(6, surface="other"), row(90, event="outcome"), row(90, event="rally_end",
                                                                                         badge=None)]
    tags.mark_tags(rows)
    assert [r["tag"] for r in rows] == ["shown", "untyped", "shown", "shown"]


def test_all_mode_tags_every_row(monkeypatch):
    monkeypatch.setattr(tags, "TAGS", "all")
    rows = [row(10, surface="other"), row(11, surface="mesh"), row(12, surface="mesh")]
    tags.mark_tags(rows)
    assert {r["tag"] for r in rows} == {"shown"}
