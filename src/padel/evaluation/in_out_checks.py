"""In/out where the labels can check it (session F).

The reviewer's in/out answer on a floor bounce means "in front of the service
line" (in) or "behind it" (out), not "inside the court's lines". In padel
that is the rule for a serve's bounce only: inside the court's lines a rally
bounce is always in. So the pipeline's in/out on rally bounces is never
scored against those answers. What the labels can check:

- serve_bounce_agreement: a serve's in/out is its "lands in box" check,
  answered in the serve step and scored with the serve checks. Where the
  serve's bounce also has an in/out answer, how often "in" agrees with
  "lands in box: yes". The in/out answer cannot show a serve that lands in
  the wrong box across the centre line (rare).
- service_line_rows: whether each labelled bounce's position, through the
  homography, lies on the side of the service line its answer says: a check
  of the court fit and of the clicks, not of the pipeline.
- play_continued: a labelled floor bounce followed by another labelled
  contact in the rally was in, whatever the answer says (a ball that
  bounces outside the court's lines ends the point). The truth here comes
  from the rally's structure, not from the in/out answer.

And one check that needs no labels: out_calls_followed_by_play counts the
pipeline's "out" leanings on floor bounces followed by another contact the
system asserts in the same rally log; those are almost always wrong.

Units: frames; court metres (x across, y along, net at y = 10).
"""

from __future__ import annotations

from padel.evaluation.events import UNSURE_TYPE
from padel.events.in_out import FAR_SERVICE_Y_M, NEAR_SERVICE_Y_M, apply_homography
from padel.io.derived import nearest_sample

# A serve may clip the net before it bounces (a let if it lands in the box);
# "other" is a contact the reviewer could not tell. Anything else before the
# floor (glass, mesh, a hit) means the serve's first contact was not the floor.
SERVE_BOUNCE_SKIPS = ("net", UNSURE_TYPE)


def serve_bounce(rally: dict) -> dict | None:
    """The serve's bounce: the first labelled contact after the serve hit (net and "other" skipped), if it is a
    floor contact; None when the rally has no labelled serve or the first contact is not the floor."""
    serve = rally.get("serve")
    if serve is None:
        return None
    for c in sorted(rally["contacts"], key=lambda c: c["frame"]):
        if c["frame"] <= serve["hit_frame"] or c["type"] in SERVE_BOUNCE_SKIPS:
            continue
        return c if c["type"] == "floor" else None
    return None


def serve_bounce_agreement(rallies: list[dict]) -> dict:
    """Over labelled serves answered "lands in box" yes or no whose bounce is labelled in or out: how often
    in/out "in" agrees with "lands in box: yes". Each row names the shot and the bounce frame."""
    rows = []
    for rally in rallies:
        bounce = serve_bounce(rally)
        box = rally["serve"]["checks"]["lands_in_box"] if rally.get("serve") else None
        if bounce is None or bounce.get("in_out") not in ("in", "out") or box not in ("yes", "no"):
            continue
        rows.append({"shot_id": rally["shot_id"], "frame": bounce["frame"], "in_out": bounce["in_out"],
                     "lands_in_box": box, "agree": (bounce["in_out"] == "in") == (box == "yes")})
    return {"serves_labelled": sum(r.get("serve") is not None for r in rallies), "compared": len(rows),
            "agree": sum(r["agree"] for r in rows), "rows": rows}


def behind_service_line(y_m: float) -> bool:
    """Is a court point behind a service line, towards its back wall? (FIP: service lines 6.95 m from the net.)"""
    return y_m < NEAR_SERVICE_Y_M or y_m > FAR_SERVICE_Y_M


def service_line_rows(rallies: list[dict], court_of) -> list[dict]:
    """Per labelled floor bounce answered in or out, with a pixel and a court fit within 30 frames: its court
    point (labelled pixel through the nearest homography) and whether the answer agrees with the side of the
    service line it lands on (out = behind). court_of(shot_id) gives (frames, homographies)."""
    rows = []
    for rally in rallies:
        court = court_of(rally["shot_id"])
        for c in rally["contacts"]:
            if c["type"] != "floor" or c.get("in_out") not in ("in", "out") or c.get("x") is None:
                continue
            H = nearest_sample(c["frame"], *court)
            if H is None:
                continue
            x, y = apply_homography(H, (c["x"], c["y"]))
            rows.append({"shot_id": rally["shot_id"], "frame": c["frame"], "label": c["in_out"],
                         "source": c.get("source", "proposal"), "court_m": [round(x, 2), round(y, 2)],
                         "behind_service_line": behind_service_line(y),
                         "agree": behind_service_line(y) == (c["in_out"] == "out")})
    return rows


def play_continued(rally: dict, label: dict) -> bool:
    """Does a sure labelled contact (not "other") follow this one in the rally? Then the point went on."""
    return any(c["frame"] > label["frame"] and c["type"] != UNSURE_TYPE for c in rally["contacts"])


def out_calls_followed_by_play(logs: list, min_p: float) -> dict:
    """Label-free. Over the floor contacts in the logs with an in/out call: how many lean out (p of "in" under
    0.5), how many of those are followed by a contact the system asserts (P(real) >= min_p) in the same log,
    and how many were called out at the threshold. Counted over every logged floor candidate and over the
    asserted floor contacts alone; each followed row names the shot and frame."""
    out = {}
    for name, floor_min_p in (("every_floor_candidate", 0.0), ("asserted_floor_contacts", min_p)):
        rows, calls = [], 0
        for log in logs:
            contacts = log.contacts()
            for e in contacts:
                call = e.call("in_out")
                if e.surface != "floor" or call is None or e.p < floor_min_p:
                    continue
                calls += 1
                if call.p < 0.5:
                    followed = any(o.frame > e.frame and o.p >= min_p for o in contacts)
                    rows.append({"shot_id": log.shot_id, "frame": e.frame, "followed_by_play": followed,
                                 "called_out": call.decision == "out"})
        out[name] = {"in_out_calls": calls, "leaning_out": len(rows),
                     "leaning_out_followed_by_play": sum(r["followed_by_play"] for r in rows),
                     "called_out": sum(r["called_out"] for r in rows),
                     "called_out_followed_by_play": sum(r["called_out"] and r["followed_by_play"] for r in rows),
                     "rows": [r for r in rows if r["followed_by_play"]]}
    return out
