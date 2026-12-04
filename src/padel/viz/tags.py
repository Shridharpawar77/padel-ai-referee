"""Which event rows get a tag on the page and the video (session H3): typed contacts, one per burst.

Display only. Each row of a clip's events.json gets a "tag" field:
- "shown": its line shows in the event panel and the event list;
- "untyped": a contact the pipeline could not type (surface "other", and
  since session I a body contact, which the log also marks kind "other"), hidden;
- "merged": a typed contact within BURST_FRAMES of another of the same family
  (a ball high at the far fence logs "mesh, mesh, mesh, glass"), hidden
  behind the burst's most probable contact.
Rows that are not contacts (serve, point, rally start) keep their tags, and
so do their calls. The scores count every contact, as before; nothing here
changes a pipeline output. TAGS = "all" tags every row, as before session H3.
"""

from __future__ import annotations

TAGS = "typed"          # "all": every contact's tag, "other" included
BURST_FRAMES = 5        # same-family contacts this close (frames) are one burst, one tag
# The contact surfaces the rally log types, by family: a burst is a run of one family. Session I left out the body
# contacts ("player"; session H3 showed them): all six in the demo clips carry the log's kind "other", and the
# rally log has racket hits after every one in the same rally, though a ball hitting a player ends the point.
FAMILY = {"floor": "bounce", "glass": "wall", "mesh": "wall", "net": "net", "racket": "hit"}


def contact_family(row: dict) -> str | None:
    """A contact row's family (bounce, wall, net, hit, player), or None for an untyped contact or a non-contact."""
    return FAMILY.get(row.get("surface")) if row["event"] == "contact" else None


def bursts(rows: list[dict]) -> list[list[int]]:
    """Indices of typed contact rows grouped into bursts: same family, each within BURST_FRAMES of the one
    before it in the burst. Rows are in frame order."""
    groups, last_of_family = [], {}
    for i, row in enumerate(rows):
        family = contact_family(row)
        if family is None:
            continue
        group = last_of_family.get(family)
        if group is not None and row["frame"] - rows[group[-1]]["frame"] <= BURST_FRAMES:
            group.append(i)
        else:
            group = [i]
            groups.append(group)
            last_of_family[family] = group
    return groups


def tag_states(rows: list[dict]) -> list[str]:
    """Per row: "shown", "untyped" or "merged" (see the module docstring)."""
    states = ["shown"] * len(rows)
    for i, row in enumerate(rows):
        if row["event"] == "contact" and contact_family(row) is None:
            states[i] = "untyped"
    for group in bursts(rows):
        best = max(group, key=lambda i: rows[i].get("event_p") or 0.0)
        for i in group:
            if i != best:
                states[i] = "merged"
    return states


def mark_tags(rows: list[dict]) -> dict:
    """Write each row's "tag" in place; returns the counts the page's line under the event list uses
    (tags shown, untyped contacts hidden, contacts merged into a burst's tag)."""
    states = tag_states(rows) if TAGS == "typed" else ["shown"] * len(rows)
    for row, state in zip(rows, states):
        row["tag"] = state
    badged = [s for row, s in zip(rows, states) if row.get("badge")]
    return {"mode": TAGS, "shown": badged.count("shown"), "untyped_hidden": badged.count("untyped"),
            "merged": badged.count("merged")}
