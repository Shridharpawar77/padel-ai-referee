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
| 4 | The demo video | done (first version, from C2's outputs) | `src/padel/viz/render.py`, `scripts/render_demo_video.py`, `tests/test_viz_render.py`, `demo/media/demo_reel.mp4` and `demo/media/rendered/` (not committed), `demo/qa/` (not committed) |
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

## 4. The demo video

`scripts/render_demo_video.py` draws the page's overlays with OpenCV onto
the 720p clips (source pixels × 2/3), writes one rendered MP4 per clip to
`demo/media/rendered/`, and writes the reel `demo/media/demo_reel.mp4`:
a 1 s title card ("Rally 1 of 3 · shot 032", the source frames, and the
no-accuracy and uncalibrated caveats) before each rendered clip.

On every frame:
- a top strip: "Shot 032 | dev | frame 9249 (clip 90) | pipeline output,
  no accuracy claim | calls uncalibrated";
- court lines, ball and trail, player boxes with names, and badges with a
  ring on each contact (as on the page);
- the minimap on the right edge, beside the right glass; the legend bottom
  right, over the sponsor boards.

**Render speed:** 24.5 to 29.4 fps over the 2,175 frames (two runs; C3 was
running on the same Mac). That counts decoding, drawing and two H.264
encodes (the clip and the reel). About 75 s of footage takes about 80 s.

**Sizes:** reel 21.4 MB (CRF 25), rendered clips 6.2 to 8.2 MB, cut clips
6.7 to 8.4 MB. demo/ in total is about 70 MB, under 100 MB.

**Checked by eye** (stills in `demo/qa/`, 3 per clip, at the first bounce,
the middle and the last racket hit):
- Court lines lie on the painted lines on every still, except shot 30 after
  source frame 9071 (a court-fit error; see the pipeline mistakes below).
- No label leaves the frame. The scorebug and the channel logo stay
  uncovered.
- **Frame sync** (`demo/qa/sync_check*.jpg`): crops of the raw clip at clip
  frames k−1, k and k+1 around the tracked ball of frame k, at 12
  fast-moving detected frames. In 8 of the 9 crops where a ball is visible,
  it sits under the cross at k and is displaced along its path at k−1 and
  k+1, so the overlay is neither early nor late. The ninth (shot 30, clip
  frame 523) is closer at k+1, which is that detection being one frame of
  motion off, not the overlay. The other 3 crops show the track on no ball
  (see below).
- **Fixed after the first look:**
  - team B's light-blue names were unreadable over the white net tape, so
    names now have a dark backing (video and page);
  - the outcome badge "Point · ..." appeared in mid-rally (shot 80, clip
    frame 211), at the frame where C2's rules first decided and were then
    overruled because play went on. It now shows at the rally's last
    frame.

## Pipeline mistakes seen on these clips

Seen by eye on dev shots while checking the overlays. These are examples
for the next pipeline round, not a measurement. Frames are source frames,
with the clip frame in brackets; pixels are source pixels.

| Shot | Frames | What the overlay shows | Likely stage |
| --- | --- | --- | --- |
| 30 | 9071 to the end, 9129 (clip 580–638) | The court homography jumps 86–97 px at 9071–9081 and stays wrong to the end of the shot, though every sample is marked ok (line error 0.0–0.4 px). The drawn far baseline is about 55 px below the painted one (`demo/qa/look_shot_030_0600_lines.jpg`: green = sample at 9051, on the lines; red = sample at 9091, off). **The camera did not move**: C2's report blames a view change here, but the earlier homography still fits the frame. Every metre value after 9071 (foot points, bounce points, camera) is affected. | court fit (session A) |
| 80 | serve: about 24424–24436 (clip 22–34); pipeline: 24563 (clip 161) | The real serve is by the near-right player (team_B_right), underhand, around clip 22–34 (`demo/qa/look_shot_080_serve_strip.jpg`). The pipeline's serve event is 4.5 s later, on a far-side groundstroke by team_A_right, so the rally starts late and the real serve is missed. | serve rule (C2's known issue; C3 item 4) |
| 80 | 24416 (clip 14) | The track sits on the near-right player's raised racket at about (1092, 566). The real ball, held before the serve, is about 80 px lower, near (1056, 683) (`demo/qa/look_shot_080_0014.jpg`). | ball track |
| 32 | 9875–9884 (clip 716–725) | The track sits on two static points by the far-left player (about (1180, 272), then (1121, 147)) while the real ball is mid-court near (1265, 578) heading to team_B_right. The result is a false "Hit · team_A_left" at 9878 (`demo/qa/shot_032_0719.jpg`). | ball track, then contacts |
| 32 | 9736 (clip 577) | A detected track point at (1182, 493), on the net tape, with no ball visible at 9735–9737 (`demo/qa/sync_check.jpg`, 4th row). | ball detection |
| 80 | 24664 (clip 262) | Two or three yellow blobs in a vertical line next to a glass edge, the track on one of them at (1452, 176): probably the ball and its reflection, the problem C3's mirror test targets (`demo/qa/sync_check_2.jpg`, 1st row). | reflections (C3 item 2) |
| 32, 30 | 9262 (clip 103), 9670 (clip 511), 8676 (clip 185) | Floor bounces placed outside the side walls: x = 10.49 m, −0.02 m and −0.27 m. These are the only in/out calls that lean OUT (1.00, 0.71, 1.00). A floor bounce cannot land outside the enclosure, so these are probably side-wall contacts typed floor. | contact type |
| all | everywhere | Contacts are dense: 41, 48 and 27 rows in 28, 23 and 21 s, a third of them "other". On screen that is a badge almost every second. | contact candidates |
| all | the in/out calls | Of the 24 in/out calls on the three clips, 20 lean IN at 1.00 and 1 at 0.85; the 3 OUT ones are above. Every one abstains: the event's p of 0.5 (no learned contact step yet) caps the confidence. That is by design until calibration. | calls (expected) |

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
