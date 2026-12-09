"""State of the ball-labelling tool (src/scripts/label_ball.py), with no window code.

The tool labels the `label_frames` of the bake-off stretches in
data/derived/bakeoff_stretches.json: the main stretches first, and a backup
in place of any stretch the labeller rejects as not live play. It never
loads or shows a model's output: the labels judge the models, so they must
not lean on them.
"""

from __future__ import annotations

import copy
from pathlib import Path

from padel.evaluation.meta import sha256_of
from padel.io.labels import save_ball_labels

REJECT_REASON = "not live play"
# Context stepping (, and .) stays within half a second of the label frame.
MAX_CONTEXT_OFFSET = 15

BALL_KEYS = {
    "n": "not_visible", "u": "unsure",
    "a": "previous", "left": "previous", "d": "next", "right": "next",
    ",": "context_back", ".": "context_forward",
    "r": "reject", "backspace": "undo", "q": "quit",
}
HELP = ("click=ball centre  n=not visible  u=unsure  a/d or arrows=prev/next  ,/.=context frame  "
        "r=reject stretch  backspace=undo  q=quit")
RULES = ("Visible = some part of the ball can be seen. Click the ball centre, or the centre of its blur "
         "streak; with comb stripes, the centre of the brightest striped body. Unsure if you cannot decide. "
         "See docs/labels/GUIDE.md.")


def stretch_entry(stretch: dict) -> dict:
    """The fields of a bakeoff_stretches.json stretch that the label file keeps."""
    return {key: stretch[key] for key in ("stretch_id", "shot_id", "start_frame", "end_frame", "label_frames")}


def new_label_file(stretches_file: dict, stretches_path: Path, video: str) -> dict:
    """An empty ball-label file that uses the main (non-backup) stretches."""
    main = [stretch_entry(s) for s in stretches_file["stretches"] if not s["backup"]]
    meta = {"video": video, "stretches_file": str(stretches_path), "stretches_sha256": sha256_of(stretches_path),
            "tool": "scripts/label_ball.py", "rules": RULES}
    return {"meta": meta, "stretches": main, "rejected_stretches": [], "frames": []}


class BallLabelSession:
    """Which label frame is shown, the labels so far, and the undo history."""

    def __init__(self, stretches_file: dict, labels: dict, labels_path: Path):
        self.all_stretches = stretches_file["stretches"]
        self.labels, self.labels_path = labels, Path(labels_path)
        self.offset = 0               # context frames away from the label frame
        self.history: list[tuple[dict, int]] = []
        self.message = ""
        self.index = self.first_unlabelled()

    # ------------------------------------------------------------ queries

    def plan(self) -> list[tuple[int, int]]:
        """(stretch_id, frame) of every label frame of the stretches in use, in order."""
        return [(s["stretch_id"], frame) for s in self.labels["stretches"] for frame in s["label_frames"]]

    def first_unlabelled(self) -> int:
        """Index of the first plan frame without a label (the last frame if all are done)."""
        done = {label["frame"] for label in self.labels["frames"]}
        plan = self.plan()
        return next((i for i, (_, frame) in enumerate(plan) if frame not in done), max(len(plan) - 1, 0))

    def label_frame(self) -> int:
        """The label frame being worked on."""
        return self.plan()[self.index][1]

    def shown_frame(self) -> int:
        """The frame on screen: the label frame, or a context frame near it."""
        return self.label_frame() + self.offset

    def label_of(self, frame: int) -> dict | None:
        """The label of a frame, if it has one."""
        return next((label for label in self.labels["frames"] if label["frame"] == frame), None)

    def progress(self) -> str:
        """For the status line: stretch, frame, position and how many are done."""
        stretch_id, frame = self.plan()[self.index]
        context = f"  (context {self.offset:+d}: labelling off)" if self.offset else ""
        return (f"stretch {stretch_id}  frame {frame}{context}  [{self.index + 1}/{len(self.plan())}]  "
                f"labelled {len(self.labels['frames'])}")

    # ------------------------------------------------------------ actions

    def handle(self, action: str) -> bool:
        """Do one key action; return False when the tool should quit."""
        if action == "quit":
            return False
        moves = {"previous": -1, "next": 1}
        if action in moves:
            self.move(moves[action])
        elif action in ("context_back", "context_forward"):
            self.step_context(-1 if action == "context_back" else 1)
        elif action in ("not_visible", "unsure"):
            self.record(action)
        elif action == "reject":
            self.reject_stretch()
        elif action == "undo":
            self.undo()
        return True

    def click(self, x: float, y: float) -> None:
        """A click on the ball at source pixel (x, y)."""
        self.record("visible", x, y)

    def record(self, status: str, x: float | None = None, y: float | None = None) -> None:
        """Label the current label frame, save, and move to the next one."""
        if self.offset:
            self.message = "on a context frame: press , or . to get back to the label frame first"
            return
        self.remember()
        stretch_id, frame = self.plan()[self.index]
        label = {"frame": frame, "stretch_id": stretch_id, "status": status}
        if status == "visible":
            label.update(x=round(x, 1), y=round(y, 1))
        self.labels["frames"] = [old for old in self.labels["frames"] if old["frame"] != frame] + [label]
        self.save()
        self.message = f"frame {frame}: {status}"
        self.move(1)

    def move(self, step: int) -> None:
        """Go to another label frame; stops at the ends of the plan."""
        last = len(self.plan()) - 1
        if self.index + step > last:
            self.message = f"last frame; {len(self.labels['frames'])} of {last + 1} labelled. q to quit."
        self.index = min(max(self.index + step, 0), last)
        self.offset = 0

    def step_context(self, step: int) -> None:
        """Show a neighbouring source frame, for context only."""
        self.offset = min(max(self.offset + step, -MAX_CONTEXT_OFFSET), MAX_CONTEXT_OFFSET)

    def reject_stretch(self) -> None:
        """Throw out the current stretch as not live play and bring in the next unused backup."""
        self.remember()
        stretch_id = self.plan()[self.index][0]
        self.labels["stretches"] = [s for s in self.labels["stretches"] if s["stretch_id"] != stretch_id]
        self.labels["frames"] = [f for f in self.labels["frames"] if f["stretch_id"] != stretch_id]
        self.labels["rejected_stretches"].append({"stretch_id": stretch_id, "reason": REJECT_REASON})
        backup = self.next_backup()
        if backup is not None:
            self.labels["stretches"].append(stretch_entry(backup))
        self.save()
        self.message = (f"rejected stretch {stretch_id}; " +
                        (f"backup {backup['stretch_id']} added" if backup else "no backup left"))
        if self.plan():
            self.index, self.offset = self.first_unlabelled(), 0

    def next_backup(self) -> dict | None:
        """The first backup stretch that is neither in use nor rejected."""
        used = {s["stretch_id"] for s in self.labels["stretches"]}
        used |= {r["stretch_id"] for r in self.labels["rejected_stretches"]}
        return next((s for s in self.all_stretches if s["backup"] and s["stretch_id"] not in used), None)

    def remember(self) -> None:
        """Keep a copy of the labels and position, for undo."""
        self.history.append((copy.deepcopy(self.labels), self.index))

    def undo(self) -> None:
        """Put back the labels and position from before the last change, and save."""
        if not self.history:
            self.message = "nothing to undo"
            return
        self.labels, self.index = self.history.pop()
        self.offset = 0
        self.save()
        self.message = "undone"

    def save(self) -> None:
        """Validate and write the label file atomically (padel.io.labels)."""
        save_ball_labels(self.labels_path, self.labels)
