"""Far bounces from the rally's structure: the search windows, the far-half kick, and how a bounce is added."""

import numpy as np

from conftest import broadcast_camera, image_to_court_of
from padel.events import far_bounces as fb
from padel.events import rally_structure as rs
from padel.events.rally_builder import contact_sigma_px

FPS = 30000 / 1001


def contact(frame: int, kind: str, side: str | None, slot: str | None = None) -> dict:
    """A minimal described contact."""
    return {"frame": frame, "type": kind, "side": side, "player_slot": slot, "ball_px": [960.0, 400.0]}


def empty_track(first: int, last: int) -> dict:
    """A track with no ball, frames first..last."""
    n = last - first + 1
    return {"frame": np.arange(first, last + 1), "xy": np.full((n, 2), np.nan), "interpolated": np.zeros(n, bool)}


def test_windows_anchor_on_the_far_hit_and_merge_one_swing():
    contacts = [contact(100, "racket", "near", "near_left"), contact(140, "racket", "far", "far_left"),
                contact(146, "racket", "far", "far_left"), contact(200, "racket", "far", "far_right")]
    track = empty_track(90, 230)
    floor_y = np.full(len(track["frame"]), np.nan)
    floor_y[170 - 90] = 4.0                        # the ball certainly on the near half at frame 170
    windows = rs.far_windows(contacts, track, floor_y, {})
    assert [(w["start"], w["end"], w["receiver_hit"]) for w in windows] == [(100, 146, 146), (170, 200, 200)]
    assert all(w["needs_bounce"] for w in windows)


def test_a_far_floor_or_a_volley_means_no_search():
    contacts = [contact(100, "racket", "near"), contact(120, "floor", "far"), contact(140, "racket", "far", "far_left"),
                contact(160, "racket", "near"), contact(190, "racket", "far", "far_right")]
    players = {190: [{"slot": "far_right", "foot_m": [7.0, 13.0], "box": [0, 0, 1, 1]}]}
    windows = rs.far_windows(contacts, empty_track(90, 230), np.full(141, np.nan), players)
    assert windows[0]["far_floor"] == [120] and not windows[0]["needs_bounce"]
    assert "service line" in windows[1]["volley"] and not windows[1]["needs_bounce"]


def test_open_window_after_the_last_near_event():
    contacts = [contact(100, "racket", "near"), contact(130, "glass", "far")]
    windows = rs.far_windows(contacts, empty_track(90, 160), np.full(71, np.nan), {})
    assert len(windows) == 1 and windows[0]["open"] and windows[0]["receiver_hit"] is None


def far_flight(bounce: bool) -> tuple[dict, int]:
    """Pixels of a ball flying to the far half: (track, frame of the floor contact or -1).

    A drive from (5, 9, 1.2) m at (0, 16, 1) m/s falls to the far floor and
    bounces (restitution 0.75); without the bounce it is a ball the far
    player takes in the air: the same flight, stopped before the floor.
    """
    camera, step = broadcast_camera(), 1 / (FPS * 50)
    position, velocity, pixels, contact_frame = np.array([5.0, 9.0, 1.2]), np.array([0.0, 16.0, 1.0]), [], -1
    for k in range(30 * 50):
        if k % 50 == 0:
            pixels.append(camera.project(position[None])[0])
        velocity = velocity + np.array([0.0, 0.0, -9.81]) * step
        position = position + velocity * step
        if position[2] <= 0.0 and velocity[2] < 0:
            if not bounce:
                break
            velocity[2], contact_frame = -0.75 * velocity[2], 1000 + k // 50
    xy = np.array(pixels)
    return {"frame": np.arange(1000, 1000 + len(xy)), "xy": xy, "interpolated": np.zeros(len(xy), bool)}, contact_frame


def test_far_bounce_kick_is_found_within_a_frame():
    track, truth = far_flight(bounce=True)
    camera, H = broadcast_camera(), image_to_court_of(broadcast_camera())
    win = {"start": 1000, "end": int(track["frame"][-1]) + 1, "needs_bounce": True}
    best = fb.best_in_window(win, track, [], lambda f: H, lambda f: camera, {}, FPS)
    assert abs(best["frame"] - truth) <= 1
    assert fb.accepted(best) and best["floor_m"][1] > 10.5


def test_a_ball_taken_in_the_air_gives_no_bounce():
    track, _ = far_flight(bounce=False)
    camera, H = broadcast_camera(), image_to_court_of(broadcast_camera())
    win = {"start": 1000, "end": int(track["frame"][-1]) + 1, "needs_bounce": True}
    assert not fb.accepted(fb.best_in_window(win, track, [], lambda f: H, lambda f: camera, {}, FPS))


def test_accepted_bounce_retypes_an_other_and_keeps_a_later_glass():
    track, truth = far_flight(bounce=True)
    camera, H = broadcast_camera(), image_to_court_of(broadcast_camera())
    win = {"start": 1000, "end": int(track["frame"][-1]) + 1, "needs_bounce": True, "receiver_hit": None,
           "receiver_slot": None, "open": True}
    for kinds, expected in ((("other", 0), "retyped a C2 candidate"), (("glass", 3), "new candidate")):
        kind, offset = kinds
        found = [{**contact(truth + offset, kind, "far"), "notes": [], "type_source": "rules"}]
        out, report = fb.add_far_bounces(found, [win], track, lambda f: H, lambda f: camera, {}, FPS,
                                         lambda c: {**c, "type": "other", "side": "far", "player_slot": None})
        floors = [c for c in out if c["type"] == "floor"]
        assert report[0]["how"] == expected and len(floors) == 1
        assert floors[0]["type_source"] == fb.SOURCE and floors[0]["extra_sigma_px"] > 0


def test_extra_pixel_error_adds_in_quadrature():
    assert contact_sigma_px({}, 4.0, 1.0) == 4.0
    assert np.isclose(contact_sigma_px({"extra_sigma_px": 3.0}, 4.0, 1.0), 5.0)
