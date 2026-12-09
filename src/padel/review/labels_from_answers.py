"""Turn the review page's answers into label files in docs/labels/SCHEMA.md format.

Answers (data/review/answers.json, written by src/scripts/review_server.py):
- "shot:<id>":  {class, missed_cuts, false_cut}
- "rally:<id>": {status ("open", "done", "skipped"), contacts {<candidate id>:
  {verdict ("yes", a contact type, or "not_contact"), in_out}}, added [{frame,
  x, y, type, side, in_out}], serve ({none: true} or {hit_frame, x, y,
  checks}), start_frame, end_frame (exclusive), cut_before_end, winner, end_reason}
- "ball:<frame>": {answer ("on_ball", "not_on_ball", "elsewhere", "no_ball"), x, y}

Only answered items become labels. Rejected proposals ("not_contact") are
dropped; contacts the reviewer added carry source "added". A rally enters
its split's file once its start is confirmed (serve answered, or start
nudged and confirmed); it is unfinished (end, winner and reason null) until
the winner and reason are answered.
"""

from __future__ import annotations

from padel.io.labels import CONTACT_TYPES, SERVE_CHECKS, SLOTS, rally_id_for, rally_split
from padel.splits import split_for_span

NOT_CONTACT = "not_contact"
# A confirmed racket contact this close to the serve hit is the serve's own contact.
SERVE_CONTACT_SNAP_FRAMES = 2


def shot_entries(answers: dict, shots: list[dict]) -> list[dict]:
    """Shot labels for every answered shot."""
    entries = []
    for shot in shots:
        answer = answers.get(f"shot:{shot['shot_id']}")
        if not answer or answer.get("class") is None:
            continue
        entries.append({"shot_id": shot["shot_id"], "start_frame": shot["start_frame"], "end_frame": shot["end_frame"],
                        "split": split_for_span(shot["start_frame"], shot["end_frame"]), "class": answer["class"],
                        "missed_cuts": int(answer.get("missed_cuts", 0)), "false_cut": bool(answer.get("false_cut", False)),
                        "prelabel": shot.get("prelabel")})
    return entries


def contact_label(kind: str, frame: int, x: float, y: float, side: str | None, slot: str | None,
                  in_out: str | None) -> dict | None:
    """One contact in SCHEMA form; None if a floor contact's in/out is still unanswered."""
    contact = {"frame": int(frame), "type": kind, "x": round(float(x), 1), "y": round(float(y), 1)}
    if kind in ("racket", "player"):
        contact["player_slot"] = slot if slot in SLOTS else "unclear"
        side = contact["player_slot"].split("_")[0] if contact["player_slot"] in SLOTS else side
    contact["side"] = None if kind == "net" else side
    if kind == "floor":
        if in_out is None:
            return None
        contact["in_out"] = in_out
    return contact


def confirmed_contacts(answer: dict, pool_entry: dict) -> list[dict]:
    """Reviewed proposals (minus rejections) and added misses, in frame order."""
    found = []
    for proposal in pool_entry["contacts"]:
        verdict = answer.get("contacts", {}).get(str(proposal["id"]))
        if not verdict or verdict["verdict"] == NOT_CONTACT:
            continue
        kind = proposal["type"] if verdict["verdict"] == "yes" else verdict["verdict"]
        if kind in CONTACT_TYPES:
            label = contact_label(kind, proposal["frame"], *proposal["ball_px"], proposal["side"],
                                  proposal.get("player_slot"), verdict.get("in_out"))
            if label:
                found.append(label)
    for added in answer.get("added", []):
        label = contact_label(added["type"], added["frame"], added["x"], added["y"], added.get("side"), None,
                              added.get("in_out"))
        if label:
            found.append({**label, "source": "added"})
    return sorted(found, key=lambda c: c["frame"])


def serve_label(answer: dict, pool_entry: dict) -> dict | None:
    """The serve in SCHEMA form when all four checks are answered; None otherwise or when no serve is visible."""
    serve = answer.get("serve") or {}
    if serve.get("none") or set(serve.get("checks", {})) != set(SERVE_CHECKS):
        return None
    proposed = (pool_entry.get("rally") or {}).get("serve") or {}
    slot = proposed.get("player_slot") if proposed.get("player_slot") in SLOTS else "unclear"
    return {"hit_frame": int(serve["hit_frame"]), "x": round(float(serve["x"]), 1), "y": round(float(serve["y"]), 1),
            "server_slot": slot, "checks": dict(serve["checks"])}


def with_serve_contact(contacts: list[dict], serve: dict) -> list[dict]:
    """Make sure the serve hit is a racket contact at hit_frame (SCHEMA): snap a nearby racket contact or add one."""
    hit = serve["hit_frame"]
    near = [c for c in contacts if c["type"] == "racket" and abs(c["frame"] - hit) <= SERVE_CONTACT_SNAP_FRAMES]
    rest = [c for c in contacts if c not in near[:1]]
    side = serve["server_slot"].split("_")[0] if serve["server_slot"] in SLOTS else (near[0]["side"] if near else None)
    base = near[0] if near else {"type": "racket", "x": serve["x"], "y": serve["y"], "source": "serve"}
    serve_contact = {**base, "frame": hit, "player_slot": serve["server_slot"], "side": side or "near"}
    return sorted([serve_contact, *rest], key=lambda c: c["frame"])


def rally_label(shot_id: int, answer: dict, pool_entry: dict) -> dict | None:
    """The rally in SCHEMA form, or None while its start is not confirmed (or it was skipped)."""
    if answer.get("status") == "skipped":
        return None
    serve = serve_label(answer, pool_entry)
    start = serve["hit_frame"] if serve else answer.get("start_frame")
    if start is None:
        return None
    finished = answer.get("end_frame") is not None and answer.get("winner") and answer.get("end_reason")
    end = int(answer["end_frame"]) if finished else None
    contacts = [c for c in confirmed_contacts(answer, pool_entry) if c["frame"] >= start and (end is None or c["frame"] < end)]
    if serve:
        contacts = with_serve_contact(contacts, serve)
    rally = {"rally_id": rally_id_for(int(start)), "shot_id": shot_id, "start_frame": int(start), "end_frame": end,
             "starts_mid_rally": serve is None, "cut_before_end": bool(answer.get("cut_before_end", False)) if finished else False,
             "contacts": contacts, "serve": serve, "point_won_by": answer.get("winner") if finished else None,
             "end_reason": answer.get("end_reason") if finished else None}
    rally["split"] = rally_split(rally)
    return rally


def rallies_by_split(answers: dict, proposals: dict) -> dict[str, list[dict]]:
    """Every labelled rally, grouped by its split (dev, eval, straddle)."""
    grouped = {"dev": [], "eval": [], "straddle": []}
    for key, answer in answers.items():
        if not key.startswith("rally:"):
            continue
        shot_id = int(key.split(":")[1])
        rally = rally_label(shot_id, answer, proposals["pool"][str(shot_id)])
        if rally:
            grouped[rally["split"]].append(rally)
    return grouped


def ball_review_entries(answers: dict, part3: list[dict]) -> list[dict]:
    """Answered Part 3 frames: the tracked position shown and the reviewer's verdict."""
    entries = []
    for row in part3:
        answer = answers.get(f"ball:{row['frame']}")
        if not answer:
            continue
        entry = {"frame": row["frame"], "shot_id": row["shot_id"], "tracked_px": row["tracked_px"],
                 "answer": answer["answer"]}
        if answer["answer"] == "elsewhere":
            entry["x"], entry["y"] = round(float(answer["x"]), 1), round(float(answer["y"]), 1)
        entries.append(entry)
    return entries
