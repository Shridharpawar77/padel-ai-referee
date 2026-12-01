"""Assemble the scouting panel: positioning, movement and outcomes per player, each metric with trust.

Three of the brief's five groups. Shot mix needs a shot-type classifier we
have no labels for; pressure needs the running score, which a highlights
package does not contain. Both are left out on purpose.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path

import numpy as np
import yaml

from padel.events.in_out import NET_Y_M
from padel.scouting.movement import movement_metrics
from padel.scouting.outcomes import PlayerOf, points_by_side, winners_and_errors
from padel.scouting.positioning import heatmap_seconds, partner_distance_m, zone_seconds
from padel.scouting.tracks import Segment, jitter_m
from padel.scouting.trust import coverage_flag, far_side_flag, grade, jitter_flag

ACCELERATION_NOTE = ("indicative", "acceleration is a second difference of a smoothed broadcast foot point")
HIGHLIGHTS_NOTE = ("indicative", "highlights show a selection of points, not the match")
IDENTITY_NOTE = ("indicative", "player = court slot; the same slot can be another person after a change of ends")
SCOUTING_CONFIG = Path(__file__).resolve().parents[3] / "configs" / "scouting.yaml"


def load_scouting_config() -> dict:
    """configs/scouting.yaml as a dict."""
    return yaml.safe_load(SCOUTING_CONFIG.read_text())


def by_slot(shot_id: int, slot: str) -> str:
    """Default identity: the slot itself (see IDENTITY_NOTE)."""
    return slot


def partner_slot(slot: str) -> str:
    """near_left <-> near_right, far_left <-> far_right."""
    end, half = slot.split("_")
    return f"{end}_{'right' if half == 'left' else 'left'}"


def player_quality(segments: list[Segment], fps: float, cfg: dict) -> dict:
    """Tracked seconds, median jitter and far-side share of one player's segments."""
    samples = sum(len(s.frames) for s in segments)
    far = sum(int((s.smooth[:, 1] > NET_Y_M).sum()) for s in segments)
    jitters = [jitter_m(s) for s in segments if len(s.frames) > cfg["tracks"]["smooth_window_frames"]]
    return {"seconds": samples / fps, "jitter_m": float(np.median(jitters)) if jitters else None,
            "far_share": far / samples if samples else None}


def positioning_panel(mine: list[Segment], partners: list[Segment], fps: float, cfg: dict, flags: list) -> dict:
    """Heatmap, zone times and partner distance, each graded."""
    zones = zone_seconds(mine, cfg["positioning"]["net_zone_max_m"], cfg["positioning"]["back_zone_min_m"], fps)
    total = sum(zones.values())
    distance, shared_frames = partner_distance_m(mine, partners)
    partner_flags = flags + [coverage_flag(shared_frames / fps, cfg["trust"])]
    return {
        "heatmap_seconds": grade(heatmap_seconds(mine, cfg["positioning"]["heatmap_cell_m"], fps).round(2).tolist(), flags),
        "zone_share": grade({k: v / total for k, v in zones.items()} if total else None, flags),
        "partner_distance_m": grade(distance, partner_flags),
    }


def movement_panel(mine: list[Segment], fps: float, cfg: dict, flags: list, jitter: float | None) -> dict:
    """Distance, sprints, accelerations per minute and lateral share, each graded."""
    metrics = movement_metrics(mine, fps, cfg["movement"])
    moving_flags = flags + [jitter_flag(jitter, cfg["trust"])]
    return {
        "distance_m_per_min": grade(metrics["distance_m_per_min"], moving_flags),
        "sprints_per_min": grade(metrics["sprints_per_min"], moving_flags),
        "accelerations_per_min": grade(metrics["accelerations_per_min"], moving_flags + [ACCELERATION_NOTE]),
        "lateral_share": grade(metrics["lateral_share"], moving_flags),
    }


def scouting_report(segments: list[Segment], rallies: list[dict], fps: float, cfg: dict,
                    player_of: PlayerOf = by_slot) -> dict:
    """{players: {player: {tracked_seconds, positioning, movement, outcomes}}, sides: points by court side}."""
    identity = [IDENTITY_NOTE] if player_of is by_slot else []
    outcome_counts = winners_and_errors(rallies, player_of)
    players = sorted({player_of(s.shot_id, s.slot) for s in segments} | set(outcome_counts))
    report = {}
    for player in players:
        mine = [s for s in segments if player_of(s.shot_id, s.slot) == player]
        partner_keys = {(m.shot_id, partner_slot(m.slot)) for m in mine}
        partners = [s for s in segments if (s.shot_id, s.slot) in partner_keys]
        quality = player_quality(mine, fps, cfg)
        flags = identity + [coverage_flag(quality["seconds"], cfg["trust"]), far_side_flag(quality["far_share"], cfg["trust"])]
        counts = outcome_counts.get(player, Counter())
        report[player] = {
            "tracked_seconds": quality["seconds"],
            "positioning": positioning_panel(mine, partners, fps, cfg, flags),
            "movement": movement_panel(mine, fps, cfg, flags, quality["jitter_m"]),
            "outcomes": {
                "winners": grade(counts["winners"], identity + [HIGHLIGHTS_NOTE]),
                "errors": grade(counts["errors"], identity + [HIGHLIGHTS_NOTE]),
                "forced_vs_unforced": {"value": None, "trust": "unreliable",
                                       "reason": "forced vs unforced is a judgement call; not computed"},
            },
        }
    sides = points_by_side(rallies)
    return {"players": report, "sides": grade(sides, [HIGHLIGHTS_NOTE])}
