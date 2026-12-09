"""Scouting metrics per named player on the real tracks (session B's padel.scouting), with trust flags.

Players are named by src/scripts/build_identities.py (team by shirt colour,
partner by side). A slot whose naming confidence is under
IDENTITY_MIN_CONFIDENCE counts as "unknown" rather than being credited to
someone. Tracks are cut to each shot's rally span (data/derived/events/rallies/),
so only live play is measured. Because identity rests on an unchecked
assumption, no metric is graded better than "indicative".
Writes data/derived/events/scouting.json; mapping identities to names is manual.

Usage:
    python src/scripts/build_scouting.py
"""

from __future__ import annotations

import argparse
import json

from padel.io.derived import add_data_argument, derived_dir, events_dir, set_data_dir, shot_name, video_fps
from padel.io.event_log import RallyLog
from padel.io.meta import make_meta
from padel.scouting.outcomes import rally_from_log
from padel.scouting.report import load_scouting_config, scouting_report
from padel.scouting.tracks import read_player_rows, segments_for_shot

# Below this, a slot's naming is a guess; its metrics go to "unknown" instead.
IDENTITY_MIN_CONFIDENCE = 0.8
UNKNOWN = "unknown"
IDENTITY_CAP = ("indicative", "identity from shirt colour and the assumption that partners keep their sides "
                              "(not checked against labels)")


def player_of_from(identities: dict):
    """A player_of(shot_id, slot) function over identities.json."""
    def player_of(shot_id: int, slot: str) -> str:
        entry = identities["shots"].get(str(shot_id), {}).get(slot)
        return entry["identity"] if entry and entry["confidence"] >= IDENTITY_MIN_CONFIDENCE else UNKNOWN
    return player_of


def cap_trust(node) -> None:
    """Downgrade every "reliable" grade in the report to IDENTITY_CAP, in place."""
    if isinstance(node, dict):
        if node.get("trust") == "reliable":
            node["trust"], node["reason"] = IDENTITY_CAP
        elif "trust" in node and node["trust"] == "indicative":
            node["reason"] = f"{node['reason']}; {IDENTITY_CAP[1]}"
        for value in node.values():
            cap_trust(value)
    elif isinstance(node, list):
        for value in node:
            cap_trust(value)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    add_data_argument(parser)
    args = parser.parse_args()
    set_data_dir(args.data)
    cfg = load_scouting_config()
    identities = json.loads((events_dir() / "identities.json").read_text())
    segments, rallies = [], []
    for path in sorted((events_dir() / "rallies").glob("shot_*.json")):
        log = RallyLog.from_json(path.read_text())
        players_path = derived_dir() / "players" / shot_name(log.shot_id, ".jsonl")
        rows = read_player_rows(players_path) if players_path.exists() else []
        segments += segments_for_shot(log.shot_id, rows, [(log.start_frame, log.end_frame)],
                                      cfg["tracks"]["smooth_window_frames"], cfg["tracks"]["max_gap_frames"])
        rallies.append(rally_from_log(log))
    report = scouting_report(segments, rallies, float(video_fps()), cfg, player_of_from(identities))
    cap_trust(report)
    out = {"meta": make_meta(identity_min_confidence=IDENTITY_MIN_CONFIDENCE,
                             note="identities are team_A/team_B x left/right; map them to names by hand. "
                                  "Outcome counts are empty until rally outcomes stop abstaining (after the review).",
                             team_centres_lab=identities["team_centres_lab"]),
           **report}
    (events_dir() / "scouting.json").write_text(json.dumps(out, indent=1) + "\n")
    for player, panel in report["players"].items():
        print(f"{player}: {panel['tracked_seconds']:.0f} s tracked, "
              f"{panel['movement']['distance_m_per_min']['value']} m/min ({panel['movement']['distance_m_per_min']['trust']})")


if __name__ == "__main__":
    main()
