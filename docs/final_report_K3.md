# Final report, session K3 (Sunday 6 Dec 2026: finish session K2: the side view draws the whole rally)

Started **06:58:21 (+04)**, Sun 6 Dec 2026; finished at about 07:20. Start nothing new but item 3 and the
report after 11:28; stop everything at 12:28; K3.done by 12:58. Folder /Users/shridharpawar/Computer_vision_test,
branch main, at 7a69370. Free space: 15 GiB at the start and at the end. Fingerprint at the start: 865 files
checked, 0 changed or missing, 0 new.

## Status

| Item | Started | State |
| --- | --- | --- |
| 0. Start checks | 06:58 | done: K2's runner stopped (it was sleeping between retries; no Claude process); K2's uncommitted side-view start kept and built on (patch in data/scratch_k3/k2_uncommitted.patch) |
| 1. The two unfinished fits | 07:00 | done: both had finished on Saturday (eval 18 6 of 6 chains, Kuwait 15 4 of 4); both now on the page |
| 2. Side view draws the whole rally | 07:01 | **done** 07:12: switch, fit drawn by default, turns, ball now, caption; page swapped in (commit 1d3579a; page test fixed in da87b63) |
| 3. Rebuild | 07:12 | **done** 07:14: data re-exported (byte-identical), site re-exported, checked and swapped in; clips and reels not re-rendered (they show neither the side view nor the serve's lines) |
| 4. Report and finish | 07:15 | done: this report, K2's report line, tests, fingerprint, commit, K3.done |

No pause: `~/padel-overnight/logs/K3.runs.log` has one try (started 06:58:17).

**Why K2 stopped:** after its item 2 (17:06 Saturday) its first try ended at 17:14 on an API error, and every later
try failed within minutes: 25 times "can't reach the API server (ENOTFOUND)", 5 times "Claude Code can't use your
Claude subscription" (403), from `K2.jsonl` (`K2.err` is empty). Its runner was still retrying at 06:58 today; I
stopped it (the runner and its `sleep`; no Claude process of K2's was alive). This session replaces it.

**K2's uncommitted changes:** the overlays of dev 32, 80 and 30 had gained a `side_view_v2` block and nothing else
(checked key by key), written by K2's untracked `scripts/v2_page_block.py` and `src/padel/viz/v2_display.py`, with
`scripts/qa_v2_on_video.py` as its crop sheet. That was the start of the side-view item and readable, so I built
on it. The diff is saved in `data/scratch_k3/k2_uncommitted.patch`. No other uncommitted change was found.

## Item 1: the two unfinished fits

Both K2 re-runs **finished** on Saturday, well inside their 150-minute limit (`data/scratch_k2/launcher.log`):
eval 18 in 52 min (6 of 6 chains, `data/demo_v2/shot_018.full.json`) and Kuwait 15 in 58 min (4 of 4,
`kuwait_shot_015.full.json`). Both replace K's partial fits on the page; every clip's fit is now complete.

## Item 2: the side view draws the whole rally

**What the page does now** (display only, not scored; `demo/app.js`, `demo/view3d.js`, `demo/index.html`):

- A **"Flights:"** switch beside the side view: "whole-rally fit (version 2 preview)" (the default) or "checked
  flights". The 3D view follows it (one function, `sidePaths()`, feeds both views).
- **The fit draws** every flight that passes the side view's physics checks and sits within **12 px** RMS of its
  detections; the others are grey with "show rejected flights", labelled with what they failed ("off the
  detections" for the bound). The checked flights and inferred arcs fill in only where the fit has no flight, and
  never where they would make the ball jump (see decisions). On today's fits the fill draws nothing on any clip:
  the fit covers every frame the checked flights cover.
- **Turns the fit found itself** (its "turn" and "inserted" knots on a drawn flight): a small open white diamond in
  both views, for 2 s like the contacts; legend line "turn the fit found (no logged contact)". Logged contacts keep
  the log's colours.
- **The ball now**, in both modes: a dot at the frame's point on the drawn path, the half it is in shaded faintly,
  and the label "ball: near court", "ball: far court" or "ball: not tracked here" at the top left. The 3D view's
  dot is the same point.
- **Caption** in the fit's mode, per clip: "Version 2 preview: one physics model for the whole rally, anchored at
  its contacts, with the net and the walls as limits. Not scored. Its path sits a median N px from the detections
  (checked flights: M px); heights are uncertain by about half a metre." plus this clip's counts; "The fit covers
  part of this rally." for an unfinished fit (none now). N and M per clip are in the table's RMS column (drawn
  flights' median): N 3.1 to 6.2 px, M 1.7 to 4.3 px.

### QA, the checked flights against the whole-rally fit

Frames of path drawn are clip frames inside the rally (first serve to last rally end), with the share of those
frames. Checked flights: solid flights plus dashed inferred arcs. RMS: per drawn flight, measured the same way for
both (each detection's distance to the path through its frame's camera), median / worst, px at 1920 x 1080.
Jumps: frames where the drawn ball moves further than 45 m/s allows before the next frame.

| Clip | Flights | Drawn | Frames of path drawn | Rejected, by check | RMS median / worst (px) | Jumps | Solve |
| --- | --- | --- | --- | --- | --- | --- | --- |
| dev 32 | checked | 7 of 11 (+1 inferred) | 220 (31%) | goes behind the near wall 1, starts behind the near wall 1, starts behind the far wall 1, goes over the wall top 1 | 2.2 / 3.2 | 0 | n/a |
| | fit | 23 of 42 | 349 (50%) | off the detections 19, passes under the net 1, faster than 45 m/s 1 | 4.1 / 10.1 (all: 9.7 / 148.5) | 0 | 27.0 min, 5 of 5, finished |
| dev 80 | checked | 4 of 6 (+2 inferred) | 145 (22%) | goes behind the far wall 2 | 1.7 / 2.2 | 0 | n/a |
| | fit | 29 of 54 | 314 (49%) | off the detections 25 | 3.9 / 11.1 (all: 9.4 / 146.0) | 0 | 37.2 min, 5 of 5, finished |
| dev 30 | checked | 1 of 3 (+1 inferred) | 88 (16%) | goes outside a side wall 1, passes under the net 1 | 2.2 / 2.2 | 0 | n/a |
| | fit | 22 of 32 | 212 (40%) | off the detections 10 | 4.4 / 9.9 (all: 6.4 / 154.1) | 0 | 15.3 min, 7 of 7, finished |
| eval 20 | checked | 4 of 8 | 39 (6%) | passes under the net 2, starts outside a side wall 1, starts behind the near wall 2 | 2.1 / 2.5 | 0 | n/a |
| | fit | 45 of 78 | 247 (36%) | off the detections 32, starts over the wall top 1, faster than 45 m/s 1 | 4.3 / 11.5 (all: 7.8 / 211.7) | 0 | 56.1 min, 12 of 12, finished |
| eval 18 | checked | 4 of 8 (+1 inferred) | 134 (14%) | starts behind the near wall 4 | 1.8 / 2.2 | 0 | n/a |
| | fit | 35 of 58 | 392 (41%) | off the detections 21, goes over the wall top 1, starts over the wall top 2, faster than 45 m/s 1, starts below the floor 2, goes below the floor 1, starts outside a side wall 1 | 3.7 / 9.9 (all: 7.1 / 621.1) | 0 | 52.3 min, 6 of 6, finished (K2's full run) |
| eval 67 | checked | 4 of 6 (+2 inferred) | 160 (21%) | goes behind the far wall 1, starts behind the near wall 1 | 4.3 / 9.1 | 0 | n/a |
| | fit | 17 of 48 | 273 (36%) | off the detections 30, goes over the wall top 1, passes under the net 1 | 3.1 / 10.1 (all: 19.7 / 407.8) | 0 | 29.2 min, 6 of 6, finished |
| Kuwait 3 | checked | 3 of 6 (+3 inferred) | 136 (15%) | starts behind the near wall 2, starts behind the far wall 1 | 2.6 / 4.5 | **1** | n/a |
| | fit | 35 of 66 | 497 (54%) | off the detections 30, goes over the wall top 1, faster than 45 m/s 1 | 4.1 / 11.4 (all: 8.3 / 135.6) | 0 | 66.4 min, 6 of 6, finished |
| Kuwait 15 | checked | 2 of 6 | 37 (5%) | passes under the net 1, starts behind the far wall 2, starts behind the near wall 1 | 2.6 / 2.9 | 0 | n/a |
| | fit | 38 of 58 | 509 (65%) | off the detections 20, faster than 45 m/s 1 | 6.2 / 11.6 (all: 8.5 / 151.6) | 0 | 57.8 min, 4 of 4, finished (K2's full run) |

"(all: ...)" is the RMS over every flight of the fit, drawn or not. A flight can fail more than one check.
On the user's complaint (the side view missed 80 to 90% of the path): the checked flights draw 5 to 31% of a rally's
frames, the fit 36 to 65%. Still not all of it: most of the rest are fit flights the 12 px bound hides.

### The RMS bound: 12 px, kept

Chosen on dev only. Every dev clip has a gap in its flights' RMS around 12 px (dev 32: 10.1 then 12.6; dev 80:
11.1 then 16.5; dev 30: 9.9 then 14.3 px). On the crop sheets every flight under the bound sits on its
detections, and every one from 14 px up visibly leaves them:

- `demo/qa/k3/v2_on_video_shot_080_drawn.jpg`: all 29 drawn flights of dev 80 on the video, each on its
  detections.
- `demo/qa/k3/v2_on_video_shot_080_near-bound.jpg` and `..._shot_030_near-bound.jpg`: the flights from 6 to 25 px
  either side of the bound (drawn yellow, hidden grey).

One caveat, written in LIMITATIONS.md: the RMS checks a flight only where it has detections. Dev 30's flight 338
to 356 (9.9 px) has them only near its start, so the rest of it is the model's guess.

### The default: the whole-rally fit, and why

The brief's test, on dev 32, 80 and 30 only: the fit draws **more of the rally** (50, 49, 40% against 31, 22,
16%), with **no more physics breaks** (0 drawn flights failing a check in both views, as they must; and 0 jumps
in both, my stricter measure: a jump between two paths is a break the per-flight checks cannot see), and its drawn
flights **stay on the ball** (the dev 80 and 30 sheets). So `FLIGHTS_DEFAULT = "v2"`, on every clip.

Getting to 0 jumps took two display rules, both decided on dev (details in docs/decisions.md, session K3):
the checked flights fill only where the fit has **no flight at all** (not where the bound hides one); filling the
hidden flights' frames made the ball jump 2 to 4 times per dev clip, by 1.5 to 18.5 m. And a fill piece that
would still meet the fit with a jump is **left out** (one on dev 30: an inferred arc 18.5 m from the fit's flight
next to it).

What the fit's view loses against the checked one: the speed and height labels (the fit's flights carry none),
session H's mid-air circles, and the dashed inferred arcs where the fit has a hidden flight.

### Stills (demo/qa/k3/, side view above the 3D view on "broadcast camera")

- **Before** (K2's page, `before_<clip>_<frame>_-.png`) and **after** (`after_<clip>_<frame>_v2.png`) for eval 18
  (clip 1: frames 277, 462), eval 67 (clip 2: 344, 632) and eval 20 (clip 0: 316, 839); `after_0_0839_checked.png`
  is the checked mode after (the same as before but for the new shading and label).
- Seen there: at eval 67 frame 344 K2's page has the checked flight already over and no ball; the fit carries the
  ball through a turn into the far court. At eval 20 frame 839 the fit and the checked flight put the ball 4.6 m
  apart along the court at about 5 m up: one camera's depth problem, the reason both stay "uncertain"
  (LIMITATIONS.md).

## Item 3: rebuild

- **Page data:** `scripts/refresh_display.py` (session J's step) and `scripts/v2_page_block.py --write` re-run on
  all 8 clips: byte-identical (no file changed), so the page's data come from the frozen derived data and the fits
  as committed. K2's serve block, server's bounce tag and line before the first tag are unchanged.
- **Site:** `scripts/export_site.py --serve-check --port 8010 --out dist/site_k3_rebuild`: 37 files, 91.4 MB,
  largest 13.2 MB, every file served and fetched once (38 URLs) on 8010. Swapped in as `dist/site`; the item 2
  export is kept as `dist/site_k3_item2_kept` and K2's page as `dist/site_before_k3`.
- **Headless Chrome on the rebuilt site** (`~/padel-overnight/k3_probe.py`, served on 8010 by the probe and
  stopped by it): no console error; the overlay, minimap, side view and 3D view all draw; eval 20's serve row shows
  K2's block (server, server's bounce at 13.98 s, behind the line, below the waist, lands in the box "not seen",
  the verdict); the side view and the 3D view draw the fit by default on eval 20, 18 and 67, with the caption and
  the ball's half.
- **Clips and reels: not re-rendered.** The rendered videos (`src/padel/viz/render.py`) draw neither the side view
  nor the serve's lines, so the brief's condition does not hold; 15 GiB were free.

## Tests, fingerprint, what changed on the page

- **Tests:** the whole suite once at the end: **547 passed** (189 warnings, as before). New:
  `tests/test_viz_v2_display.py` (9 tests: the bound, the detections a flight explains, turns, fill pieces, jumps,
  the seam rule). The page's node test failed after item 2's commit (it expected the checked flights' speed label,
  which the fit's default view does not draw); it now drives the switch and checks both modes (commit da87b63).
- **Fingerprint:** after items 1, 2 and 3 and at the end: 865 files checked, 0 changed or missing, 0 new.
- **The page:** the side view and the 3D view's "Flights" switch, the fit by default, its turns, the ball now
  (dot, shaded half, label), the fit's caption, a legend line and a paragraph in the side view's text; the
  `side_view_v2` block in each overlay.json (documented in demo/README.md). Nothing under results/, labels/,
  configs/, data/derived/events/ or docs/results/ was written; nothing was scored. Ports: only 8010, by the export
  check and the probe, each stopping its own server.
- **Committed:** 1d3579a (item 2), da87b63 (the page test), and this report with K2's report line. The stills,
  crop sheets and scratch scripts (`demo/qa/k3/`, `data/scratch_k3/`) are not committed, as no session's QA images
  are.

## Left for me, in order

1. **Everything from session J's list still stands** (make the repository public and push `main`, never
   `backup-before-rewrite`; fill LIVE_PAGE_URL and DECK_URL; upload `dist/site/`, now 37 files, 91.4 MB; the deck).
2. **Look at the side view on the page** (8030 serves `dist/site` if it points there) and decide whether the
   whole-rally fit stays the default. The switch shows the checked flights; changing the default is one constant,
   `FLIGHTS_DEFAULT` in `demo/app.js`, then `scripts/export_site.py`.
3. **K2's open item for the pipeline** (a point played before the serve is not logged, eval 20's first 10.7 s) is
   still open; it needs a pipeline change after the freeze.
4. **Local copies to delete once you are happy:** `dist/site_before_k3`, `dist/site_k3_item2_kept`,
   `data/scratch_k3/`, `data/scratch_k2/`, `demo/qa/k3/` (stills), `dist/probe_k3.html`, plus session J's and K's
   lists.
