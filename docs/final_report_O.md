# Final report, session O (a clean, professional look for the app and the demo page)

**In short:** the app (home, progress, results) and the demo page now look like one product with the deck: ink,
paper and blue, Space Grotesk and Inter (bundled, OFL), cards, one main action per screen, and plain words. A clip
opens on its summary (serve, point, shots, bounces, length), the video with three toggles and a clickable timeline,
and a readable event list beside it ("Bounce · Near side, left · Leans in, not called (0.57)"); the side and 3D views
are tabs, scouting is one card per player with its flag, and every switch, frame number, id and the full event log
sit in Advanced, closed. Calls follow the referee's own rule everywhere: "In, 0.94" only at 0.90 or above, else
"Leans ..., not called (p)" or "Can't tell". **Nothing the pipeline found moved:** the 33 page-data files and videos
of the export are byte-identical to before, demo/data/ is untouched, the fingerprint (865, 0, 0) and
`calls_versions.py --check` pass, and the page test now checks every event, card and raw detection against the data.
**YouTube links work in both modes** (item 3b, the one server change): the page shows a link's title and length
first, empty times run the whole video within the limit (10 minutes here, 60 s hosted), a longer video asks for a
part; tested end to end in hosted mode on 8010 with the Madrid link (1:10-1:40, 5 min 21 s). go_live.py's dry run
passes with its new checks, and says "YouTube from the hosted app: works" from this Mac. 689 tests pass. One bug of
mine slipped into item 2's commit (an unclosed string in upload/run_view.js) and was caught by the browser check in
3b, fixed, and is now guarded by a test. Your first step: send the four deck stills ("Left for me").

**This start: 02:48:49 (+04), Tue 8 Dec 2026.** Time rules from it: item 4 starts by 09:03 at the latest; nothing new
but item 6 and the report after 11:18; everything stopped at 12:18; O.done by 12:48. No pause
(`~/padel-overnight/logs/O.runs.log`: one try, started 02:48:45).

Start checks: on `main` in /Users/shridharpawar/Computer_vision_test; no other overnight session running (the only
`run_overnight.sh` is O's; three VS Code Claude processes are interactive IDE sessions, left alone); tree clean, HEAD
4d2f634 (session N's last commit); no earlier start of this session (no final_report_O.md). Fingerprint: 865 files
checked, 0 changed or missing, 0 new. Free space: 17 GiB at the start, 16 GiB at the end.

## Status

| Item | Started | State |
| --- | --- | --- |
| 0. Start checks | 02:48 | done |
| 1. Audit | 02:51 | **done** 02:55, committed 2707661 (stills in `demo/qa/o/before/`; list below) |
| 2. The results viewer | 02:56 | **done** 03:20, committed 868892f; a wording fix 04:15 (e53ae11) and a second pass, no method words outside Advanced, 04:28 (4ed0c8f) |
| 3. The app's pages | 03:20 | **done** 03:24, committed 526ebea |
| 3b. YouTube links in both modes | 03:25 | **done** 03:44, committed 4f42ab6 (tests pass; the real checks on 8010 below) |
| 4. The demo page's front | 03:44 | **done** 03:45, committed 501f5a8; re-exported after each later page change, the last just after 04:28 |
| 5. Checks | 03:47 | **done** 04:55 (all pass; below), run again on the final export after the second pass |
| 6. Stills and the report | 04:30 | **done** (stills in `demo/qa/o/after/` and `demo/qa/o/deck/`); report committed with O.done |

## Item 1: the audit (before)

Served the app on 8010 (hosted mode, then local mode, each with its own runs folder under `data/scratch_o/`) and the
exported demo (`dist/site/`) on 8011; stills at 1280 x 800 in headless Chrome (a small DevTools client,
`data/scratch_o/cdp.py`; `data/scratch_o/stills.py`), each as the first screen (`_view.png`) and the whole page
(`_full.png`), in `demo/qa/o/before/`. The progress page's run is a state file written by hand (state "running", 5
stages done), for the still only. No console error on any page; the only error logged is a missing favicon (404).

What is technical or hard to follow, one line each:

- **App home** (`app_home_{local,hosted}_*.png`): a plain document, no header or hero, nothing to click first; the
  samples are a bullet list of internal ids ("eval: never tuned on · rally 1 · shot 020 (37.3 s)") with no picture;
  the limits are one dense grey line; the YouTube box (local) is a single row of bare inputs ("from", "to") with a
  long note under it; hosted mode says YouTube works only on your own computer; no "how it works" or "what it
  can't do" at all.
- **Upload area with an error** (`app_upload_error_*_view.png`): the error is a red line of small text under the drop
  box ("This file is not a video I can read (ffprobe found no video stream in it).") with no next step; a tool's
  name (ffprobe) in a user message.
- **Progress page** (`app_progress_*_view.png`): a numbered list of 18 internal stages ("linking the ball's track",
  "fitting the camera", "the page's views") with the current one in bold; no progress bar; a grey default "Cancel
  this run" button; the title is the file name.
- **Results page, eval 20** (`app_results_eval20_*`): the demo's viewer (below), with the run's banner.
- **Demo page, eval 20 and Kuwait 15** (`demo_eval20_*`, `demo_kuwait15_*`): the first screen is a yellow box of
  four dense paragraphs (method words: "frozen", "whole-rally fit", "version 2 preview", "abstain"), then "This clip:
  eval: never tuned on"; the clip picker is a dropdown of ids; the video has 8 switches and a "Ball path on the
  video" menu in one row, plus frame step buttons and a "clip frame 0 / 1117 · source frame 5677 · 0.00 s" readout;
  the side view has 3 more switches and two long paragraphs of method text (physics checks, RMS, "12 px"); a
  minimap and an 8-line legend beside the video; the event table is 6 columns wide with frame and source-frame
  numbers, internal player ids ("team_A_right"), court metres "(5.6, 3.8, 0.0) m" and texts such as "in_out:
  abstained (confidence 0.45; leans IN, 1.00 if the event is real)"; no summary of the rally anywhere (who served,
  who won, how many shots); the results table and the scouting panel use internal ids and the scouting cards repeat
  the same long reason under every number; the page is 6,866 px tall at 1280 wide.

## Item 2: the results viewer (demo/index.html, app.js, view3d.js, style.css)

One viewer serves the demo site, the app's samples (`/samples/<clip>/`) and the app's runs (`/run/<id>/`).

| Screen | Before | After | What changed |
| --- | --- | --- | --- |
| Demo, eval 20 | `before/demo_eval20_{view,full}.png` | `after/demo_eval20_{view,full}.png` | below |
| Demo, Kuwait 15 | `before/demo_kuwait15_{view,full}.png` | `after/demo_kuwait15_{view,full}.png` | the same, on another match |
| App sample, eval 20 | `before/app_results_eval20_{local,hosted}_*.png` | `after/app_results_eval20_{local,hosted}_*.png` | the same viewer |

(Paths under `demo/qa/o/`.) What changed, top to bottom:

- **The title in plain words** ("Rotterdam 2026, women's final: a 37-second rally") with a line on how far the clip
  was from the tuning ("Held-out rally · never used to tune the referee"; dev clips "Tuning rally"; Kuwait "Another
  match"; an upload "Nobody labelled this clip, so nothing here is scored").
- **Five summary cards from the rally log:** the serve's verdict and server ("Can't tell · Far team, left, 0:14 ·
  didn't see where it landed · looks like a return", the last part from session L's own-bounce line), the point
  ("Leans far team · Not called (0.17): double bounce, near side"), shots ("8 hits · Far team 7, near team 1"),
  bounces ("13 · None called; 13 lean in") and the rally's length ("0:22 · Logged 0:14 to 0:37"), with the team's
  colour beside the serve and the point. Counts come from events.json's `rally_stats`; the page test checks they
  equal the rally log's racket and floor contacts on all 8 clips.
- **The video, large,** with Play, a frame back and forward, the time (m:ss), speed, three toggles (Ball, Players,
  Court lines) and a timeline: the scrubber with each listed event as a coloured mark you can click. Space plays
  and pauses, the arrow keys step one frame (checked: 100 → 101; `data/scratch_o/keys_check.py`), focus is a visible
  blue ring (`after/keyboard_focus_view.png`).
- **"What happened" beside the video:** each event as time, what ("Serve", "Hit", "Bounce", "Off the glass", "Off
  the fence", "Net", "Point", "Rally log starts"), who or where ("Far team, right", "Near side, left", "Far back
  wall") and the call in the referee's words, or for a contact without a call how sure it is that it happened
  ("Likely it happened (0.68)"). The current event is highlighted as the video plays and the list scrolls to it.
  The serve's lines are said simply ("Server's bounce behind the line (at 0:13): leans yes, not called (0.43)",
  "Lands in the box: can't tell (not seen)", session L's own-bounce line as it is); rows not in the rally log carry
  "Not in the rally log, not scored", and a divider says when the log starts. Unclear contacts stay hidden by
  default, as before, with a line saying how many and that the scores count them.
- **Side view and 3D view as two tabs,** each with a one-line caption saying what it shows and what is left out;
  the court from above (the old minimap) sits beside the side view. The long technical captions moved to Advanced.
- **The players:** one card per player, named by where they play in this rally, in the team's colour, with the
  metrics as tiles, the flag ("Indicative") and its why once, each extra reason a metric adds, and "Winners and
  errors: Withheld" with why; "Points won by court end: Withheld".
- **Results: how accurate is it?** stays visible, its labels in plain words with every number unchanged; its fine
  print (the frozen commit, version 1.1, the label sets, the links) is in Advanced.
- **More rallies:** the clips as cards with a still and a one-line title.
- **Advanced** (closed): every switch the page had, with its default and meaning (walls and net, event log on the
  video, raw detections, all contacts, ball path on the video, Flights, show uncertainty, show rejected flights), the
  clip picker, the frame readout (clip and source frame), the version line, links to the clip's three JSON files,
  the players' internal ids, the full legend, the flight views' captions, the results' fine print, the full event
  table with frame numbers and the JSON event log.

**Kept as it was, on purpose: the words drawn on the video** (the event panel's badges such as "Hit · team_A_left"
and "Bounce · abstained 0.57, leans IN", and the players' box labels). The page test checks that the panel draws
each row's badge and serve line as events.json holds them, a check of a message this session may not change, and the
rendered reels draw the same; the plain words are beside the video, and the team colours tie the boxes to the names.
If you want plain words on the video too, that is a change to those test assertions (docs/decisions.md, session O).

Every decision and constant (the "Sure/Likely/Unsure" bands at 0.90 and 0.50, the poster at 30% of a clip, the
fonts' copies) is in docs/decisions.md, "2026-12-08, session O".

## Item 3: the app's pages (upload/)

| Screen | Before | After |
| --- | --- | --- |
| Home, local and hosted | `before/app_home_{local,hosted}_*.png` | `after/app_home_{local,hosted}_*.png` |
| Upload area with an error | `before/app_upload_error_*_view.png` | `after/app_upload_error_*_view.png` |
| Progress page | `before/app_progress_*_view.png` | `after/app_progress_*_view.png` |
| Results | as item 2 | as item 2 |

- **Home:** a header (Padel AI Referee; Samples, Your clip, How it works), a hero with session M's sentence and two
  buttons (Watch a sample, Try your own clip), the 8 samples as cards with a still, then two cards side by side:
  the upload (drag and drop, and before it the limits: length, size, types, session N's frame-rate line word for
  word, the main camera behind one end; hosted mode adds the 24-hour line) and the YouTube box (item 3b). Then "How
  it works" in three steps, "What it can't do yet" (one camera; 30 or 60 fps; highlights cut rallies; other venues:
  a grey court refused, a camera farther back than Rotterdam's leaves most calls at "Can't tell"; it says "Can't
  tell" below 0.90 rather than guess), earlier runs (local), and a footer whose method and deck links hide while
  empty (`METHOD_URL`, `DECK_URL` in upload/home.js and demo/app.js).
- **Errors as cards:** the server's message as it is (session N's court and time messages included), then what to do
  next ("Upload an mp4, mov or mkv file...", "Fix the times and run it again.", "Download the part you need and
  upload it here, or run the app on your own computer."), in both modes; `after/app_upload_error_*`, and a stopped
  run's card in `demo/qa/o/wip_hosted/app_no_court_view.png`.
- **Progress:** the 18 stages as six plain steps (getting your video ready, finding the live play, the court, the
  players, the ball, logging and calls) with a bar (the share of the estimated time spent), the time left and
  Cancel; the full list of stages under a disclosure; the same states as before.

## Item 3b: YouTube links in both modes

**What changed** (padel.app_rules, scripts/app.py, upload/home.js, the image, go_live.py; reasons in
docs/decisions.md):

- **Limits:** local 10 minutes as before; hosted 60 seconds, its uploads' limit (one number per mode,
  `Mode.max_seconds`).
- **The details route** `GET /api/link-details?url=`: yt-dlp's details without a download (45 s limit), giving the
  title, the length and the frame rate of the format it would fetch; a live stream, an unknown length or another
  frame rate (with session N's line) is refused there. 30 look-ups per address an hour in hosted mode.
- **The page:** when a link is entered it shows the title and length; within the limit "Leave the times empty to
  run the whole video, or pick a part."; longer: "This video is 7:26 long. Pick a part of up to 60 seconds with
  Start and End.", the fields required and Run off until the part is valid. Times m:ss or h:mm:ss; a dot shows
  session N's message beside its field; a part under 6 s the 6 s message beside End. Under the fields: session N's
  note (word for word on this Mac; on the server the same rules with the server's facts), "Leave both empty to run
  the whole video (up to 10 minutes)." (hosted: 60 seconds), and the rights note.
- **The server checks everything again at submit** (the link rebuilt from its id, the queue and the hour, the
  details, the part with the details' length) before queueing; the download runs in the job (on Modal, the GPU
  container). A link run counts like an upload (queue, 3 an hour, the daily cap, 24 hours). Hosted mode takes only a
  YouTube video link (watch, youtu.be, shorts); playlists, channels and other sites are refused. Every yt-dlp call:
  an argument list, `--ignore-config`, `--no-playlist`, `--use-extractors youtube`, a socket time limit, `--max-filesize`
  at 300 MB hosted; no cookies, accounts or proxies. When YouTube refuses, the card gives yt-dlp's reason and what
  to do.
- **The image:** yt-dlp 2026.10.21 and yt-dlp-ejs 0.8.0 (the Mac's) in requirements-app.txt, nodejs in the
  Dockerfile (the Mac's yt-dlp runs YouTube's JavaScript with node). Still not built here (no Docker).
- **go_live.py:** expects the YouTube box with 60 s in hosted mode and checks another site is refused; prints "YouTube
  from the hosted app: works" or "YouTube refused the hosted app: <reason>" among its last lines, never stopping on
  it; its check of the re-exported site opens the first clip (`#clip=<id>`), since the site's root is now the front.
- **Docs:** docs/DEPLOY.md, docs/GO_LIVE.md and README section 5 ("Leave both times empty to run the whole video, up
  to 10 minutes; 60 seconds in the hosted app.").

**Tests** (yt-dlp mocked): no times, a start alone, an end alone, h:mm:ss; over the limit refused before any
download in each mode with the length; outside the video; under 6 s; a dot with session N's message; playlists,
channels, other sites and look-alike hosts refused in hosted mode; the details route's rate limit; a link run
counting toward the hour and the daily cap; live streams and 25 fps refused from the details; the download's
arguments and size cap; YouTube's refusal in plain words; go_live's new checks and its YouTube line.
**Tests changed to the new rule:** `tests/test_app.py::test_hosted_mode_has_no_youtube_box_and_no_list_of_runs`
(now `test_hosted_mode_has_the_youtube_box_and_no_list_of_runs`: the box is there, another site refused, no list of
runs) and go_live.py's own dry-run checks (`check_routes`, `check_home` and its probe's home-page question). Session
N's tests pass unedited, and so does `test_a_bad_youtube_part_is_refused` (without a video's length, empty times are
still refused, so it holds).

**The real checks, on 8010, with https://www.youtube.com/watch?v=A9ABYEeOxOs:**

| | Local mode | Hosted mode |
| --- | --- | --- |
| Details | "The Best POINTS in All of Padel HISTORY", 7:26, 30 fps, within 10 minutes | the same, over 60 seconds |
| What the page asks | "7:26 long. Leave the times empty to run the whole video, or pick a part."; Run on with both times empty (`demo/qa/o/youtube_local_details.png`); no run started | "This video is 7:26 long. Pick a part of up to 60 seconds with Start and End."; Run off until 1:10 and 1:40 were in (`youtube_hosted_details.png`); "2.10" and a 3 s part refused beside their fields (`youtube_hosted_dot.png`) |
| Run | none (as asked) | 1:10 to 1:40 submitted through the page: the download took 12 s in the job, the part probed 30.07 s, the pipeline 308 s, done in 5 min 21 s (`youtube_hosted_submitted.png`) |
| Results in the new viewer | | no console error; every call abstains and the page shows none as a call: serve "Can't tell · Far team, left, 0:08 · didn't see where it landed · looks like a return", point "Can't tell · No bounce after the last hit", 18 hits, 10 bounces (none called; 9 lean in, 1 leans out), 0:21 (`youtube_hosted_results.png`, `after/n_run_youtube_hosted_070_100_*.png`); the same cards as session N's upload of the same part |

YouTube answered this Mac in both modes. Whether it answers Modal is the line go_live.py prints on deploy day.
The YouTube run's whole-rally fit was stopped when I stopped the test app (its fit_state.json still says
"running"); it is a scratch run under `data/scratch_o/runs_hosted/`.

## Item 4: the demo page's front

The exported site opens on a front like the app's home without the upload (`after/demo_front_{view,full}.png`): the
hero, the 8 rallies as cards, How it works, What it can't do yet; "Try your own clip" (the hero's button and the
header's line) shows only once `LIVE_APP_URL` is set, checked in Chrome on a scratch copy with a link set
(`demo/qa/o/front_with_live_link.png`) and by the node test both ways. A clip opens with `#clip=<id>` (reloads and
links keep it); the app serves the same page under `/samples/` and `/run/`, where it opens on the clip.
Re-exported with `scripts/export_site.py --out` and `--serve-check` (50 files, 92.5 MB; 51 URLs fetched byte for
byte), then swapped in as dist/site; the site from before this session is `dist/site_before_o`. The export now also
copies the fonts and the icon and cuts one still per clip (`media/<id>.jpg`, gitignored).

## Item 5: the checks

- **Same data:** the 33 page-data files and videos of the final export are byte-identical to the site before this
  session (`data/scratch_o/compare_sites.py`); new files are only the fonts, the icon and the 8 stills; no file
  under demo/data/ changed since 4d2f634. The node page test (`tests/js/demo_page.js`) now also checks, on each of
  the 8 clips: every listed event appears once, in order, with its event, surface, time (m:ss) and calls
  (default switches, and every row of events.json with "all contacts"); no list item shows a call the data did not
  make; each summary card equals the rally log's own counts and calls; and "raw detections" draws every detection
  (a ring at every ball point on its frame). Two mutants of app.js (calls read as made, a bounce count off by one)
  fail it.
- **No console errors** (`data/scratch_o/sweep.py`: every clip, both tabs and the 3D presets, every Advanced switch on
  and off, each Flights and Ball path choice, a seek, a list click, a timeline click, the arrow keys and space, at
  1280 x 800, 1920 x 1080 and 390 x 844, plus a check that the page is never wider than the screen): demo 27 page
  loads, hosted app 27 (home and samples), local app 36 (home, samples and the three runs): **0 errors**, on the
  final export. One earlier local sweep, run while go_live's pipeline loaded the Mac, logged two failed still
  requests (socket errors from the app's server under load); the same sweep without the load had none.
- **The app still works:** `scripts/go_live.py http://127.0.0.1:8010 --dry-run` against hosted mode, twice (after
  item 4 and on the final pages): every check passed (hosted mode with the YouTube box and another site refused, a
  61 s upload refused, the home page and two samples with no console error and every panel drawn, the 22.8 s cut of
  dev 80 uploaded through the page and run to its results, the JSON download), **55 of the Mac's 55 log events
  within 2 frames, the calls the same on 9 of 9**, "YouTube from the hosted app: works"; it changed no repo file.
  Session N's two runs (copies in `data/scratch_o/runs_n/`; data/scratch_n/ only read) open in the new viewer with
  no console error, in local mode: Madrid 1:10-1:40 and 2:10-2:40 (WPT): no call anywhere, the cards "Can't tell"
  or "No serve · None in the rally log; the clip may start with the rally under way", the serve's mid-rally line
  "Server's own bounce: not seen: the ball came over the net just before this hit, so it looks like a return, not
  a serve" (`after/n_run_madrid_070_100_*.png`, `after/n_run_madrid_130_160_wpt_*.png`).
- **Nothing scored changed:** fingerprint 865 checked, 0 changed or missing, 0 new (after every item);
  `calls_versions.py --check`: version 1.0 and 1.1 rebuild their 46 logs, every field but the calls equal.
- **The whole suite: 689 pass** (647 at session N's end; 42 new).
- **Contrast:** every text colour on its background is 4.5:1 or more (`data/scratch_o/contrast.py`: muted text on
  the paper 4.89, on the current event 4.64).

**A bug of mine, found and fixed:** item 2's commit (868892f) left a template string unclosed in
upload/run_view.js, so a run's results page logged a SyntaxError and its fit line stayed empty. The browser check of
the YouTube run in 3b caught it; fixed in 4f42ab6, and `tests/test_demo_page.py::test_every_page_script_parses` now
runs `node --check` on every page script. The node test only runs app.js, which is how it slipped through.

**Test files changed for layout, not values:** `tests/js/demo_page.js` gains `location` and a global
`addEventListener` in its fake browser (the page now routes between the front and a clip), a recorder for drawn arcs,
the front button's initial hidden state, and the new checks above; none of its earlier assertions changed.

## Item 6: stills

- **Before and after**, the same screens at 1280 x 800 (first screen `_view`, whole page `_full`):
  `demo/qa/o/before/` and `demo/qa/o/after/` (app home local and hosted, the upload error, the progress page, eval
  20's results in the app, the demo on eval 20 and Kuwait 15; after also has the demo's front, session N's runs and
  the keyboard focus).
- **Deck, 1920 x 1080,** `demo/qa/o/deck/`: `1_home.png` (the app's home), `2_eval20_bounce.png` (eval 20 at 0:26,
  a bounce with its ellipse and the list on "Bounce · Near side, left · Leans in, not called (0.57)"),
  `3_flight_side_view.png` (the serve's flight over the net in the side view, the court from above beside it),
  `4_scouting.png` (the four player cards).

## Left for me

1. **Send the four deck stills** (`demo/qa/o/deck/`).
2. **After the last repo session (P), in this order:**
   1. deploy the app: `cd ~/Computer_vision_test && ~/.venvs/modal/bin/modal deploy deploy/modal_app.py` (the image
      changed: node and yt-dlp; the first build after this takes longer);
   2. `~/.venvs/padel-cv/bin/python scripts/go_live.py <link>`: its last lines say whether YouTube works from the
      hosted app ("YouTube from the hosted app: works" or "YouTube refused the hosted app: <reason>"; uploads work
      either way, and the page tells visitors what to do when YouTube refuses);
   3. upload the new `dist/site/` to Cloudflare Pages ("Create a new deployment").
3. **Fill the footer's links when you have them:** `METHOD_URL` and `DECK_URL` in demo/app.js and upload/home.js
   (each link hides while empty), then `scripts/export_site.py` for the demo.
4. **Decide about the words on the video** (kept as the pipeline's own: "team_A_left", "abstained 0.57, leans IN"):
   plain words there would mean changing the page test's badge assertions; the list beside the video already says
   it plainly.
5. **Session M's list still stands:** the pose weights' licence question before deploying (top of docs/GO_LIVE.md).
6. **Local copies to delete once you are happy** (all gitignored): `dist/site_before_o` (the site before this
   session), `dist/site_o_first`, `dist/site_o_second`, `dist/site_o_wip`, `dist/site_o_live_check` (my intermediate
   exports), `data/scratch_o/` (scripts, the test runs and the font downloads, 119 MB), `demo/qa/o/` (stills).
