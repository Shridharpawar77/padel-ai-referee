"""State of the shot-labelling tool (src/scripts/label_shots.py), with no window code.

One class per shot of data/derived/shots.json, plus cut-error flags: `x`
adds a missed cut inside the shot, `m` marks the cut at the shot's start as
false. Flags pressed before the class is set wait in `pending` and are saved
with the class, so the natural order (spot the cut, then classify) works.
"""

from __future__ import annotations

import copy
from pathlib import Path

from padel.io.labels import SHOT_CLASSES, save_shot_labels
from padel.splits import split_for_span

SHOT_KEYS = {
    "l": "live", "r": "replay", "c": "closeup", "g": "graphic", "o": "other",
    "enter": "accept", "x": "missed_cut", "m": "false_cut",
    "a": "previous", "left": "previous", "d": "next", "right": "next",
    "backspace": "undo", "q": "quit",
}
HELP = ("l=live r=replay c=closeup g=graphic o=other  enter=accept pre-label  x=+1 missed cut  "
        "m=false cut  a/d=prev/next  backspace=undo  q=quit")


def no_flags() -> dict:
    """Cut-error flags of a shot with nothing wrong."""
    return {"missed_cuts": 0, "false_cut": False}


class ShotLabelSession:
    """The shot on screen, the labels, flags waiting for a class, and the undo history."""

    def __init__(self, shots: list[dict], prelabels: dict[int, dict], labels: dict, labels_path: Path):
        self.shots = sorted(shots, key=lambda shot: shot["start_frame"])
        self.prelabels, self.labels, self.labels_path = prelabels, labels, Path(labels_path)
        self.pending = no_flags()
        self.history: list[tuple[dict, int]] = []
        self.message = ""
        done = {entry["shot_id"] for entry in labels["shots"]}
        self.index = next((i for i, shot in enumerate(self.shots) if shot["shot_id"] not in done),
                          len(self.shots) - 1)

    def shot(self) -> dict:
        """The shot on screen (from shots.json)."""
        return self.shots[self.index]

    def entry(self) -> dict | None:
        """The saved label of the shot on screen, if any."""
        return next((e for e in self.labels["shots"] if e["shot_id"] == self.shot()["shot_id"]), None)

    def flags(self) -> dict:
        """The cut flags that apply to the shot on screen: saved ones, or pending ones."""
        entry = self.entry()
        return {key: entry[key] for key in no_flags()} if entry else self.pending

    def prelabel(self) -> dict | None:
        """The pre-label record of the shot on screen: prelabel, p_live, scores."""
        return self.prelabels.get(self.shot()["shot_id"])

    def handle(self, action: str) -> bool:
        """Do one key action; return False when the tool should quit."""
        if action == "quit":
            return False
        if action in SHOT_CLASSES:
            self.set_class(action)
        elif action == "accept":
            self.accept_prelabel()
        elif action == "missed_cut":
            self.change_flags(missed_cuts=self.flags()["missed_cuts"] + 1)
        elif action == "false_cut":
            self.toggle_false_cut()
        elif action in ("previous", "next"):
            self.move(-1 if action == "previous" else 1)
        elif action == "undo":
            self.undo()
        return True

    def set_class(self, name: str) -> None:
        """Label the shot on screen with a class (keeping its flags), save, and move on."""
        self.remember()
        shot = self.shot()
        prelabel = self.prelabel()
        entry = {"shot_id": shot["shot_id"], "start_frame": shot["start_frame"], "end_frame": shot["end_frame"],
                 "split": split_for_span(shot["start_frame"], shot["end_frame"]), "class": name,
                 **self.flags(), "prelabel": prelabel["prelabel"] if prelabel else None}
        self.labels["shots"] = [e for e in self.labels["shots"] if e["shot_id"] != shot["shot_id"]] + [entry]
        self.save()
        self.message = f"shot {shot['shot_id']}: {name}"
        self.move(1)

    def accept_prelabel(self) -> None:
        """Enter: take the pre-label as the class."""
        prelabel = self.prelabel()
        if prelabel is None:
            self.message = "no pre-label for this shot"
            return
        self.set_class(prelabel["prelabel"])

    def toggle_false_cut(self) -> None:
        """m: the cut at this shot's start is (or is no longer) marked false. Not for the first shot."""
        if self.shot()["start_frame"] == 0:
            self.message = "the first shot starts the video; there is no cut to mark"
            return
        self.change_flags(false_cut=not self.flags()["false_cut"])

    def change_flags(self, **changes) -> None:
        """Update the flags: saved at once on a labelled shot, kept pending on an unlabelled one."""
        entry = self.entry()
        if entry is None:
            self.pending.update(changes)
        else:
            self.remember()
            entry.update(changes)
            self.save()
        self.message = f"flags: {self.flags()}"

    def move(self, step: int) -> None:
        """Go to another shot; pending flags are dropped."""
        if self.index + step >= len(self.shots):
            self.message = f"last shot; {len(self.labels['shots'])} of {len(self.shots)} labelled. q to quit."
        self.index = min(max(self.index + step, 0), len(self.shots) - 1)
        self.pending = no_flags()

    def remember(self) -> None:
        """Keep a copy of the labels and position, for undo."""
        self.history.append((copy.deepcopy(self.labels), self.index))

    def undo(self) -> None:
        """Put back the labels and position from before the last change, and save."""
        if not self.history:
            self.message = "nothing to undo"
            return
        self.labels, self.index = self.history.pop()
        self.pending = no_flags()
        self.save()
        self.message = "undone"

    def save(self) -> None:
        """Validate and write docs/labels/shots_rotterdam.json atomically."""
        save_shot_labels(self.labels_path, self.labels)
