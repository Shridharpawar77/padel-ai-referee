# Label file formats

Every hand label in this repo lives in one of the JSON files below.
`src/padel/io/labels.py` loads, validates and saves each of them; the
labelling tools (`scripts/label_*.py`) only write through it, and every save
is atomic (write a temporary file, then rename it).

## Conventions shared by every file

- **Frames** are 0-based indices into `data/raw/MO6ZyevAtdU.mp4` at its native
  30000/1001 fps. `end_frame` is always exclusive.
- **Pixels** are in the original 1920×1080 frame, origin at the top-left,
  x to the right, y down. Stored to 0.1 px.
- **Splits** follow `configs/splits.yaml`: 2-minute blocks of source time,
  dev first. A label's split is computed from its own frames, never chosen.
  A span that crosses a block edge is `straddle` and is used for nothing.
- **Unclear beats a guess.** Most fields have an `unclear` value. Use it.
- **`meta`** opens every file: at least `video` and `updated_utc`, plus the
  tool that wrote it.

## `labels/shots_rotterdam.json`: shot classes and cut errors

One entry per labelled shot of `data/derived/shots.json`. Unlabelled shots
are absent. The shot's frames are copied in, so the file still means the
same thing if `shots.json` is ever regenerated with different ids; the
`shots_sha256` in `meta` tells you whether it was.

| Field | Type | Meaning |
| --- | --- | --- |
| `shot_id` | int | id in `shots.json` |
| `start_frame`, `end_frame` | int | the shot's span (end exclusive) |
| `split` | `dev`, `eval`, `straddle` | from the span |
| `class` | `live`, `replay`, `closeup`, `graphic`, `other` | see GUIDE.md |
| `missed_cuts` | int ≥ 0 | real cuts inside this shot that the detector missed |
| `false_cut` | bool | the cut at this shot's start is not a real cut |
| `prelabel` | string or null | the pre-label shown while labelling, kept to measure anchoring |

```json
{
  "meta": {"video": "data/raw/MO6ZyevAtdU.mp4", "shots_file": "data/derived/shots.json",
           "shots_sha256": "3f1c...", "tool": "scripts/label_shots.py",
           "updated_utc": "2026-12-02T08:10:00Z"},
  "shots": [
    {"shot_id": 7, "start_frame": 453, "end_frame": 1037, "split": "dev",
     "class": "live", "missed_cuts": 0, "false_cut": false, "prelabel": "live"}
  ]
}
```

Boundary scoring (`scripts/score_shots.py`) reads `false_cut` and
`missed_cuts`. A cut is attributed to the split of the frame it sits on (a
shot's `start_frame`); missed cuts to the split of the shot's start frame.

## `labels/dev/ball_bakeoff.json` and `labels/eval/ball_*.json`: ball positions

Blind clicks of the ball centre on chosen frames (`scripts/label_ball.py`
never shows a model's guess). Stretches come from
`data/derived/bakeoff_stretches.json`.

| Field | Type | Meaning |
| --- | --- | --- |
| `stretches[]` | list | the stretches in use: `stretch_id`, `shot_id`, `start_frame`, `end_frame`, `label_frames` |
| `rejected_stretches[]` | list | `stretch_id`, `reason`: stretches thrown out as not live play |
| `frames[].frame` | int | source frame |
| `frames[].stretch_id` | string | which stretch it belongs to (ids from `bakeoff_stretches.json`, e.g. `s1`) |
| `frames[].status` | `visible`, `not_visible`, `unsure` | see GUIDE.md |
| `frames[].x`, `frames[].y` | float | ball centre in px; only when `visible` |

```json
{
  "meta": {"video": "data/raw/MO6ZyevAtdU.mp4", "stretches_file": "data/derived/bakeoff_stretches.json",
           "tool": "scripts/label_ball.py", "updated_utc": "2026-12-02T08:40:00Z"},
  "stretches": [
    {"stretch_id": "s1", "shot_id": 7, "start_frame": 483, "end_frame": 603,
     "label_frames": [483, 486, 489]}
  ],
  "rejected_stretches": [{"stretch_id": "s3", "reason": "not live play"}],
  "frames": [
    {"frame": 483, "stretch_id": "s1", "status": "visible", "x": 812.5, "y": 403.0},
    {"frame": 486, "stretch_id": "s1", "status": "not_visible"},
    {"frame": 489, "stretch_id": "s1", "status": "unsure"}
  ]
}
```

Every frame must sit in the file's split (`dev` for `labels/dev/`).
Scoring skips `unsure` frames.

## `labels/{dev,eval}/rallies.json`: rallies, contacts, serves, outcomes

Written by `scripts/label_rally.py`. A rally goes in the file of its split;
a rally whose span crosses a block edge goes in
`labels/straddle/rallies.json` and is used for nothing.

| Field | Type | Meaning |
| --- | --- | --- |
| `rally_id` | string | `r` + start frame, zero-padded: `r000650` |
| `shot_id` | int | the shot it is in |
| `start_frame` | int | the serve hit, or the first live frame if `starts_mid_rally` |
| `end_frame` | int or null | one past the contact that ends the point; null while the rally is still being labelled |
| `starts_mid_rally` | bool | the shot begins after the serve |
| `cut_before_end` | bool | the shot cuts away before the point ends |
| `split` | `dev`, `eval`, `straddle` | from `start_frame` and `end_frame` |
| `contacts[]` | list | every ball contact in `[start_frame, end_frame)`, in frame order |
| `serve` | object or null | when the serve is visible |
| `point_won_by` | `near`, `far`, `unclear`, null | null while unfinished |
| `end_reason` | see below, or null | null while unfinished |

**A contact:**

| Field | Type | Meaning |
| --- | --- | --- |
| `frame` | int | frame nearest the contact (the earlier one on a tie) |
| `type` | `floor`, `glass`, `mesh`, `net`, `racket`, `player`, `other` | what the ball touched |
| `x`, `y` | float or null | ball centre at contact in px; null if the contact is certain but hidden |
| `side` | `near`, `far`, null | the court half; null for `net` |
| `in_out` | `in`, `out`, `unclear` | floor contacts only: inside the 10 m × 20 m court |
| `player_slot` | `near_left`, `near_right`, `far_left`, `far_right`, `unclear` | racket and player contacts only |

**The serve** (`hit_frame` also appears in `contacts` as a `racket` contact):

| Field | Type | Meaning |
| --- | --- | --- |
| `hit_frame` | int | the serve hit; equals the rally's `start_frame` |
| `x`, `y` | float | ball at the hit, px |
| `server_slot` | slot | who serves |
| `checks.below_waist` | `yes`, `no`, `unclear` | ball struck at or below the server's waist |
| `checks.bounce_behind_line` | `yes`, `no`, `unclear` | one floor bounce behind the service line before the hit |
| `checks.server_behind_line` | `yes`, `no`, `unclear` | server's feet behind the service line at the hit |
| `checks.lands_in_box` | `yes`, `no`, `unclear` | first bounce inside the diagonal service box |

**End reasons:**

| `end_reason` | What happened | Point to |
| --- | --- | --- |
| `double_bounce` | the ball bounced twice on one side | the other side |
| `wall_first` | after a hit, the first contact on the other side was a wall, mesh or anything but the floor | the receivers |
| `net` | the ball hit the net and stayed on the hitter's side | the receivers |
| `mesh_dead` | after a legal bounce the ball touched the metal mesh (dead under the brief's rule) | the hitter |
| `out_of_court` | after a legal bounce the ball left the court and was not returned | the hitter |
| `player_hit` | the ball hit a player's body | the other side |
| `double_fault` | the server's second fault | the receivers |
| `other` | anything else (touching the net, a let that ends the clip...) | as labelled |
| `unclear` | cannot tell, for example a cut before the end | as labelled |

```json
{
  "meta": {"video": "data/raw/MO6ZyevAtdU.mp4", "tool": "scripts/label_rally.py",
           "updated_utc": "2026-12-02T14:00:00Z"},
  "rallies": [
    {"rally_id": "r004012", "shot_id": 31, "start_frame": 4012, "end_frame": 4166,
     "starts_mid_rally": false, "cut_before_end": false, "split": "eval",
     "contacts": [
       {"frame": 4012, "type": "racket", "x": 902.1, "y": 655.0, "side": "near", "player_slot": "near_right"},
       {"frame": 4031, "type": "floor", "x": 830.4, "y": 351.2, "side": "far", "in_out": "in"},
       {"frame": 4040, "type": "racket", "x": 760.0, "y": 300.5, "side": "far", "player_slot": "far_left"},
       {"frame": 4088, "type": "floor", "x": 1105.3, "y": 702.9, "side": "near", "in_out": "in"},
       {"frame": 4101, "type": "glass", "x": 1500.2, "y": 820.0, "side": "near"},
       {"frame": 4165, "type": "floor", "x": 990.0, "y": 610.4, "side": "near", "in_out": "in"}
     ],
     "serve": {"hit_frame": 4012, "x": 902.1, "y": 655.0, "server_slot": "near_right",
               "checks": {"below_waist": "yes", "bounce_behind_line": "yes",
                          "server_behind_line": "yes", "lands_in_box": "yes"}},
     "point_won_by": "far", "end_reason": "double_bounce"}
  ]
}
```

## `labels/{dev,eval}/court_points.json`: clicked court landmarks

Written by `scripts/label_court.py`. Session A reads the dev file as its
homography fallback, so this format is fixed. Landmark names are the keys of
`landmarks` in `configs/court.yaml`; a landmark that is not visible is left
out, not set to null.

- `labels/dev/court_points.json`: reference clicks for fitting H.
- `labels/eval/court_points.json`: clicks used only to measure homography error.

```json
{
  "meta": {"video": "data/raw/MO6ZyevAtdU.mp4", "tool": "scripts/label_court.py",
           "purpose": "ref", "updated_utc": "2026-12-02T09:00:00Z"},
  "frames": [
    {"frame": 1200, "points": {"near_left_corner": [402.5, 1001.0], "net_post_left": [611.0, 520.5]}}
  ]
}
```

Every frame must sit in the file's split.

## Written by the review page (session C2, from 3 Dec 2026)

`scripts/review_server.py` writes the same files in the same formats, from
the browser review of the pipeline's proposals (`review/`). Differences:

- **`meta.model_assisted: true`**, with `meta.proposals_commit` (the code
  commit that made the proposals) and `meta.plan_seed`. The reviewer
  confirmed or corrected proposals instead of labelling from scratch; see
  LIMITATIONS.md for what that means for the scores.
- **`contacts[].source`**: `"added"` for a contact the reviewer added as a
  miss, `"serve"` for a serve hit with no confirmed racket contact nearby
  (added so the serve hit appears in `contacts`, as above). Absent for
  confirmed proposals.
- **`end_reason`** is answered with one key per rally (1-8 or `u`), as in
  the table above.
- Contact positions (`x`, `y`) of confirmed proposals are the pipeline's
  ball position; added misses are clicked.

### `labels/eval/ball_review.json`: the ball track checked on random eval frames

Written only by the review page (Part 3). Never read by any training,
tuning or calibration code.

| Field | Type | Meaning |
| --- | --- | --- |
| `frames[].frame` | int | source frame (eval split) |
| `frames[].shot_id` | int | its shot |
| `frames[].tracked_px` | [x, y] or null | the tracked ball position shown to the reviewer |
| `frames[].answer` | `on_ball`, `not_on_ball`, `elsewhere`, `no_ball` | the ring is on the ball; it is not; the ball is visible elsewhere (clicked); no ball visible |
| `frames[].x`, `frames[].y` | float | the clicked ball, only for `elsewhere` |
