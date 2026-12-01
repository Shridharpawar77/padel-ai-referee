"""Trust flags for scouting metrics: reliable, indicative or unreliable, always with the reason.

Each check returns (level, reason) or None when it has nothing to say; a
metric takes the worst level of the checks that apply to it.
"""

from __future__ import annotations

LEVELS = ("reliable", "indicative", "unreliable")
Flag = tuple[str, str]


def coverage_flag(seconds: float, cfg: dict) -> Flag | None:
    """Too little tracked live time (cuts, replays, skipped games) makes a metric a sample, not a profile."""
    if seconds < cfg["indicative_min_seconds"]:
        return "unreliable", f"only {seconds:.0f} s of tracked live play"
    if seconds < cfg["reliable_min_seconds"]:
        return "indicative", f"{seconds:.0f} s of tracked live play (cut up by the edit)"
    return None


def jitter_flag(jitter_m: float | None, cfg: dict) -> Flag | None:
    """Foot-point jitter inflates distance and, more, speed and acceleration."""
    if jitter_m is None:
        return None
    if jitter_m > cfg["jitter_unreliable_m"]:
        return "unreliable", f"foot point jitters by {100 * jitter_m:.0f} cm"
    if jitter_m > cfg["jitter_indicative_m"]:
        return "indicative", f"foot point jitters by {100 * jitter_m:.0f} cm"
    return None


def far_side_flag(far_share: float | None, cfg: dict) -> Flag | None:
    """Far-side players are small in the image, so their court positions are coarse."""
    if far_share is not None and far_share > cfg["far_share_indicative"]:
        return "indicative", f"{100 * far_share:.0f}% of samples on the far side (low pixel density)"
    return None


def grade(value, flags: list[Flag | None]) -> dict:
    """{"value", "trust", "reason"}: the worst level among the flags that fired."""
    fired = [flag for flag in flags if flag is not None]
    if not fired:
        return {"value": value, "trust": "reliable", "reason": "enough tracked play, steady foot point"}
    level = max((flag[0] for flag in fired), key=LEVELS.index)
    return {"value": value, "trust": level, "reason": "; ".join(flag[1] for flag in fired)}
