"""State of the rally-labelling tool (src/scripts/label_rally.py), with no window code.

The session steps frame by frame through the live shots and records rallies:
start and end, every ball contact, the serve with its four checks, and how
the point ended. Formats: docs/labels/SCHEMA.md; rules: docs/labels/GUIDE.md.

Multi-key actions use a *mode*: a contact key may wait for in/out or a
player slot, the serve waits for the server's slot and four answers, the end
waits for the winner and the reason. Nothing is saved until the action is
complete; Esc cancels it. Every completed change is saved at once and can
be undone with backspace.

Contact sides come from the rally itself, never from a model: a racket or
player contact takes its slot's side; any other contact takes the side
opposite the last racket hitter (where the ball should now be). `t` flips
the side of the contact nearest the current frame when that guess is wrong.
"""

from __future__ import annotations

import copy
from typing import Callable

from padel.io.labels import SERVE_CHECKS, rally_id_for, rally_split
from padel.labelling.rally_store import RallyStore
from padel.splits import split_for_frame

NORMAL_KEYS = {
    "a": "back_1", "left": "back_1", "d": "forward_1", "right": "forward_1",
    "s": "back_10", "down": "back_10", "w": "forward_10", "up": "forward_10",
    "space": "play", "[": "previous_shot", "]": "next_shot",
    "b": "start_rally", "B": "start_mid_rally", "e": "end_rally", "E": "end_rally_at_cut",
    "1": "floor", "2": "glass", "3": "mesh", "4": "net", "5": "racket", "6": "player", "7": "other",
    "v": "serve", "x": "delete_contact", "X": "delete_rally", "t": "toggle_side",
    "z": "zoom", "tab": "overlay", "h": "help", "backspace": "undo", "q": "quit",
}
IN_OUT_KEYS = {"i": "in", "o": "out", "u": "unclear"}
SLOT_KEYS = {"q": "near_left", "w": "near_right", "e": "far_left", "r": "far_right", "u": "unclear",
             "enter": "nearest"}
ANSWER_KEYS = {"y": "yes", "n": "no", "u": "unclear"}
WINNER_KEYS = {"n": "near", "f": "far", "u": "unclear"}
END_REASON_KEYS = {"1": "double_bounce", "2": "wall_first", "3": "net", "4": "mesh_dead", "5": "out_of_court",
                   "6": "player_hit", "7": "double_fault", "8": "other", "u": "unclear"}
FRAME_STEPS = {"back_1": -1, "forward_1": 1, "back_10": -10, "forward_10": 10}
CONTACT_TYPES_BY_ACTION = ("floor", "glass", "mesh", "net", "racket", "player", "other")
OVERLAYS = ("none", "ball candidates", "players", "court lines", "all")

MODE_PROMPTS = {
    "normal": "",
    "in_out": "FLOOR: i=in  o=out  u=unclear  (esc cancels)",
    "contact_slot": "WHO: q=near_left w=near_right e=far_left r=far_right u=unclear enter=nearest player",
    "serve_slot": "SERVER: q=near_left w=near_right e=far_left r=far_right u=unclear enter=nearest player",
    "serve_checks": "SERVE CHECK {name}: y=yes n=no u=unclear",
    "winner": "WON BY: n=near f=far u=unclear",
    "end_reason": ("WHY: 1=double bounce 2=wall first 3=net 4=mesh dead 5=out of court 6=player hit "
                   "7=double fault 8=other u=unclear"),
}

# (frame, x, y) -> slot of the player nearest that point, or None without player data.
NearestSlot = Callable[[int, float, float], "str | None"]


def opposite(side: str) -> str:
    """near <-> far."""
    return "far" if side == "near" else "near"


def slot_side(slot: str) -> str | None:
    """near_left -> near; unclear -> None."""
    return slot.split("_")[0] if slot in ("near_left", "near_right", "far_left", "far_right") else None


def inferred_side(contacts_before: list[dict]) -> str:
    """Opposite the last racket hitter, where the ball should be now; near if nobody has hit yet."""
    hitters = [c for c in contacts_before if c["type"] == "racket" and c.get("side")]
    return opposite(hitters[-1]["side"]) if hitters else "near"


class RallyLabelSession:
    """Shots, position, rallies, the mode of a multi-key action, and the undo history."""

    def __init__(self, live_shots: list[dict], store: RallyStore, nearest_slot: NearestSlot | None = None):
        self.shots = sorted(live_shots, key=lambda shot: shot["start_frame"])
        self.store, self.nearest_slot = store, nearest_slot
        self.rallies = store.load()
        self.mode, self.pending, self.message, self.last_change = "normal", {}, "", "none yet"
        self.click: tuple[float, float] | None = None
        self.history: list[list[dict]] = []
        self.playing = self.zoomed = self.show_help = False
        self.overlay = 0
        self.shot_index, self.frame = self.resume_position()

    # ------------------------------------------------------------ position

    def resume_position(self) -> tuple[int, int]:
        """Where to start: in the open rally, else just after the last rally, else the first live shot.

        The frame is kept inside the shot it maps to, in case that rally's shot
        is no longer in the live list (its shot label changed).
        """
        open_rally = self.open_rally()
        if open_rally:
            last_labelled = max([open_rally["start_frame"]] + [c["frame"] for c in open_rally["contacts"]])
            resume = last_labelled
        elif self.rallies:
            last_labelled = max(rally["end_frame"] for rally in self.rallies) - 1   # the last rally's last frame
            resume = last_labelled + 1
        else:
            return 0, self.shots[0]["start_frame"]
        index = self.shot_index_of(last_labelled)
        shot = self.shots[index]
        return index, min(max(resume, shot["start_frame"]), shot["end_frame"] - 1)

    def shot_index_of(self, frame: int) -> int:
        """Index of the live shot holding a frame (the first shot if none does)."""
        return next((i for i, s in enumerate(self.shots) if s["start_frame"] <= frame < s["end_frame"]), 0)

    def shot(self) -> dict:
        """The live shot on screen."""
        return self.shots[self.shot_index]

    def set_frame(self, frame: int) -> None:
        """Move within the current shot (rallies never cross a cut); clears the click."""
        shot = self.shot()
        clamped = min(max(frame, shot["start_frame"]), shot["end_frame"] - 1)
        if clamped != frame:
            self.message = "end of shot: ] for the next live shot" if frame > clamped else "start of shot"
            self.playing = False
        if clamped != self.frame:
            self.click = None
        self.frame = clamped

    def go_to_shot(self, index: int) -> None:
        """Jump to the first frame of another live shot."""
        self.shot_index = min(max(index, 0), len(self.shots) - 1)
        self.frame, self.click, self.playing = self.shot()["start_frame"], None, False

    def is_eval_frame(self) -> bool:
        """True on eval frames, where model overlays and the nearest-player shortcut are off."""
        return split_for_frame(self.frame) == "eval"

    # ------------------------------------------------------------ rallies

    def open_rally(self) -> dict | None:
        """The rally still being labelled (no end yet), if any. There is at most one."""
        return next((rally for rally in self.rallies if rally["end_frame"] is None), None)

    def rally_at(self, frame: int) -> dict | None:
        """The finished rally whose span holds a frame, if any."""
        return next((r for r in self.rallies if r["end_frame"] is not None
                     and r["start_frame"] <= frame < r["end_frame"]), None)

    def next_rally_start(self, rally: dict) -> float:
        """Start frame of the first rally after this one (infinity if none)."""
        later = [r["start_frame"] for r in self.rallies if r["start_frame"] > rally["start_frame"]]
        return min(later) if later else float("inf")

    def target_rally(self, frame: int | None = None) -> dict | None:
        """The rally that contact, serve, end and delete keys act on at a frame (default: the current one).

        A finished rally holding the frame; else the open rally, but only in its
        own shot (rallies never cross a cut) and before the next rally starts.
        """
        frame = self.frame if frame is None else frame
        finished = self.rally_at(frame)
        if finished:
            return finished
        open_rally = self.open_rally()
        if (open_rally and open_rally["shot_id"] == self.shot()["shot_id"]
                and open_rally["start_frame"] <= frame < self.next_rally_start(open_rally)):
            return open_rally
        return None

    def new_rally(self, start: int, mid_rally: bool) -> dict:
        """An open rally starting at a frame of the current shot."""
        return {"rally_id": rally_id_for(start), "shot_id": self.shot()["shot_id"], "start_frame": start,
                "end_frame": None, "starts_mid_rally": mid_rally, "cut_before_end": False,
                "split": split_for_frame(start), "contacts": [], "serve": None,
                "point_won_by": None, "end_reason": None}

    def can_start_here(self) -> bool:
        """A rally may start here if none is open and no finished rally covers this frame."""
        if self.open_rally():
            self.message = "a rally is already open: end it (e) or delete it (X) first"
            return False
        if self.rally_at(self.frame):
            self.message = "this frame is inside a finished rally"
            return False
        return True

    # ---------------------------------------------------------------- keys

    def handle(self, key: str) -> bool:
        """Act on one key name in the current mode; return False when the tool should quit."""
        if key == "esc" and self.mode != "normal":
            self.mode, self.pending, self.message = "normal", {}, "cancelled"
            return True
        handlers = {"normal": self.handle_normal, "in_out": self.handle_in_out,
                    "contact_slot": self.handle_slot, "serve_slot": self.handle_slot,
                    "serve_checks": self.handle_serve_check, "winner": self.handle_winner,
                    "end_reason": self.handle_end_reason}
        keep_going = handlers[self.mode](key) is not False
        if self.mode != "normal":
            # A half-entered action belongs to the frame it started on: playback must not move on.
            self.playing = False
        return keep_going

    def handle_normal(self, key: str) -> bool:
        """Navigation, rally start and end, contacts, serve, edits and view toggles."""
        action = NORMAL_KEYS.get(key)
        if action == "quit":
            return False
        if action in FRAME_STEPS:
            self.playing = False
            self.set_frame(self.frame + FRAME_STEPS[action])
        elif action in ("previous_shot", "next_shot"):
            self.go_to_shot(self.shot_index + (1 if action == "next_shot" else -1))
        elif action in ("start_rally", "start_mid_rally"):
            self.start_rally(mid_rally=action == "start_mid_rally")
        elif action in ("end_rally", "end_rally_at_cut"):
            self.begin_end(cut=action == "end_rally_at_cut")
        elif action in CONTACT_TYPES_BY_ACTION:
            self.begin_contact(action)
        elif action is not None:
            self.handle_other(action)
        return True

    def handle_other(self, action: str) -> None:
        """Serve, deletes, side flip, undo and the view toggles."""
        if action == "serve":
            self.begin_serve()
        elif action == "delete_contact":
            self.delete_nearest_contact()
        elif action == "delete_rally":
            self.delete_rally()
        elif action == "toggle_side":
            self.toggle_side()
        elif action == "undo":
            self.undo()
        elif action == "play":
            self.playing = not self.playing
        elif action == "zoom":
            self.zoomed = not self.zoomed
        elif action == "overlay":
            self.overlay = (self.overlay + 1) % len(OVERLAYS)
        elif action == "help":
            self.show_help = not self.show_help

    def handle_in_out(self, key: str) -> None:
        """i, o or u completes a floor contact."""
        if key in IN_OUT_KEYS:
            self.add_contact({**self.pending, "in_out": IN_OUT_KEYS[key]})

    def handle_slot(self, key: str) -> None:
        """A slot key completes a racket or player contact, or names the server."""
        slot = SLOT_KEYS.get(key)
        if slot == "nearest":
            slot = self.nearest_player_slot()
        if slot is None:
            return
        if self.mode == "contact_slot":
            side = slot_side(slot) or self.pending["side"]
            self.add_contact({**self.pending, "side": side, "player_slot": slot})
        else:
            self.pending["server_slot"] = slot
            self.mode = "serve_checks"

    def handle_serve_check(self, key: str) -> None:
        """y, n or u answers the next serve check; the fourth answer saves the serve."""
        if key not in ANSWER_KEYS:
            return
        checks = self.pending["checks"]
        checks[SERVE_CHECKS[len(checks)]] = ANSWER_KEYS[key]
        if len(checks) == len(SERVE_CHECKS):
            self.finish_serve()

    def handle_winner(self, key: str) -> None:
        """n, f or u: who won the point; then ask why."""
        if key in WINNER_KEYS:
            self.pending["point_won_by"] = WINNER_KEYS[key]
            self.mode = "end_reason"

    def handle_end_reason(self, key: str) -> None:
        """1-8 or u: why the point ended; saves the rally's end."""
        if key in END_REASON_KEYS:
            self.finish_end(END_REASON_KEYS[key])

    def prompt(self) -> str:
        """What the current mode is waiting for."""
        if self.mode == "serve_checks":
            return MODE_PROMPTS["serve_checks"].format(name=SERVE_CHECKS[len(self.pending["checks"])])
        return MODE_PROMPTS[self.mode]

    # ------------------------------------------------------- rally edits

    def start_rally(self, mid_rally: bool) -> None:
        """b (serve hit) or B (first live frame of a rally already under way)."""
        if not self.can_start_here():
            return
        self.remember()
        self.rallies.append(self.new_rally(self.frame, mid_rally))
        self.save(f"rally started at {self.frame}" + (" (mid-rally)" if mid_rally else ""))

    def begin_end(self, cut: bool) -> None:
        """e at the point-ending contact (E when the shot cuts away first); then winner and reason."""
        rally = self.open_rally()
        if rally is None or self.target_rally() is not rally:
            # target_rally keeps the open rally to its own shot and before the next rally,
            # so an end accepted here never crosses a cut or overlaps another rally.
            self.message = "no open rally here (it starts later, is in another shot, or a later rally is in the way)"
            return
        if any(c["frame"] > self.frame for c in rally["contacts"]):
            self.message = "this rally has contacts after this frame"
            return
        self.pending, self.mode = {"end_frame": self.frame + 1, "cut_before_end": cut}, "winner"

    def finish_end(self, reason: str) -> None:
        """Save the end, winner and reason; warn if the rally straddles a dev/eval block edge."""
        self.remember()
        rally = self.open_rally()
        rally.update(end_frame=self.pending["end_frame"], cut_before_end=self.pending["cut_before_end"],
                     point_won_by=self.pending["point_won_by"], end_reason=reason)
        self.mode, self.pending = "normal", {}
        message = f"rally {rally['rally_id']} ended: {rally['point_won_by']} won, {reason}"
        if rally_split(rally) == "straddle":
            message += ". WARNING: it straddles a dev/eval block edge, so it goes to docs/labels/straddle/ and is used for nothing"
        self.save(message)

    def begin_contact(self, kind: str) -> None:
        """A contact key: needs a rally here; uses the click on this frame if there is one."""
        rally = self.target_rally()
        if rally is None:
            self.message = "no rally here: press b at the serve hit first"
            return
        x, y = (round(self.click[0], 1), round(self.click[1], 1)) if self.click else (None, None)
        before = [c for c in rally["contacts"] if c["frame"] <= self.frame]
        side = None if kind == "net" else inferred_side(before)
        self.pending = {"frame": self.frame, "type": kind, "x": x, "y": y, "side": side}
        self.mode = {"floor": "in_out", "racket": "contact_slot", "player": "contact_slot"}.get(kind, "normal")
        if self.mode == "normal":
            self.add_contact(self.pending)

    def add_contact(self, contact: dict) -> None:
        """Store a finished contact in the rally holding its frame, in frame order, and save."""
        self.remember()
        rally = self.target_rally(contact["frame"])
        rally["contacts"] = sorted(rally["contacts"] + [contact], key=lambda c: c["frame"])
        self.mode, self.pending, self.click = "normal", {}, None
        where = "no position (hidden)" if contact["x"] is None else f"({contact['x']:.0f}, {contact['y']:.0f})"
        self.save(f"{contact['type']} {contact['side'] or ''} at {contact['frame']} {where}")

    def begin_serve(self) -> None:
        """v at the serve hit, after clicking the ball: then the server's slot and the four checks."""
        if self.click is None:
            self.message = "click the ball at the serve hit first"
            return
        rally = self.target_rally()
        if rally and rally["start_frame"] != self.frame:
            self.message = "the serve hit is the rally start: go to this rally's first frame"
            return
        if rally is None and not self.can_start_here():
            return
        x, y = self.click
        self.pending = {"frame": self.frame, "x": x, "y": y, "checks": {}}
        self.mode = "serve_slot"

    def finish_serve(self) -> None:
        """Save the serve and its racket contact, on the rally starting here (opened if needed)."""
        self.remember()
        frame, slot = self.pending["frame"], self.pending["server_slot"]
        rally = self.target_rally(frame)
        if rally is None:
            rally = self.new_rally(frame, mid_rally=False)
            self.rallies.append(rally)
        rally["starts_mid_rally"] = False
        rally["serve"] = {"hit_frame": frame, "x": round(self.pending["x"], 1), "y": round(self.pending["y"], 1),
                          "server_slot": slot, "checks": dict(self.pending["checks"])}
        # With the server unclear, the side is unknown too: "near" is a placeholder that t can flip.
        hit = {"frame": frame, "type": "racket", "x": rally["serve"]["x"], "y": rally["serve"]["y"],
               "side": slot_side(slot) or "near", "player_slot": slot}
        rally["contacts"] = [c for c in rally["contacts"] if not (c["frame"] == frame and c["type"] == "racket")]
        rally["contacts"] = sorted(rally["contacts"] + [hit], key=lambda c: c["frame"])
        self.mode, self.pending, self.click = "normal", {}, None
        self.save(f"serve by {slot}: {rally['serve']['checks']}")

    def nearest_contact(self) -> tuple[dict, dict] | tuple[None, None]:
        """(rally, contact) for the target rally's contact nearest the current frame."""
        rally = self.target_rally()
        if rally is None or not rally["contacts"]:
            return None, None
        return rally, min(rally["contacts"], key=lambda c: abs(c["frame"] - self.frame))

    def delete_nearest_contact(self) -> None:
        """x: delete the contact nearest the current frame (and the serve, if it was the serve hit)."""
        rally, contact = self.nearest_contact()
        if contact is None:
            self.message = "no contact to delete here"
            return
        self.remember()
        rally["contacts"].remove(contact)
        if rally["serve"] and contact["type"] == "racket" and contact["frame"] == rally["serve"]["hit_frame"]:
            rally["serve"] = None
        self.save(f"deleted {contact['type']} at {contact['frame']}")

    def delete_rally(self) -> None:
        """X: delete the rally here (finished, or open and started at or before here) with its contacts."""
        rally = self.target_rally()
        if rally is None:
            self.message = "no rally here"
            return
        self.remember()
        self.rallies.remove(rally)
        self.save(f"deleted rally {rally['rally_id']}")

    def toggle_side(self) -> None:
        """t: flip near/far on the contact nearest the current frame.

        Not for net contacts (no side), nor for contacts with a known player
        slot, whose side is the slot's: re-enter those with the right slot.
        """
        rally, contact = self.nearest_contact()
        if contact is None or contact["type"] == "net":
            self.message = "no contact with a side here"
            return
        if slot_side(contact.get("player_slot", "")):
            self.message = "this contact's side follows its player slot: delete it (x) and re-enter it"
            return
        self.remember()
        contact["side"] = opposite(contact["side"])
        self.save(f"{contact['type']} at {contact['frame']} is now {contact['side']}")

    def nearest_player_slot(self) -> str | None:
        """Slot of the tracked player nearest the click (dev frames only, needs player data)."""
        if self.is_eval_frame():
            self.message = "nearest player is off on eval frames (labels must not lean on the models)"
            return None
        point = self.click or (self.pending.get("x"), self.pending.get("y"))
        if self.nearest_slot is None or point[0] is None:
            self.message = "no player data or no click: use q/w/e/r/u"
            return None
        slot = self.nearest_slot(self.frame, *point)
        if slot is None:
            self.message = "no tracked player with a slot on this frame: use q/w/e/r/u"
        return slot

    # ------------------------------------------------------- save and undo

    def remember(self) -> None:
        """Keep a copy of every rally, for undo."""
        self.history.append(copy.deepcopy(self.rallies))

    def undo(self) -> None:
        """Put back the rallies from before the last saved change, and save."""
        if not self.history:
            self.message = "nothing to undo"
            return
        self.rallies = self.history.pop()
        self.save("undone")

    def save(self, message: str) -> None:
        """Write every split's file (atomic, validated) and show what changed."""
        self.store.save(self.rallies)
        self.message = self.last_change = message

    # ------------------------------------------------------------- status

    def status_lines(self, fps: float) -> list[str]:
        """Status bar: shot, frame, time, split, rally, mode prompt and last message."""
        shot = self.shot()
        rally = self.target_rally()
        if rally:
            state = "open" if rally["end_frame"] is None else f"ends {rally['end_frame'] - 1}"
            rally_text = f"rally {rally['rally_id']} ({state}, {len(rally['contacts'])} contacts)"
        else:
            rally_text = "no rally here"
        click = f"click ({self.click[0]:.0f}, {self.click[1]:.0f})" if self.click else "no click"
        first = (f"shot {shot['shot_id']} [{self.shot_index + 1}/{len(self.shots)} live]  frame {self.frame}  "
                 f"{self.frame / fps:.2f} s  {split_for_frame(self.frame)}  {rally_text}  {click}  "
                 f"overlay: {OVERLAYS[self.overlay]}{'  PLAYING' if self.playing else ''}")
        return [first, self.prompt() or self.message, f"last change: {self.last_change}    h = help"]
