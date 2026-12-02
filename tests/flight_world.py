"""Synthetic flights for the flight tests: a ball flies, touches something, flies on, seen by the broadcast camera.

The contact is applied at the exact moment the ball reaches the surface
(floor or wall) or at a chosen time (a racket hit), so the true contact
time is known to a fraction of a frame.
"""

from dataclasses import dataclass

import numpy as np

from conftest import broadcast_camera
from padel.ball import flight as fl
from padel.court.camera_frames import projection_matrix

FPS = 30000 / 1001
FINE_STEP_S = 1 / 3000.0


@dataclass
class Rally:
    """Observed pixels and the truth of one synthetic contact."""

    frames: np.ndarray
    pixels: np.ndarray           # noisy, with dropped frames removed
    clean: np.ndarray            # noise-free pixels of the same frames
    P: np.ndarray                # (N, 3, 4)
    contact_frame: float         # true contact time in frames
    point: np.ndarray            # true contact point (m)
    v_in: np.ndarray
    v_out: np.ndarray

    def side(self, before: bool) -> fl.Segment:
        """The detected frames before (or from) the candidate frame nearest the contact."""
        keep = self.frames < round(self.contact_frame) if before else self.frames >= round(self.contact_frame)
        return fl.Segment(self.frames[keep], self.pixels[keep], self.P[keep], FPS)


def camera_matrix() -> np.ndarray:
    """The synthetic broadcast camera's 3x4 projection matrix."""
    return projection_matrix(broadcast_camera())


def first_reach(state: np.ndarray, reached) -> tuple[np.ndarray, float]:
    """(state, seconds) when reached(state) first holds, integrating in fine steps for up to 3 s."""
    dense = fl.integrate(state[None], np.zeros(1), np.arange(1, 9000) * FINE_STEP_S)[0]
    k = int(np.argmax([reached(s) for s in dense]))
    return dense[k], (k + 1) * FINE_STEP_S


def bounce(v: np.ndarray, normal_axis: int, restitution: float, friction: float) -> np.ndarray:
    """Velocity after a passive surface: the normal part reversed and scaled, the rest slowed."""
    out = v * friction
    out[normal_axis] = -v[normal_axis] * restitution
    return out


def make_rally(start: np.ndarray, kind: str, seed: int = 0, noise_px: float = 1.0, drop: int = 2,
               frames_each_side: int = 12, hit_after_s: float = 0.25, hit_velocity=None) -> Rally:
    """A ball from `start` (position, velocity) until a floor bounce, a far-back-wall rebound or a racket hit."""
    rng = np.random.default_rng(seed)
    if kind == "floor":
        at, t_c = first_reach(start, lambda s: s[2] <= 0.0)
        v_out = bounce(at[3:], 2, 0.75, 0.8)
    elif kind == "far_back":
        at, t_c = first_reach(start, lambda s: s[1] >= 20.0)
        v_out = bounce(at[3:], 1, 0.6, 0.85)
    else:
        t_c = hit_after_s
        at = fl.integrate(start[None], np.zeros(1), np.array([t_c]))[0, 0]
        v_out = np.asarray(hit_velocity, dtype=float)
    contact_frame = 1000 + t_c * FPS
    last_before = int(np.floor(contact_frame))
    frames = np.arange(last_before - frames_each_side + 1, last_before + frames_each_side + 1)
    t = (frames - contact_frame) / FPS
    positions = np.empty((len(frames), 3))
    before = t < 0
    positions[before] = fl.trajectory(at[None], np.zeros(1), t[before], split=np.inf)[0, :, :3]
    after_state = np.concatenate([at[:3], v_out])[None]
    positions[~before] = fl.trajectory(after_state, np.zeros(1), t[~before], split=-np.inf)[0, :, :3]
    P = np.repeat(camera_matrix()[None], len(frames), axis=0)
    clean = fl.project(P, positions)
    pixels = clean + rng.normal(0.0, noise_px, clean.shape)
    keep = np.ones(len(frames), dtype=bool)
    away_from_contact = np.nonzero(np.abs(frames - contact_frame) > 2)[0]
    keep[rng.choice(away_from_contact, size=drop, replace=False)] = False
    return Rally(frames[keep], pixels[keep], clean[keep], P[keep], contact_frame, at[:3].copy(), at[3:].copy(), v_out)
