# Demo page

A static page: pick a match or a rally, watch it with the pipeline's overlay
(court lines, ball trail, player boxes with names), follow its events in the
live feed beside the video (session Q: each appears when the video reaches
it; click one to jump there), see a match's results on top (a scoreboard per
team with "Called", "Likely" and "Can't tell" kept apart, and a strip of every
rally), read who won each rally (session T: the point card says who won
first, "Far team won the point", then "Likely · Double bounce, near side"; its
ⓘ names the contacts the reading rests on and gives its number in plain
words), read the serve card (session T: what was seen first, "Serve detected ·
0:02 · Near team, left", then "Good or fault: ..."), and open the players'
cards with their trust flags (session T: behind one row, "Players: how each
one played", closed until clicked). Plain HTML, CSS and
JavaScript: no build step, no CDN, no framework.

**Everything shown is precomputed output of the frozen pipeline (commit
`e89f7c5`).** The clips are chosen by a fixed rule per split: three eval
shots ("eval: never tuned on", listed first) and three dev shots. Calls
carry confidences calibrated on dev rallies and abstain under 0.90, which
on these clips is every call; the badge shows the logged confidence and the
leaning ("abstained 0.42, leans IN"); the page says it short ("Likely in",
its number in the feed message's tooltip; "Called only at 0.90 or above").
A called answer keeps its number ("In · 0.94"). The eval scores are in the README's
results and `docs/results/eval.md`; the page's footer links to them.

Sample matches (session Q): `matches/index.json` names each, and
`matches/<id>/` holds an app run's files copied unchanged (`data/clips.json`,
`data/<clip>/*.json`, `event_log.json` with every rally the run logged, and
`media/<clip>.mp4`, gitignored); `src/scripts/export_site.py` copies them.

## Build and run it locally

From the repo root (the data folder defaults to this repo's `data/`):

```
~/.venvs/padel-cv/bin/python src/scripts/build_demo.py              # C2's outputs only
~/.venvs/padel-cv/bin/python src/scripts/build_demo.py --with-c3    # plus C3's 3D flights
cd demo && ~/.venvs/padel-cv/bin/python -m http.server 8000
```

Then open http://localhost:8000 in Chrome. Opening `index.html` as a file
does not work: browsers block `fetch` from `file://`.

`build_demo.py` chooses the clips by a fixed rule (`src/padel/viz/clips.py`),
cuts them to `src/demo/media/` (720p H.264, gitignored: video is never
committed) and checks each cut, then writes the JSON files below.

## Data

`data/clips.json`: `meta` (the choice rule, the chosen shots and spares,
the input files and their modification times) and `clips`:

| Field | Meaning |
| --- | --- |
| `id` | folder under `data/` with this clip's three JSON files (`shot_032`) |
| `video` | path under `src/demo/` (`media/` is gitignored) |
| `fps`, `fps_fraction` | the clip's frame rate (30000/1001) |
| `width`, `height` | pixel size the overlay coordinates are in (source: 1920 x 1080) |
| `video_width`, `video_height` | the clip's own size (1280 x 720) |
| `source_start_frame` | source frame of the clip's first frame |
| `n_frames` | frames in the clip |
| `media_check` | ffprobe facts and the first-frame pixel comparison |

Per clip, in `data/<id>/`. **Frames count from the clip's first frame**
(clip frame k is source frame `source_start_frame + k`), except inside the
rally logs, which keep the pipeline's source frames. Pixels are source
pixels (1920 x 1080); the canvas is drawn at that size and scaled by CSS.

- `overlay.json`: `court` (floor lines per ok court sample, every 10
  frames: `[x1, y1, x2, y2]` in the order of `court_line_names`), `walls`
  (net top polyline and every glass and mesh panel outline, per trusted
  camera sample), `ball` (`[frame, x, y, kind]`, kind `detected`,
  `interpolated`, `flight` or `raw`), `players` (`{frame, players: [{name,
  slot, box, foot_m, minimap}]}`), `minimap_counts`, `flights` (`{first,
  last, points_px, points_m}`: `points_m` is the fitted 3D path, one point
  per frame, for the side view) and `landings` (`{frame, court_m, px}`), both empty
  unless built with `--with-c3`.
  - A player's `minimap` is `shown`, or why the minimap leaves it out:
    `court_not_ok` (the frame's nearest court sample is flagged not ok),
    `no_foot_point`, or `third_on_half` (a half held more than 2 players, so
    the ones whose slot belongs to the other half were hidden).
    `minimap_counts` says how often each happened in the clip.
  - `side_view_v2` (session K3, written by `src/scripts/v2_page_block.py`; display only, not scored): session I's
    whole-rally fit for the side view and the 3D view's "Flights" switch. `flights` (`{first, last, points_m,
    failed, rms_px, drawn}`: drawn when `failed` is empty, an RMS over `rms_bound_px` failing "off the
    detections"), `turns` (`{frame, source, point_m, drawn}`: knots the fit found itself), `fill` (checked
    flights and inferred arcs cut to the frames the fit has no flight, `dashed` for an arc), `finished`,
    `source` (the fit file) and `counts` (the QA numbers, `checked` and `v2`, the page's caption reads).
  - `rebuild` (session L, written by `src/scripts/v2_rebuild_block.py` from `src/scripts/v2_rebuild.py`'s runs; display
    only, not scored): the whole rally rebuilt, for the third choice of the "Flights" switch and the "Ball path on
    the video" switch. From clip frame `first`, one entry per frame: `points_m` (`[x, y, z]` or null), `px` (its
    projection, source pixels, or null) and `solid` (1 where detections support the path, 0 where physics and the
    anchors filled it in); `hits` (`{frame, slot, inferred, source, anchor_m, point_m, miss_m}`), `shots` (`{frame,
    speed_kmh, apex_frame, peak_m}`), `serve_bounces` (the serve's own bounce drawn as a vertical drop), `counts`
    (the QA numbers), `holdout_px` (dev clips), `caption_px` and `holdout_pooled_px` (the dev hold-out, the
    caption's N).
- `events.json`: `status` (`ready` or `pending`), `calibrated`, `rallies`
  (the rally logs as written by the pipeline, `src/padel/io/event_log.py`
  format, validated), and `rows`: one per event, with `frame`,
  `source_frame`, `badge` (its line in the video's event panel, short:
  "Bounce · abstained 0.42, leans IN": the logged confidence the 0.90
  threshold reads; before calibration the panel's header said "leanings
  uncalibrated"), `kind` (`bounce`, `hit`, `wall`, `serve`,
  `point` or `other`: the line's marker colour), `calls` (each with its
  full `text`, `leaning`, `leaning_p`), and `minimap` (`in`, `out` or
  `abstain` for floor contacts); and `rally_stats`: `fps` and per rally its
  number, `start` and `end` clip frames, and `steps` (after each racket hit
  or floor bounce: `frame`, `hits` per team `A`, `B`, `?`, and `bounces`
  `near` and `far` so far). Built before session E1 added it, an
  events.json has no `rally_stats`, and the page then draws no stats line.
  - Session L (display only, not scored; `padel.viz.before_log`, written by `src/scripts/refresh_display.py`): the
    logged serve's `serve_block` gets a last line from the serve check on its own bounce
    (`padel.viz.serve_bounce`); K2's `server_bounce` row reads "Bounce (came over the net, not the server's
    own)" where the ball came over the net; rows with `event` `found_serve` (kind `serve`, with their own
    `serve_block`) are serves the log does not have; rows with `before_log: true` are the contact candidates
    before the first rally log's start, built as the log's contacts are and tagged among themselves
    (`before_log_tag_counts`); `before_log` (`{until, text}` or null) is the header line over them, which
    replaces `before_first_tag` in the panel and heads the event list. The minimap, side view and 3D view draw
    only the log's rows.

On the video (page and demo video alike): the event panel on the left just
above the sponsor boards, with the rally-stats line under its header inside
a rally ("Rally 1 · 0:12 · hits A 4, B 3 · bounces 4 near, 2 far") and up
to 4 event lines, newest on top, each for 2.5 s (session Q, the page only:
the panel is off by default; switched on in Advanced it is a fixed box, 30%
of the video's width and 20% of its height, with at most 3 lines, newest at
the bottom, and the rally-stats line is at the top of the live feed),
and a ring on each contact for 1 s. On the minimap: players as filled dots
in team colours, floor bounces as small crosses (green in, red out, grey
abstained) and C3's fitted landing points as rings; only the last 4
bounces of the last 6 s, fading out over the last 3 s.
- `scouting.json`: `status`, `scope`, and the output of
  `padel.scouting.report` (per named player, each metric with its trust
  flag and reason).

## Frame sync

The overlay is redrawn on every presented video frame with
`requestVideoFrameCallback`; the frame is `round(mediaTime * fps)` because
`mediaTime` is the frame's own timestamp. The fallback (and the `seeked`
event) uses `floor(currentTime * fps)`, because `currentTime` can be anywhere
inside a frame. Seeks aim at the middle of the frame. The clips are cut so
that frame k has the timestamp k / fps exactly (`src/padel/viz/media.py`).

## Tests

`src/tests/test_demo_page.py`: every file the page fetches exists and parses,
sizes fit a free static host (25 MB per file, 100 MB in total), and
`app.js` runs on the real data in node with a fake DOM (`src/tests/js/demo_page.js`).
Nothing checks the page's looks in a real browser: do that by hand.

## Hosting

See docs/overnight_report_B.md ("Demo"): Cloudflare Pages, direct upload of
this folder after `build_demo.py` (the videos are under `media/`).
