"""Error analysis after the freeze: failure types per class, reflection guesses, the in/out labels, crop strips.

Reads the frozen rally logs (docs/outputs/v1_0/rallies/), the labels of both splits,
the reviewer's answers to the proposals, the contact candidates, WASB's raw
peaks, the cameras and C3's reflection list, and the bounce funnels
(src/scripts/bounce_funnel.py). Changes nothing that shapes an output.

Session F added, for the bounces added on the second look (the ones the
pipeline missed): their own failure rows (with the source of each label),
the logged predictions that match an added bounce and matched nothing in
the first labels (why precision moved), how many dev candidates the
contact model was fitted as "not a contact" that match a bounce added later,
and a crop strip of the main way missed bounces are lost.

Writes docs/results/error_analysis.json (every row with shot and frame) and
docs/figures/errors_<type>.jpg (one crop strip per main failure type: frames
-2, 0 and +2 around the contact, 720p or smaller). The narrative is in
docs/results/error_analysis.md, written by hand from the JSON.

Usage:
    python src/scripts/error_analysis.py [--rallies docs/outputs/v1_0/rallies]
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

import cv2
import numpy as np

from padel.court.camera_frames import camera_at
from padel.evaluation.events import UNSURE_TYPE, contacts_in_span, match_contacts, without_added, without_unsure
from padel.evaluation.rally_scores import BOUNCE_SURFACES, matched_pairs
from padel.evaluation.reflection_check import mirror_match
from padel.events.in_out import apply_homography
from padel.events.review_fit import sure_candidates
from padel.events.shot_contacts import contacts_path
from padel.io.ball_candidates import read_candidates
from padel.io.derived import derived_dir, events_dir, load_cameras, load_court_samples, nearest_sample, shot_name
from padel.io.event_log import RallyLog
from padel.io.labels import load_rallies
from padel.io.video import read_frame
from padel.qa import caption, crop, montage

VIDEO = Path("data/raw/MO6ZyevAtdU.mp4")
BOUNCES = ("floor", "glass", "mesh", "net")
BACK_WALL_NEAR_M = 3.0        # "near a back wall": within 3 m of y = 0 or y = 20 (the back glass is 3 m high)
FAST_PX = 30.0                # image speed before the contact above which a ball streaks over several pixels
STRIP_EXAMPLES = 4            # rows per crop strip
TILE_PX = 170                 # crop size at 1080p: 3 x 170 wide, 4 x 170 tall plus a title (under 720p)
LOST_AT_NAMES = {"lost at wasb_peak": "no WASB peak at the ball", "lost at in_track": "not in the final track",
                 "lost at candidate": "no contact candidate", "lost at asserted": "P(real) under 0.5"}


def candidates_of(shot_id: int) -> dict[int, dict]:
    """{frame: candidate} of a shot's contact file."""
    return {c["frame"]: c for c in json.loads(contacts_path(shot_id).read_text())["contacts"]}


def answers_by_frame(proposals: dict, answers: dict, shot_id: int) -> dict[int, str]:
    """{frame: the reviewer's class} for every proposed contact of a reviewed shot ("none": not a contact)."""
    rally = answers.get(f"rally:{shot_id}", {"contacts": {}})
    out = {}
    for c in proposals["pool"][str(shot_id)]["contacts"]:
        a = rally["contacts"].get(str(c["id"]))
        if a:
            out[c["frame"]] = c["type"] if a["verdict"] == "yes" else "none" if a["verdict"] == "not_contact" \
                else a["verdict"]
    return out


def type_failure(label_type: str, candidate: dict | None) -> str:
    """The failure type of a labelled bounce the pipeline typed wrong."""
    if candidate is None:
        return "no candidate"
    got, source = candidate["type"], candidate.get("type_source")
    if source == "physical rule":
        return f"removed by the {candidate['physical_rule']['rule']} rule"
    if source == "rally structure":
        return f"typed {got} by the rally structure"
    if got == "other":
        return "rules could not place it (other)"
    if got in ("racket", "player"):
        return "taken for a hit"
    if {label_type, got} <= {"floor", "glass", "mesh"}:
        return "floor and wall confused" if "floor" in (label_type, got) else "glass and mesh confused"
    return f"{label_type} typed {got}"


def bounce_errors(split: str) -> list[dict]:
    """Every labelled bounce the funnel lost, with its failure type and the candidate's features."""
    funnel = json.loads(Path(f"docs/results/bounce_funnel_{split}.json").read_text())["bounces"]
    rows = []
    for b in funnel:
        if b["lost_at"] is None:
            continue
        cands = candidates_of(b["shot_id"])
        near = [c for f, c in cands.items() if abs(f - b["frame"]) <= 3]
        cand = min(near, key=lambda c: abs(c["frame"] - b["frame"])) if near else None
        kind = type_failure(b["type"], cand) if b["lost_at"] == "type_right" else f"lost at {b['lost_at']}"
        rows.append({"split": split, "shot_id": b["shot_id"], "frame": b["frame"], "label": b["type"],
                     "half": b["half"], "source": b.get("source", "proposal"), "failure": kind,
                     "candidate_type": cand["type"] if cand else None,
                     "candidate_frame": cand["frame"] if cand else None,
                     "candidate_p": cand.get("p") if cand else None,
                     "ball_px": cand["ball_px"] if cand else None,
                     "label_px": labelled_px(split, b["shot_id"], b["frame"]),
                     "tracknet_peak": b.get("tracknet_peak"),
                     "speed_px": cand.get("speed_before_px") if cand else None})
    return rows


def labelled_px(split: str, shot_id: int, frame: int) -> list[float] | None:
    """The labelled ball pixel of a bounce (by shot and frame), or None if it has none."""
    for rally in finished(split):
        for c in rally["contacts"]:
            if rally["shot_id"] == shot_id and c["frame"] == frame and c.get("x") is not None:
                return [c["x"], c["y"]]
    return None


def predictions_matching_added(split: str, logs: list[RallyLog], proposals: dict, answers: dict) -> list[dict]:
    """Logged bounce-typed contacts (every candidate) that match a label today and matched none in the first
    labels (without the added bounces): why precision can move with recall. With the reviewer's answer to the
    proposal at that frame."""
    rows = []
    for rally in finished(split):
        events = contacts_in_span(logs, rally["start_frame"], rally["end_frame"])
        said = answers_by_frame(proposals, answers, rally["shot_id"])
        matched = {}
        for name, contacts in (("first", without_added(rally["contacts"])), ("today", rally["contacts"])):
            labels, kept, _ = without_unsure(contacts, events)
            matched[name] = {id(e): label for label, e in matched_pairs(labels, kept, BOUNCE_SURFACES)[2]}
        for e in events:
            if id(e) in matched["today"] and id(e) not in matched["first"]:
                label = matched["today"][id(e)]
                rows.append({"split": split, "shot_id": rally["shot_id"], "frame": e.frame, "predicted": e.surface,
                             "p": round(e.p, 3), "label_frame": label["frame"], "label_type": label["type"],
                             "label_source": label.get("source", "proposal"),
                             "answer_to_proposal": said.get(e.frame, "not proposed")})
    return rows


def contact_model_flips() -> dict:
    """Dev candidates the contact model was fitted on: how many it learned as "not a contact" (no first label
    within the scorer's matching) that match a label once the second look's bounces are added."""
    flips, total, real_first = [], 0, 0
    for rally in finished("dev"):
        first = dict(rally, contacts=without_added(rally["contacts"]))
        kept, real_before, _ = sure_candidates(first)
        _, real_now, _ = sure_candidates(rally)
        total += len(kept)
        real_first += sum(real_before)
        flips += [{"shot_id": rally["shot_id"], "frame": c["frame"], "type": c["type"], "p": c.get("p")}
                  for c, before, now in zip(kept, real_before, real_now) if now and not before]
    return {"candidates": total, "real_in_first_labels": real_first, "false_then_real": len(flips), "rows": flips}


def false_positives(split: str, logs: list[RallyLog], proposals: dict, answers: dict, min_p: float) -> list[dict]:
    """Logged bounce-typed contacts (p >= min_p) in finished labelled rallies that match no sure bounce label,
    with the reviewer's answer to the proposal at that frame."""
    rows = []
    for rally in finished(split):
        events = contacts_in_span(logs, rally["start_frame"], rally["end_frame"])
        labels, events, _ = without_unsure(rally["contacts"], events)
        bounces = [e for e in events if e.surface in BOUNCES and e.p >= min_p]
        label_bounces = [c for c in labels if c["type"] in BOUNCES]
        matched = {j for _, j in match_contacts([c["frame"] for c in label_bounces], [e.frame for e in bounces])}
        said = answers_by_frame(proposals, answers, rally["shot_id"])
        for j, e in enumerate(bounces):
            if j not in matched:
                rows.append({"split": split, "shot_id": rally["shot_id"], "frame": e.frame, "predicted": e.surface,
                             "p": round(e.p, 3), "answer": said.get(e.frame, "not proposed"),
                             "ball_px": e.position_px, "half": e.side})
    return rows


def finished(split: str) -> list[dict]:
    """Finished labelled rallies of a split."""
    return [r for r in load_rallies(Path("docs/labels") / split / "rallies.json")["rallies"]
            if r["end_frame"] is not None]


def c3_reflection_frames(shot_id: int) -> set[int]:
    """Frames where C3's flight-based test removed a reflection peak."""
    path = events_dir() / "flights" / shot_name(shot_id, ".json")
    return {r["frame"] for r in json.loads(path.read_text()).get("reflections", [])} if path.exists() else set()


def reflection_guesses(split: str, proposals: dict, answers: dict, queue: list[int]) -> list[dict]:
    """Every proposal the reviewer answered "not a contact" in the split's reviewed rallies, with the mirror test."""
    rows = []
    for rally in finished(split):
        shot = rally["shot_id"]
        frames, cameras = load_cameras(shot)
        peaks = read_candidates(derived_dir() / "ball" / "wasb_tennis" / shot_name(shot, ".csv"))
        c3 = c3_reflection_frames(shot)
        for c in proposals["pool"][str(shot)]["contacts"]:
            a = answers[f"rally:{shot}"]["contacts"].get(str(c["id"]))
            if not a or a["verdict"] != "not_contact":
                continue
            camera = camera_at(c["frame"], frames, cameras)
            found = mirror_match(camera, tuple(c["ball_px"]), peaks.get(c["frame"], [])) if camera else None
            rows.append({"split": split, "shot_id": shot, "queue_position": queue.index(shot) + 1,
                         "frame": c["frame"], "proposed": c["type"], "ball_px": c["ball_px"],
                         "on_reflection": found is not None, "mirror": found,
                         "c3_removed_a_reflection_within_3_frames": any(abs(f - c["frame"]) <= 3 for f in c3)})
    return rows


def in_out_rows(split: str, logs: list[RallyLog]) -> list[dict]:
    """Per labelled floor bounce with in or out: its court point (labelled pixel through the homography), its
    distance to the nearest back wall, and the leaning of the nearest logged floor call."""
    rows = []
    for rally in finished(split):
        court = load_court_samples(rally["shot_id"])
        events = [e for e in contacts_in_span(logs, rally["start_frame"], rally["end_frame"])
                  if e.surface == "floor" and e.call("in_out")]
        for c in rally["contacts"]:
            if c["type"] != "floor" or c.get("in_out") not in ("in", "out") or c.get("x") is None:
                continue
            H = nearest_sample(c["frame"], *court)
            if H is None:
                continue
            x, y = apply_homography(H, (c["x"], c["y"]))
            near = [e for e in events if abs(e.frame - c["frame"]) <= 3]
            call = min(near, key=lambda e: abs(e.frame - c["frame"])).call("in_out") if near else None
            rows.append({"split": split, "shot_id": rally["shot_id"], "frame": c["frame"], "label": c["in_out"],
                         "court_m": [round(x, 2), round(y, 2)],
                         "inside_court": bool(0 <= x <= 10 and 0 <= y <= 20),
                         "back_wall_distance_m": round(min(abs(y), abs(20 - y)), 2),
                         "leaning": None if call is None else ("in" if call.p >= 0.5 else "out")})
    return rows


def strip(examples: list[dict], title: str, path: Path) -> None:
    """Crops at frames -2, 0, +2 around each example's ball pixel, one row per example, captioned."""
    tiles = []
    for ex in examples[:STRIP_EXAMPLES]:
        for offset in (-2, 0, 2):
            frame = read_frame(VIDEO, ex["frame"] + offset)
            tile = crop(frame, ex["ball_px"], TILE_PX)
            if offset == 0:
                cv2.circle(tile, (TILE_PX // 2, TILE_PX // 2), 14, (0, 255, 255), 1)
            caption(tile, f"{ex['shot_id']}:{ex['frame'] + offset}", scale=0.45)
            tiles.append(tile)
    image = montage(tiles, 3)
    header = np.full((28, image.shape[1], 3), 255, np.uint8)
    cv2.putText(header, title[:70], (6, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1, cv2.LINE_AA)
    path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(path), np.vstack([header, image]), [cv2.IMWRITE_JPEG_QUALITY, 85])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rallies", type=Path, default=Path("docs/outputs/v1_0/rallies"))
    args = parser.parse_args()
    logs = [RallyLog.from_json(p.read_text()) for p in sorted(args.rallies.glob("shot_*.json"))]
    proposals = json.loads(Path("data/review/proposals.json").read_text())
    answers = json.loads(Path("data/review/answers.json").read_text())["answers"]
    plan = json.loads(Path("data/review/plan.json").read_text())
    queue = [s["shot_id"] for s in plan["part2_order"] if f"rally:{s['shot_id']}" in answers]
    result = {"queue": queue}
    for split in ("dev", "eval"):
        result[split] = {"bounce_errors": bounce_errors(split),
                         "false_bounces_asserted": false_positives(split, logs, proposals, answers, 0.5),
                         "false_bounces_all": false_positives(split, logs, proposals, answers, 0.0),
                         "not_a_contact": reflection_guesses(split, proposals, answers, queue),
                         "in_out": in_out_rows(split, logs),
                         "predictions_matching_added": predictions_matching_added(split, logs, proposals, answers)}
    result["contact_model_flips_dev"] = contact_model_flips()
    Path("docs/results/error_analysis.json").write_text(json.dumps(result, indent=1) + "\n")
    summary(result)
    crop_strips(result["eval"])


def summary(result: dict) -> None:
    """Print the counts the narrative uses."""
    for split in ("dev", "eval"):
        r = result[split]
        print(f"== {split}")
        print("bounce failures:", Counter((e["failure"], e["half"]) for e in r["bounce_errors"]).most_common())
        print("false bounces (asserted):", Counter(e["answer"] for e in r["false_bounces_asserted"]).most_common())
        print("false bounces (all):", Counter(e["answer"] for e in r["false_bounces_all"]).most_common())
        x = r["not_a_contact"]
        print("not a contact:", len(x), "on a reflection:", sum(e["on_reflection"] for e in x),
              "c3 near:", sum(e["c3_removed_a_reflection_within_3_frames"] for e in x))
        print("  per rally:", Counter((e["queue_position"], e["shot_id"]) for e in x if e["on_reflection"]).most_common())
        print("  per rally all X:", Counter((e["queue_position"], e["shot_id"]) for e in x).most_common())
        io = r["in_out"]
        print("in/out:", Counter((e["label"], e["inside_court"], e["back_wall_distance_m"] < BACK_WALL_NEAR_M,
                                  e["leaning"]) for e in io).most_common())
        added = [e for e in r["bounce_errors"] if e["source"] == "added"]
        print("added bounces lost:", Counter((e["failure"], e["half"]) for e in added).most_common())
        moved = Counter((e["predicted"], e["label_type"], e["answer_to_proposal"])
                        for e in r["predictions_matching_added"])
        print("predictions matching an added bounce:", moved.most_common())
    flips = result["contact_model_flips_dev"]
    print("contact model (dev):", {k: v for k, v in flips.items() if k != "rows"})


def crop_strips(r: dict) -> None:
    """One strip per main eval failure type of the first labels (session E's; the stage "asserted", added in
    session F, is left out so they stay E's), and one of the main way the bounces added on the second look
    were lost, cropped at the labelled ball (they often have no candidate)."""
    figures = Path("docs/figures")
    by_failure = {}
    for e in r["bounce_errors"]:
        if e["ball_px"] and e["source"] != "added" and e["failure"] != "lost at asserted":
            by_failure.setdefault(e["failure"], []).append(e)
    for name, rows in sorted(by_failure.items(), key=lambda kv: -len(kv[1]))[:3]:
        strip(rows, f"eval bounces lost: {name} ({len(rows)})", figures / f"errors_{slug(name)}.jpg")
    added = {}
    for e in r["bounce_errors"]:
        if e["source"] == "added" and e["label_px"]:
            added.setdefault(e["failure"], []).append(dict(e, ball_px=e["label_px"]))
    name, rows = max(added.items(), key=lambda kv: len(kv[1]))
    strip(rows, f"eval bounces the pipeline missed: {LOST_AT_NAMES.get(name, name)} ({len(rows)})",
          figures / f"errors_added_{slug(name)}.jpg")
    reflections = [e for e in r["not_a_contact"] if e["on_reflection"]]
    if reflections:
        strip(reflections, f"eval guesses on a reflection ({len(reflections)})", figures / "errors_reflection.jpg")
    outs = [dict(e, ball_px=None) for e in r["in_out"] if e["label"] == "out" and e["inside_court"]]
    labelled = {(rr["shot_id"], c["frame"]): (c["x"], c["y"]) for rr in finished("eval") for c in rr["contacts"]}
    outs = [dict(e, ball_px=labelled[(e["shot_id"], e["frame"])]) for e in outs]
    if outs:
        strip(outs, f"eval floor bounces labelled out, inside the lines ({len(outs)})",
              figures / "errors_out_inside_lines.jpg")


def slug(text: str) -> str:
    """A file-name slug."""
    return "".join(ch if ch.isalnum() else "_" for ch in text.lower()).strip("_")[:40]


if __name__ == "__main__":
    main()
