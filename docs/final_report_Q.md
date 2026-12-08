# Final report, session Q (less text, a live event feed, match results on top, player charts)

**In short:** the video has no text panel by default (Advanced's switch brings back a fixed 30% x 20% box of at most
3 lines); "What happened" is a live feed beside the video, like a stream's chat; a run's page and the demo's front open
on the match (a scoreboard per team with called, leans and Can't tell kept apart, a strip of every rally, a totals
row); the players are charts (a mini court, bars with their values, 100% bars, each with its trust badge; withheld
metrics draw nothing); "Results: how accurate is it?" left the page (the footer links to the README's results); every
screen has fewer words (eval 20's first screen 72 → 44, the app's home 134 → 67). The 3-minute Rotterdam stretch ran
through the local app (9 rallies) and is the first sample on the demo's front and in the app. **Nothing the pipeline
found moved:** every page-data file, video and still of the export is byte-identical to session P's, nothing under
demo/data/, results/, labels/, configs/ or data/derived/events/ changed (fingerprint 865, 0, 0), calls_versions passes,
706 tests pass, and the console sweeps found no error. **One finding for you:** the app cuts clip pages for a run's 3
longest rallies only, so for the other rallies the page can show the call but cannot name the team on each side
("Team not named", below). Your first step: send the five deck stills ("Left for me").

**This start: 13:21:30 (+04), Tue 8 Dec 2026.** Time rules from it: item 7 starts by 19:21 at the latest; nothing new
but the report after 20:21; Q.done by 21:21. No pause (`~/padel-overnight/logs/Q.runs.log`: one try, started 13:21:27).

Start checks: on `main` in /Users/shridharpawar/Computer_vision_test; no other overnight session running (the only
`run_overnight.sh` is Q's; three VS Code extension processes are interactive IDE sessions, and a `scripts/app.py`
started at 12:45 is your local app: all left alone); tree clean, HEAD 9aecac7 (session P's last commit); no earlier
start of this session (no final_report_Q.md). Fingerprint: 865 files checked, 0 changed or missing, 0 new. Free
space: 15 GiB.

## Status

| Item | Started | State |
| --- | --- | --- |
| 0. Start checks | 13:21 | done |
| 1. Audit and the multi-rally run | 13:22 | **done** 13:54 (stills in `demo/qa/q/before/`; the run 06f7f7c5e4ba4325, 1,700 s) |
| 2. No text panel on the video | 13:26 | **done** 13:31, committed e414c4f |
| 3. "What happened" as a live feed | 13:31 | **done** 13:39, committed a77dfe4; polish 7e313ee |
| 4. Match results on top | 13:39 | **done** 14:04, committed 5f9d147 (the view) and fa144dd (every rally, the sample) |
| 5. Player performance as charts | 13:46 | **done** 13:50, committed 5f9d147 |
| 6. Less text everywhere, no accuracy block | 13:55 | **done** 14:03, committed fa144dd (demo page) and afb503e (the app's pages) |
| 7. Export, checks, stills and the report | 14:05 | **done** 15:21 (all passed, below; go_live's first dry run stopped once on a black video frame, the next two passed); report committed with Q.done |

Every decision and its reason is in docs/decisions.md, "2026-12-08, session Q".

## Item 1: the audit and the multi-rally run

**Before stills** (1280 x 800, first screen `_view.png` and whole page `_full.png`), `demo/qa/q/before/`: the app's
home (local and hosted), the demo's front, eval 20's rally page (the demo and the app's sample), a finished run's page
(session N's Madrid run, copied into `data/scratch_q/runs_local/`) and the progress page (a running run's state written
by hand, as session O did). Word counts: below, "Each screen before and after".

**The multi-rally run:** 4:08.55 to 7:11.0 of the Rotterdam source (frames 7449 to 12917, 182.4 s, just after one
rally's end), cut with session M's frame-exact lossless cut (x264 -qp 0; its first frame identical to the source's,
`data/scratch_q/cut_stretch.py`), uploaded through the local app on 8010 (the upload route, as the page sends it),
run 06f7f7c5e4ba4325 in `data/scratch_q/runs_local/`: done in 1,700 s, **9 live shots, each with a rally log**. Chosen
from the frozen run's list of rallies, without looking at any call; nothing is tuned or scored on it.

**A finding:** the app's run cuts clip pages for its **3 longest rallies only** (upload_shot_006, 008 and 017: the
page builder's rule, the demo's "the 3 longest are the clips"). The other 6 rallies exist only in the run's event log.
So the match view reads every rally from the event log (item 4), and only those 3 open below it. Two of them are the
demo's own rallies (dev 30 and dev 32 sit in the stretch): the app's run gives them the same calls as the demo (leans
dark shirts, 0.12 and 0.13).

## Item 2: no text panel on the video

- **Off by default** (`EVENT_PANEL_DEFAULT`); Advanced keeps "Event log on the video". The ball, the players' boxes with
  their short names and the court lines keep their toggles and defaults.
- **Switched on: a fixed box** bottom left, 30% of the video's width and 20% of its height (576 x 216 source px), a
  small header and at most 3 lines; a long line ends in "…" (`fitText`). Which 3 (`shownPanelLines`): the newest tags'
  own lines first (eval 20's serve and a hit share frame 432, the serve with five detail lines), then the newest
  details, then older tags. The rally-stats line moved to the feed's head. `demo/qa/q/wip_panel_on.png` shows it.
- **Tests** (`tests/js/demo_page.js`): new `checkPanelOff` (default switches: no panel header or line drawn at frame 0
  or any tag's frame, on all 8 clips) and `checkPanelBox` (switch on: every frame of every clip, the same box, at most
  3 lines, each line's text inside the box, each drawn line its words or their start with "…"). **Changed to the new
  design** (session P's panel assertions, which now run with the switch on): `checkDrawnWords` (the row's own line is
  among the drawn ones, drawn as its words or cut with "…"), "badge drawn at frame", the K2 serve lines (the box draws
  the serve's first lines under it, each one of the list's lines in order, instead of all of them), and K2's line at
  frame 0 (drawn, or its start with "…").

## Item 3: "What happened" as a live feed

- **Like a stream's chat:** each event appears when the video reaches it, newest at the bottom, the feed scrolling with
  it; a seek rebuilds it up to that moment; scrolling up stops the following and shows "Jump to now"; clicking a
  message seeks there; "Show all" lists the whole rally. Beside the video, the same height as its card (under it on a
  phone, 420 px). Checked in Chrome (`data/scratch_q/feed_check.py`): after a seek to 780, 28 messages ending at 775
  and the feed at its end; scrolled up, "Jump to now" shows and a seek to 900 adds messages without scrolling; the
  button scrolls back; a seek back to 300 leaves 7; Show all lists 43; a click on the third message seeks to 131.
- **One short line each:** the time, a 16 px icon for the type (the kind colours), the team's colour dot, and "Bounce
  · Near side, left · Leans in · 0.57". The serve's lines sit under the serve (four long forms said short, the data's
  line in each one's tooltip), "Not in the rally log" is a small tag, the rally log's start is its own "Rally log
  starts" message, and the play before the log opens with "Until 0:14: play before the rally log, not scored". The
  live rally-stats line ("Rally 1 · 0:12 · hits: far team 6, near team 0 · bounces: 3 near, 3 far") heads the feed.
- **The calls said short everywhere:** "In · 0.94" only at 0.90 or above, "Leans in · 0.57" below, "Can't tell"; the
  feed's head says "Called only at 0.90 or above".
- **Tests:** session O's list check runs against the feed (`checkFeed`): at each clip's last frame every listed event
  once, in order, its type, time and call as events.json; after a seek to the middle only those up to it; at 0 only
  those at 0; with Show all every one; a message's click seeks to its frame. **Changed to the new wording:**
  `checkCallWords` (a call: its answer and confidence, no "Leans"; a leaning: "Leans … · p"; none: "Can't tell"; the
  same values as before, the words "not called (p)" gone).

## Item 4: match results on top

- **The summary** (`matchBlock`): the title (the video's name, or the match), the minutes analysed and the rallies
  found; a **scoreboard** per team, "Dark shirts" and "Light shirts" (padel.scouting.identity names the darker shirts
  team_A in every rally of a video) in the overlay's two colours, with **Called** and **Leans** per team and **Can't
  tell** apart, never added; a **strip** of the rallies in time order (width by length; solid called, 35% tint leans,
  grey Can't tell; each block numbered with its length; a click opens that rally below); a **totals** row (shots,
  bounces, the longest, the average).
- **Every value from the rallies' own data:** a rally's length and counts from its log (`rally_stats`, or the run's
  event log), its point from the outcome's call. The team on the side a point leans to comes from the rally's named
  racket hits; the page test reads it independently from the overlay's players and the two agree on all 8 demo clips
  and the run's 3 clips.
- **A run's page** opens on its match (its name and length from the app's status route); every rally of the run comes
  from its event log; a rally without a clip page leans to a side whose team no file the page can read names, so the
  scoreboard shows "Team not named" apart from Can't tell, its block blue-grey and dashed. **On the 3-minute run:**
  dark shirts lean on 2, light shirts on 1, team not named 3, Can't tell 3; nothing called; shots 53, bounces 42,
  longest 0:24, average 0:16.
- **The demo's front** shows the sample match, the Rotterdam final's 6 rallies (dark shirts lean on 5, light on 1) and
  Kuwait's 2 (Can't tell on both) above the rally cards, under "Highlights, not whole matches".
- **The sample match** ("Rotterdam final: a 3-minute stretch, 9 rallies"): `demo/matches/rotterdam_3min/` (the run's
  files copied unchanged; JSON committed, videos gitignored) and `demo/matches/index.json`; first on the demo's front
  and among the app's samples (read through the exported site's sample folder; the app's server is unchanged). Every
  file under 25 MiB (largest 8.4 MB). The fingerprint still 0 new.
- **The rally's own cards** stay above its video, smaller: a value and one short line, the rest in each card's ⓘ.
- **Tests:** `checkMatches` on the demo's two matches and the sample: per rally the team, the verdict (a leaning never
  "called"), the length, hits and bounces; per block its colour, its width (flex-grow = the rally's seconds) and
  number; the scoreboard's numbers; the totals; for the sample, every rally from the event log, its 3 clip rallies'
  counts, calls and teams equal to their page data, and the title's count. New Python test
  `test_every_sample_match_file_the_page_fetches_exists_and_parses`.

## Item 5: the players as charts

One panel per player in the team's colour, the four on one scale per metric (`demo/qa/q/deck/5_player_charts.png`):
"Where they stood" (a mini court, near end at the bottom, a light heat map of the 0.5 m cells, the shade the square
root of the share of the busiest cell of the four), "Time by zone" (a 100% bar, Net / Mid / Back), "Moving sideways"
(a 100% bar, sideways against forward and back), "Per minute" (bars for distance, sprints and accelerations, each
value at its bar's end), "Distance to partner" (a bar), and "Winners and errors" (no chart: a grey placeholder with
"Withheld", session I's reason in the tooltip); "Points won by court end" likewise. Each chart has its trust badge
("Indicative", the reason on hover, focus or tap). Tests (`checkCharts`, all 8 clips): every bar's value equals
scouting.json's and its length is on the four players' one scale, each written value, each share and its label, every
heat cell with time drawn once with its seconds and none without, and no chart for a withheld metric.

**Mutants:** 11 one-line mutants of app.js, each breaking one thing this session added (the panel on by default, a
growing box, a line not cut, the feed showing the future, a leaning without its number, a leaning counted as called, a
leaning drawn solid, teams from the wrong side, a bar on its own scale, a share's label off, a withheld metric drawn):
**the page test fails on every one** (`data/scratch_q/mutants.py`).

## Item 6: less text everywhere, and no accuracy block

- **"Results: how accurate is it?" removed** from the rally page, with its fine print in Advanced; version 1.1's note
  stays in Advanced ("About the calls"). The footer gets "How accurate is it?", linking to the README's "7. Results in
  short". The run page's banner lost its line about that panel.
- **The rally page:** the kicker two words with an ⓘ, the title one line ("Rotterdam 2026 · 0:37"; in a match "Rally 4
  of 9"), smaller cards, the video's key in an ⓘ, the flight views' captions in one ⓘ, "From above" with its key in an
  ⓘ, the players' scope in an ⓘ.
- **The front and the app's home:** the hero in one line; How it works as three icons with three-word labels ("Finds
  live play", "Tracks ball, players", "Logs every call"); What it can't do yet as four short lines; on the home, the
  limits as chips with the full lines in "Limits" (session N's frame-rate line word for word). The YouTube box and its
  note are unchanged.
- **The progress page:** the steps, the bar, the time left, Cancel; the page-link note in an ⓘ.
- **Session N's server messages** are unchanged (refusals, the time checks); they still appear only when they happen.
- The READMEs' descriptions of the page were brought up to date (3fca61f); unused CSS removed (c718882).

## Each screen before and after

Stills at 1280 x 800 in `demo/qa/q/before/` and `demo/qa/q/after/` (`<name>_view.png` the first screen,
`<name>_full.png` the whole page). **Words** are the DOM's visible words counted in Chrome
(`data/scratch_q/stills_q.py`): on the first screen, outside the event feed (its head included) and the video's
controls; then the whole page. Closed disclosures (Advanced) and tooltips are not counted; numbers count as words.

| Screen | Words, first screen: before → after | Whole page: before → after | What changed |
| --- | ---: | ---: | --- |
| Demo, eval 20's rally page | **72 → 44** | 1,243 → 414 | title one line, smaller cards, no panel on the video, the feed, ⓘ for the key and captions, players as charts, no results block |
| Demo, Kuwait 15's rally page | **68 → 48** | 1,407 → 418 | the same |
| Demo, the front | 125 → 104 | 452 → 332 | hero one line; the three matches above the cards (the sample's strip and scoreboard are most of the first screen's words now); icons; four short limits |
| Demo, the sample match (new) | – → 108 | – → 453 | the match on top (its 9 rallies' numbers and lengths are 18 of the words), then rally 4 |
| App, home (local) | 134 → 67 | 599 → 324 | hero one line; the sample match first; chips with "Limits"; icons; short limits |
| App, home (hosted) | 134 → (below) | 607 → (below) | the same, with the size and 24-hour chips |
| App, a finished run (N's Madrid run, 1 rally) | 148* → 109 | n/a* → 437 | banner one line above its match; the rally below |
| App, the multi-rally run (new) | – → 130 | – → 475 | the run's 9 rallies on top, rally 4 below |
| App, eval 20 as a sample | 78* → 41 | n/a* → 411 | as the demo's rally page |
| App, progress page | 85* → 61 | 85* → 61 | the steps, the bar, the time left, Cancel; the note in an ⓘ |

\* Measured with the first version of the counter, which also counted the feed's head (8 words: "What happened · Click an
event to jump to it.") and, where Chrome lays it out, text inside closed disclosures: the progress page's 158 included
its closed list of 18 stages (73 words; the same list is closed on the page after), so 85 is its count without them;
the app pages' whole-page counts before included the closed Advanced and are left out. The demo's before counts were
taken again with the final counter on session P's exported site (`dist/site_before_q`).

## Item 7: export, checks and stills

- **Export:** `scripts/export_site.py --out dist/site_q --serve-check --port 8011` (68 files, 120.3 MB, the largest
  media/kuwait_shot_003.mp4 at 12.6 MiB; 69 URLs served and fetched byte for byte), swapped in as **dist/site**; the
  previous (session P's) kept as **dist/site_before_q**. Against it (session O's compare script, copied): **all 41
  page-data files, videos and stills byte-identical**; only app.js, index.html and style.css differ; the new files are
  the sample match's 18 (matches/index.json, its clips.json, 9 page-data files, the event log, 3 videos, 3 stills); no
  file under demo/data/ changed since 9aecac7. **Every file under 25 MiB; 68 files** (under 1,000). The export needed
  two changes: it copies demo/matches/ (with the event log, which my first export missed: the sample would have shown
  its 3 clips only; caught by comparing the export's file list, fixed in 3722dd2), and its old 100 MB total budget
  became a 1,000-file check with a 250 MB sanity total (Cloudflare limits files, not the total).
- **The sample was copied twice:** after the first export the run's background whole-rally fit (the "finer flight
  view", display only) finished and rewrote its 3 clips' overlay files; the sample took them again (64b14d0, only
  those 3 files changed) and the site was exported again, so the sample's side view has the fit like the 8 samples.
- **Fingerprint:** 865 files checked, 0 changed or missing, 0 new, at the start and after every item.
- **`scripts/calls_versions.py --check`:** version 1.0 rebuilds results/rallies's 46 logs, version 1.1 results_v1_1's
  46; every field but the calls equals the frozen log's on all 46.
- **The whole suite: 706 pass** (705 at session P's end; new: the sample match's files test; the node page test grew
  its feed, panel, match and chart checks inside its one test).
- **`scripts/go_live.py http://127.0.0.1:8010 --dry-run`** against hosted mode on the final code, three times. **The
  first stopped** at its last panel check: on the uploaded run's results page the video frame was black ("panels that
  drew nothing: video_lit"; the overlay drew its court lines). Opening that same page in Chrome myself, the video was
  ready at once (readyState 4) and a seek to 40% reached its frame. **The second and third passed every check:** hosted
  mode with the YouTube box (60 s, another site refused), a 61 s upload refused before anything runs, the home page
  with no console error and **9 samples** (the sample match first), samples 20 and 18 with every panel drawn and the
  video, dev 80's 22.8 s cut uploaded through the page and run to its results with every panel drawn and the video,
  the JSON download, **55 of the Mac's 55 log events within 2 frames, the calls the same on 9 of 9**, and "YouTube from
  the hosted app: works". So the first was a one-off of the probe's timing; if go_live stops on "video_lit" on deploy
  day, run it again ("Left for me"). It changed no repo file.
- **No console error** (`data/scratch_q/sweep.py`, session O's sweep extended: every clip, both view tabs and the 3D
  presets, every Advanced switch on and off, each Flights and Ball path choice, a seek, a feed click, scrolling the feed
  up, "Jump to now", Show all on and off, a timeline click, an ⓘ tapped and closed, a strip click, the arrow keys and
  space; at 1280 x 800, 1920 x 1080 and 390 x 844; and the page never wider than the screen): **the demo (dist/site:
  the front, the 8 clips, the sample match and one of its rallies) 33 page loads, 0 errors; the local app (home, the
  progress page, the 8 samples, the sample match, the multi-rally run's page, N's run) 39, 0 errors; the hosted app
  (home, the 8 samples, the sample match, go_live's run) 33, 0 errors: 105 page loads, 0 errors.** A first pass of
  the demo and hosted sweeps, run at the same time as each other and my stills, logged socket errors on a few
  rally-card stills (ERR_SOCKET_NOT_CONNECTED, ERR_CONNECTION_RESET: the local servers under load, as session O saw);
  each sweep run alone has none (`data/scratch_q/sweep_{demo_final_b,local,hosted_b}.json`).
- **Nothing left running:** the apps on 8010, the site servers on 8011, the run's background fit (finished), go_live's
  runs' fits and every browser are stopped; 8010 and 8011 are free. Your 8003 app and 8030 were never touched. Free
  space: 12 GiB at the end (15 at the start: the 912 MB lossless cut and the runs).

**Stills:**

- **Before and after**, 1280 x 800 (`_view` first screen, `_full` whole page), `demo/qa/q/before/` and
  `demo/qa/q/after/`: the app's home (local, hosted), the demo's front, eval 20's rally page (the demo and the app's
  sample), a finished run's page (N's), the progress page; after also has Kuwait 15, the sample match, the multi-rally
  run's page and the hosted run's page. `words.json` in each folder holds the counts and the words.
- **Deck, 1920 x 1080**, `demo/qa/q/deck/`: `1_home.png` (the app's home, hosted mode, the sample match first),
  `2_match_summary.png` (the multi-rally run's page: its 9 rallies on top, rally 4 below), `3_eval20_live_feed.png`
  (eval 20 at the bounce at 0:26, the feed beside it ending on "Bounce · Near side, left · Leans in · 0.57"),
  `4_flight_side_view.png` (eval 20's longest drawn flight in the side view), `5_player_charts.png` (the four players'
  charts). No console error while taking them.
- Work in progress (not for the deck): `demo/qa/q/feed/` (the feed check), `demo/qa/q/wip_*`.

## Left for me

1. **Send the five deck stills** (`demo/qa/q/deck/`: 1_home.png, 2_match_summary.png, 3_eval20_live_feed.png,
   4_flight_side_view.png, 5_player_charts.png).
2. **A decision, if you want it: every rally of a run openable.** The app cuts clip pages for a run's 3 longest rallies
   (the page builder's rule). The match view now lists every rally from the run's log, but the others can't be opened,
   and for them the page can't name the team on each side ("Team not named"). Cutting a page for every rally is a
   change to the page builder (run_clip.py's demo stage), outside this session's display-only rules: a session of its
   own if you want it (about 1 to 2 MB of page data and 5 to 8 MB of video per extra rally).
3. **Deploy the app:** `cd ~/Computer_vision_test && ~/.venvs/modal/bin/modal deploy deploy/modal_app.py` (this
   session changed the app's pages and the run page's banner; a quick layer).
4. **`~/.venvs/padel-cv/bin/python scripts/go_live.py <the app's link>`:** it checks the live app, sets the app's link
   in demo/app.js and the README, re-exports the demo (with the sample match now) and commits; its last lines say
   whether YouTube works from the hosted app. If it stops on "panels that drew nothing: ['video_lit']" (the results
   page's video frame black at its check: once in three dry runs here, a timing one-off), run it again.
5. **Upload `dist/site/` to Cloudflare Pages** (a new project the first time; "Create a new deployment" after): 68
   files, 120 MB, none over 25 MiB (after go_live's re-export, the same files with the app's link set).
6. **Finish the deck:** the page's link, go_live's last lines and the five deck stills; export as a PDF (under 20 MB).
7. **`~/.venvs/padel-cv/bin/python scripts/final_links.py --page <the page link> --deck <the PDF>`** (`--dry-run`
   first): the page link into the README, the PDF to docs/deck.pdf, both links checked, one commit, no push.
8. **`git push origin main`** (main only: never `--all`, `--mirror` or `backup-before-rewrite`; with this report main
   is 189 commits ahead of the last fetched `origin/main`, 0 behind), then make the repository public (Settings,
   General, Danger Zone, Change visibility).
9. **Local folders you can delete once you are happy** (all gitignored): `dist/site_before_q` (88 MB, session P's
   site), `data/scratch_q/` (2.0 GB: the 912 MB lossless cut, the local runs 1.0 GB, the hosted test runs 101 MB, my
   scripts), and `demo/qa/q/` (47 MB) once the deck is done. Session P's list (its "Left for me", step 8) still
   stands.
