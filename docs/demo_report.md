# Demo report, session D (demo video and live page)

Wednesday 2 Dec 2026, from 12:05 (UTC+4). Branch `demo-d`, worktree
`~/Computer_vision_test-D`. Plan: `~/padel-overnight/overnight-D.md`.

The demo shows what the pipeline outputs. **It makes no accuracy claims.**
Every call is "abstained" until Thursday's calibration; the page and the
video show each call's leaning (its `p`), marked uncalibrated.

## Status

| # | Item | Status | Main outputs |
| --- | --- | --- | --- |
| 1 | Choose the demo clips | done | `demo/data/clips.json`, `src/padel/viz/clips.py` |
| 2 | Clips and overlay data | done (first version, from C2's outputs) | `scripts/build_demo.py`, `src/padel/viz/{media,overlay_data,events_data,inputs}.py`, `demo/data/shot_*/`, `demo/media/shot_*.mp4` (not committed) |
| 3 | The live page on real data | done; JS run in node on the real data, **not yet opened in a real browser** (Chrome needs an approval nobody could give) | `demo/index.html`, `demo/app.js`, `demo/style.css`, `demo/README.md`, `tests/test_demo_page.py`, `tests/js/demo_page.js` |
| 4 | The demo video | not started | |
| 5 | Refresh when C3 finishes | not started | |
| 6 | Report and finish | not started | |

## 1. The demo clips

**Rule** (`src/padel/viz/clips.py`, also in `demo/data/clips.json` meta):
dev live shots (pre-label live, or `p_live` ≥ 0.3, session A's rule), with a
court fit whose visual verdict in `data/derived/court/summary.csv` starts
with "ok", at least 6 s long, not straddling a dev/eval block edge. The 3
longest are the clips; the next 3 are spares. The rule reads only the shot
list, the pre-labels and the court verdicts: never the ball track, the
contacts or the calls.

22 shots pass the rule.

| Role | Shot | Source frames (end exclusive) | Length |
| --- | --- | --- | --- |
| Rally 1 | 32 | 9159–10012 | 28.5 s |
| Rally 2 | 80 | 24402–25085 | 22.8 s |
| Rally 3 | 30 | 8491–9130 | 21.3 s |
| spare | 2 | 453–1037 | 19.5 s |
| spare | 75 | 22840–23417 | 19.3 s |
| spare | 72 | 21790–22312 | 17.4 s |

Note: shots 30, 32 and 80 are also the dev shots C2 looked at by eye while
building the contact rules (docs/day2_report.md). The rule picked them by
length alone, but the reader should know the contact rules were adjusted
while watching these very shots, so they may look better here than on an
unseen shot.

## 2. Clips and overlay data

`scripts/build_demo.py --data ~/Computer_vision_test/data` cuts each clip
and writes its three JSON files. It reads the data folder and never writes
there.

**Cut check** (in `demo/data/clips.json`, `media_check` per clip): ffprobe
gives `r_frame_rate` 30000/1001, start time 0.0, and the expected frame
count (853, 683 and 639). The mean absolute pixel difference between the
clip's first frame and the source frames around the shot's start, scaled
to 720p, is lowest at offset 0:

| Clip | −2 | −1 | **0** | +1 | +2 | Size |
| --- | --- | --- | --- | --- | --- | --- |
| shot 032 | 59.2 | 59.0 | **2.0** | 2.3 | 2.5 | 8.4 MB |
| shot 080 | 14.0 | 14.0 | **2.3** | 2.4 | 2.6 | 7.3 MB |
| shot 030 | 34.3 | 18.8 | **3.2** | 12.2 | 12.5 | 6.7 MB |

(−1 and −2 are across the cut, in the previous shot; 0 and +1 are close
because neighbouring frames of a slow scene look alike.)

**A bug found and fixed while cutting:** the first cut of shot 30 started on
the right frame but with a timestamp of 0.033 s. ffmpeg kept the seek's
leftover fraction of a frame. The page computes the frame as
round(mediaTime × fps), so every overlay on that clip would have been one
frame late. The cutter now rewrites timestamps to exactly k / fps
(`setpts=N/(30000/1001)/TB`, `-fps_mode passthrough`, so nothing is
duplicated or dropped), and the check refuses a clip whose start time is
not 0.

**Formats** (frames count from the clip's first frame; pixels are source
1920×1080 pixels):
- `overlay.json`: `source_start_frame`, `court` (the floor lines of
  configs/court.yaml through the inverse of every ok court sample, every
  10 frames), `walls` (net top and every glass and mesh panel outline
  through C2's camera at every trusted sample), `ball` (`[frame, x, y,
  kind]`, kind detected / interpolated / flight / raw), `players` (name,
  slot, box, foot point in metres; no keypoints), `flights` and `landings`
  (C3, with `--with-c3`).
- `events.json`: `status` (ready or pending), the rally logs as they are
  (source frames, validated with `padel.io.event_log`), and `rows`: one per
  event with the clip frame, the video badge text, each call's text and
  leaning, and the minimap class of floor contacts.
- `scouting.json`: C2's match-wide `scouting.json` with its trust flags,
  plus a `scope` line, or `status: pending`.

## 3. The live page

`demo/` is still static HTML, CSS and plain JavaScript with no CDN and no
build step. It now reads the new per-clip files:
- **On the video:** court lines (nearest court sample within 5 frames),
  the ball with a 10-frame trail (detected points filled; interpolated or
  flight-filled points hollow; raw detections orange), player boxes with
  C2's names (team colour: A dark kit amber, B white kit light blue), and
  optional walls and net (off by default, a checkbox).
- **Badges:** each contact, the serve and the outcome show a badge for
  30 frames (about 1 s), stacked top left, newest first, at most 5, with a
  ring on the contact's pixel position. Examples from the real data:
  "Bounce · abstained (leaning IN 1.00, uncalibrated)", "Hit · team_A_right",
  "Wall · glass", "Serve · abstained (leaning FAULT 0.93, uncalibrated)".
- **Minimap:** players' foot points at the current frame; floor bounces so
  far, green in, red out, grey abstained; C3's fitted landing points as
  white rings.
- **Panels:** the event table (one row per event; every call on its own
  line with its text and leaning; clicking a row seeks to its frame), the
  JSON event log, "Calls pending" when `events.json` is pending, and the
  scouting cards with trust flags and their scope.
- **Controls:** play and pause (also the space bar), 0.5× and 1×, one
  frame back and forward, a scrub bar, a frame counter (clip frame, source
  frame, seconds), and a legend.
- **Size:** the largest file is a clip (8.4 MB); demo/ is about 26 MB with
  the clips.

**Not checked in a real browser.** `tests/js/demo_page.js` runs `app.js`
in node with a fake DOM on the real data: every clip loads, the table has
one row per event, a presented frame at a contact draws its badge, a row
click seeks to the middle of its frame and the `seeked` frame equals it, and
a pending events file shows the banner. It does not check how anything
looks. The OpenCV render (item 4) draws the same data, and its stills are
how I checked the drawing.

## Decisions

- **Clip rule as above.** Length is the only ranking key: it favours whole
  exchanges, and cannot be tuned to flatter the output. Ties go to the
  earlier shot.
- **Clip timestamps are rewritten to exactly k / fps** (see item 2). The
  page's frame number is then exact by construction, not by luck.
- **First version from C2's outputs only; C3's outputs behind `--with-c3`.**
  The brief asks for a first version from C2 now and the final one when C3
  finishes. One switch makes it explicit which version a build is, and the
  build records every input file with its modification time in each JSON's
  `meta.inputs`.
- **Ball track file:** with `--with-c3`, C3's flight-filled track
  (`events/flight_tracks/<model>/`) when it exists for the shot, else C2's
  `events/ball_tracks/<model>/`, else WASB's raw rank-1 peaks at score ≥ 0.5
  (WASB's own heatmap threshold; not tuned), shown as "raw detections".
- **Names on screen** are C2's identities with confidence ≥ 0.8, the same
  bar C2's scouting stage uses, so the boxes and the scouting cards agree.
- **"no leaning" for p = 0.50:** a check the rules could not see (for
  example "serve bounce not seen") has p exactly 0.5. Showing "leaning YES
  0.50" would invent a leaning, so it says "abstained (no leaning, p 0.50,
  uncalibrated)".
- **The rally outcome's leaning** is shown as the rules' stated winner with
  its p as written ("leaning FAR WINS 0.25"). That p is a product of
  contact probabilities, not a two-way probability, so it is not flipped
  when below 0.5.
- **Scouting panel scope:** C2's `scouting.json` is match-wide (all live
  shots, dev and eval), so the panel is the same for every clip and says
  so. It is model output (inference on eval shots is allowed); no labels
  are involved. The brief asks for C2's file, so I did not compute a
  per-clip panel.
- **Badges stack in a corner** instead of sitting beside each contact:
  C2's contacts come as often as every 4 frames, so badges beside the ball
  would pile on top of each other. A ring marks each contact's position.
- **Walls and net are off by default on the page** (a checkbox): with 26
  panel outlines they crowd the picture; they are a camera check more than
  a viewer aid.
- **Removed B's `demo/tools/` (export_clip.py, make_sample.py), the
  synthetic sample and `tests/test_demo_tools.py`.** They wrote the old
  format (source frames, raw candidates), which the page no longer reads;
  `scripts/build_demo.py` replaces them. B's report still mentions them as
  history.
