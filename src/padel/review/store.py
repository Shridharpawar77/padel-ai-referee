"""The review's saved state: answers on disk, and the label files rebuilt from them after every answer.

ReviewStore holds the plan, the proposals and the answers. Every answer is
written to data/review/answers.json at once (atomically), then the label
files are rebuilt from all answers and saved through padel.io.labels, which
validates them: docs/labels/shots_rotterdam.json, docs/labels/{dev,eval}/rallies.json
and docs/labels/eval/ball_review.json. It never reads a label file.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from padel.io.labels import load_json, save_json_atomic, save_rallies, save_shot_labels, utc_now
from padel.review.labels_from_answers import ball_review_entries, rallies_by_split, shot_entries

VIDEO = "data/raw/MO6ZyevAtdU.mp4"
BALL_ANSWERS = ("on_ball", "not_on_ball", "elsewhere", "no_ball")


class ReviewStore:
    """Answers for one review (real state: they change with every key press)."""

    def __init__(self, review_dir: Path, labels_dir: Path, shots_file: Path, answers_path: Path | None = None):
        self.review_dir, self.labels_dir, self.shots_file = Path(review_dir), Path(labels_dir), Path(shots_file)
        self.plan = load_json(self.review_dir / "plan.json")
        self.proposals = load_json(self.review_dir / "proposals.json")
        self.answers_path = Path(answers_path) if answers_path else self.review_dir / "answers.json"
        self.answers = load_json(self.answers_path)["answers"] if self.answers_path.exists() else {}

    def state(self) -> dict:
        """Everything the page needs to draw itself and resume."""
        return {"plan": self.plan, "proposals": self.proposals, "answers": self.answers}

    def answer(self, key: str, value) -> list[str]:
        """Save one answer (None deletes it), then rebuild the labels; returns any validation problems."""
        if value is None:
            self.answers.pop(key, None)
        else:
            self.answers[key] = value
        save_json_atomic(self.answers_path, {"updated_utc": utc_now(), "answers": self.answers})
        return self.write_labels()

    def meta(self, **extra) -> dict:
        """The meta block of every label file the review writes."""
        return {"video": VIDEO, "tool": "review/ page via scripts/review_server.py", "model_assisted": True,
                "proposals_commit": self.proposals["meta"]["proposals_commit"], "plan_seed": self.plan["seed"],
                **extra}

    def write_labels(self) -> list[str]:
        """Rebuild and save every label file that has answers; a file that fails validation is not written."""
        problems = []
        shots = shot_entries(self.answers, self.proposals["shots"])
        if shots:
            sha = hashlib.sha256(self.shots_file.read_bytes()).hexdigest()
            data = {"meta": self.meta(shots_file="data/derived/shots.json", shots_sha256=sha), "shots": shots}
            problems += self.saved(save_shot_labels, self.labels_dir / "shots_rotterdam.json", data)
        if any(key.startswith("rally:") for key in self.answers):
            for split, rallies in rallies_by_split(self.answers, self.proposals).items():
                if rallies or split != "straddle":
                    path = self.labels_dir / split / "rallies.json"
                    problems += self.saved(save_rallies, path, {"meta": self.meta(), "rallies": rallies})
        balls = ball_review_entries(self.answers, self.proposals["part3"])
        if balls:
            problems += self.save_ball_review(balls)
        return problems

    @staticmethod
    def saved(save, path: Path, data: dict) -> list[str]:
        """Run a padel.io.labels save; a refused file comes back as its problems (the answers stay saved)."""
        try:
            save(path, data)
        except ValueError as refused:          # the validator lists every problem in the message
            return [str(refused)]
        return []

    def save_ball_review(self, entries: list[dict]) -> list[str]:
        """docs/labels/eval/ball_review.json (format in docs/labels/SCHEMA.md); written only from the page."""
        bad = [e["frame"] for e in entries if e["answer"] not in BALL_ANSWERS]
        if bad:
            return [f"ball review: unknown answers at frames {bad}"]
        data = {"meta": {**self.meta(), "updated_utc": utc_now()}, "frames": entries}
        save_json_atomic(self.labels_dir / "eval" / "ball_review.json", data)
        return []


def plan_and_proposals_exist(review_dir: Path) -> bool:
    """Has src/scripts/build_review.py been run?"""
    return (Path(review_dir) / "plan.json").exists() and (Path(review_dir) / "proposals.json").exists()


def dumps(data) -> bytes:
    """Compact JSON bytes for the API."""
    return json.dumps(data, separators=(",", ":")).encode()
