"""Padel scoring as a pure state machine: points, games, sets, tiebreaks, and three deuce rules.

Teams are 0 and 1, not near and far: teams change ends during a match.

Deuce rules (src/configs/events.yaml, score.deuce_rule):
- advantage:    win by two points from deuce, however long it takes.
- golden_point: at the first deuce, the next point wins the game.
- star_point:   advantage is played at the first two deuces; at the third
                deuce one deciding point wins the game (FIP, 2026).

A highlights package skips points, so this machine can score a full match
but the pipeline can only show each rally's outcome, never a running score.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

POINT_NAMES = ("0", "15", "30", "40")
GAME_POINTS = 4                 # 0, 15, 30, 40, game
LEAD_NEEDED = 2
DEUCE_POINTS = 3                # 40-40
DECIDING_DEUCE = {"advantage": None, "golden_point": 1, "star_point": 3}


@dataclass(frozen=True)
class ScoreRules:
    """Match format, from src/configs/events.yaml."""

    deuce_rule: str = "star_point"
    games_to_win_set: int = 6
    tiebreak_at_games: int = 6
    tiebreak_points_to_win: int = 7
    sets_to_win_match: int = 2


@dataclass(frozen=True)
class Score:
    """The state after some points. Pairs are (team 0, team 1)."""

    sets: tuple[int, int] = (0, 0)
    games: tuple[int, int] = (0, 0)
    points: tuple[int, int] = (0, 0)
    deuces: int = 0               # deuces reached in the current game
    tiebreak: bool = False
    winner: int | None = None     # the match winner, once there is one


def bump(pair: tuple[int, int], team: int) -> tuple[int, int]:
    """Add one to a team's count."""
    return (pair[0] + 1, pair[1]) if team == 0 else (pair[0], pair[1] + 1)


def add_point(score: Score, team: int, rules: ScoreRules = ScoreRules()) -> Score:
    """The score after `team` wins a point."""
    if score.winner is not None:
        raise ValueError("the match is over")
    if score.tiebreak:
        return add_tiebreak_point(score, team, rules)
    at_deuce = score.points[0] == score.points[1] >= DEUCE_POINTS
    deciding = DECIDING_DEUCE[rules.deuce_rule]
    points = bump(score.points, team)
    won, lost = points[team], points[1 - team]
    if (at_deuce and deciding is not None and score.deuces >= deciding) or \
            (won >= GAME_POINTS and won - lost >= LEAD_NEEDED):
        return add_game(score, team, rules)
    deuces = score.deuces + (1 if won == lost >= DEUCE_POINTS else 0)
    return replace(score, points=points, deuces=deuces)


def add_tiebreak_point(score: Score, team: int, rules: ScoreRules) -> Score:
    """A tiebreak point: first to tiebreak_points_to_win with a two-point lead takes the set."""
    points = bump(score.points, team)
    if points[team] >= rules.tiebreak_points_to_win and points[team] - points[1 - team] >= LEAD_NEEDED:
        return add_set(score, team, rules)
    return replace(score, points=points)


def add_game(score: Score, team: int, rules: ScoreRules) -> Score:
    """A game to `team`: the set at 6 with a two-game lead (or 7-5), a tiebreak at 6-6."""
    games = bump(score.games, team)
    won, lost = games[team], games[1 - team]
    if won >= rules.games_to_win_set and won - lost >= LEAD_NEEDED:
        return add_set(score, team, rules)
    tiebreak = games[0] == games[1] == rules.tiebreak_at_games
    return replace(score, games=games, points=(0, 0), deuces=0, tiebreak=tiebreak)


def add_set(score: Score, team: int, rules: ScoreRules) -> Score:
    """A set to `team`; the match ends at sets_to_win_match."""
    sets = bump(score.sets, team)
    winner = team if sets[team] == rules.sets_to_win_match else None
    return Score(sets=sets, winner=winner)


def point_text(score: Score) -> str:
    """The game score as a broadcast shows it: "15-30", "40-40", "AD-40", or tiebreak points."""
    a, b = score.points
    if score.tiebreak:
        return f"{a}-{b}"
    if a >= DEUCE_POINTS and b >= DEUCE_POINTS:
        if a == b:
            return "40-40"
        return "AD-40" if a > b else "40-AD"
    return f"{POINT_NAMES[a]}-{POINT_NAMES[b]}"


def play(winners: list[int], rules: ScoreRules = ScoreRules()) -> Score:
    """Score after a sequence of point winners, from 0-0."""
    score = Score()
    for team in winners:
        score = add_point(score, team, rules)
    return score
