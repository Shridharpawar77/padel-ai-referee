# Limitations

Every known failure and every assumption an output depends on, recorded on
the day it was found. Newest first within each section.

Each entry says what happens, the evidence, what it affects, and its status.

**What the demo draws is not what is scored (since session G, 4 Dec).** The
page and the videos show the ball where its track is consistent (runs of at
least 4 detections, each where the last two predict it, from session H3;
isolated and static detections hidden; `padel.viz.ball_track`), tags only
for typed contacts, one per burst (`padel.viz.tags`), and the side view
only on flights that pass its physics checks (29 of 54 on the demo clips
since session H).
Hiding them changes no score: every scored output (`docs/outputs/v1_0/`, `docs/labels/`,
`src/configs/`, `data/derived/events/`, 865 files) has the same sha256 as before
session G. The page's "raw detections", "all contacts" and "show rejected
flights" switches show everything that was hidden.

## Known failures

### 2026-12-09 (session U, added by Y): filling WASB's gaps with TrackNetV3 adds as many false bounces as real ones

- **What:** version 1.4 fills the gaps in WASB's ball track with TrackNetV3's peaks (`padel.ball.gap_fill`,
  `src/scripts/ball_v1_4.py`). It puts more of the ball and more labelled bounces in the track: on the 5 labelled dev
  rallies the track covers 76.9% of the rally frames instead of 55.8%, and 35 of 42 labelled bounces reach it instead
  of 26; 35 of 40 filled points drawn at random are on the ball by eye (1 off, 4 can't tell). But the contact finder
  and the contact model, fitted on WASB-only tracks, turn the extra far-side track into about as many false bounces
  as real ones: the bounce tags would gain 5 labelled floor bounces and 8 tags with no labelled bounce near them. On
  dev the asserted bounces drop from 4 of 5 right to 2 of 5. So better ball tracking alone does not improve the calls.
- **Also:** the fill's reflection gate does not re-run the behind-wall test on filled points.
- **Evidence:** `docs/results/dev_v1_4.md`, `docs/results/dev_v1_4.json`, `docs/final_report_U.md`; the crop sheet
  `docs/figures/filled_points_dev_v1_4.jpg`. The 5 dev logs are in `docs/outputs/v1_4/`.
- **Affects:** nothing a visitor sees. Version 1.4 is not the default, not on the page and not in the app.
- **Status:** stopped on dev by the rule set before it was measured (its third check failed on both tries), so it has
  no eval score. Decided on dev only; nothing was tuned on eval. A next version would refit the contact stage on
  filled tracks.

### 2026-12-09 (session V, added by Y): the hosted app's run videos answered 500 on Modal (fixed in the code, not deployed)

- **What:** on Modal, a run's video answered HTTP 500 before sending any bytes, so the cards drew and the video panel
  stayed black. `copy_to_container` in `src/deploy/modal_app.py` compared a resolved path with the mount path as
  written; where the mount resolves elsewhere that raised `ValueError`. The local app was not affected.
- **Evidence:** `docs/final_report_V.md` (curl against the hosted app, and the same failure reproduced locally with a
  runs folder reached through a link).
- **Status:** fixed in the code (`c002036`, with a test), not deployed: the app is not hosted for this review and runs
  locally (`src/scripts/app.py`). A separate symptom stays open: go_live's sample check found a sample's video not
  ready after its seek, most likely buffering over a slow connection, not how the video is served (same report).

### 2026-12-09 (session T): a clear-looking point is still only "Likely", and can lean to the team that lost

- **What the page shows:** a leaning reads "Likely" ("Far team won the point · Likely · Fell on the hitter's side";
  "Likely in" for a bounce), and its number is no longer on the card's face. It is in the card's ⓘ, or the feed
  message's tooltip, in plain words: for a point, "the chance that all of them are real", where "them" are the
  contacts the reading rests on, each named with its time. Before, "Leans · 0.17" read as "17% sure the far team
  won". The number is the chance that every contact the rule multiplies is real, not how likely the winner is.
  Advanced keeps the raw numbers.
- **Why a point that looks clear to a person is not called:** the rule multiplies the p of each contact it reads,
  and the contact finder gives real contacts low p, because it still logs contacts that aren't real (on the 5
  labelled dev rallies, 6 of the 19 logged hits and 9 of the 19 logged floor contacts have no labelled contact,
  `docs/point_diagnosis_s.md`). Two contacts at 0.3 to 0.6 multiply to 0.1 to 0.35, far below 0.90.
- **The sample match, rallies 3 and 4** (`docs/point_diagnosis_t.md`): both lean to the team that lost. On rally 3
  the far smash's bounce on the near side falls in a track gap (0:15.08 to 0:15.38), so the near fence at 0:15.52
  reads as "fence before the floor" and the point leans to the near team (0.27 x 0.43 = 0.12). On rally 4 the ball
  falling past the near right player is logged as her hit (0:23.36, the path does not change) just before the far
  team's lob bounces (0:23.46), which reads as "fell on the hitter's side" (0.24 x 0.57 = 0.13). The far team's two
  bounces that ended the point are in a track gap (0:23.92 to 0:25.19; weak WASB peaks, none kept).
- **Rally 3's serve card reads the first serve:** the rally log starts at the first serve (0:02, a fault into the
  net by eye, its landing in a track gap), so the card says "Serve detected · 0:02", then "Good or fault: Can't tell:
  didn't see where it landed". The second serve at 0:10 is found by the page's own-bounce test but is in the log only
  as a hit; the ⓘ names it, and it is not judged. The rally log has no notion of a second serve.
- **Affects:** every point and in/out call on the page and in the app (all are leanings or Can't tell).
- **Status:** open. Version 2's fixes: TrackNetV3 in WASB's gaps (the deciding bounces of rallies 3 and 4 are in
  gaps), contacts typed from the whole-rally fit (the phantom hit on rally 4), and more labelled rallies to
  calibrate P(real).

### 2026-12-08 (session S): version 1.3's point call reads padel's rules, but not what the ball track never had

- **What version 1.3 reads** (`padel.events.calls_v1_3`, beside version 1.1, which stays the page's and the app's
  default): FIP's rules after the rally's last real hit: the hitter's own floor or fence (13(j)), the other side's
  glass or fence before its floor (13(e), 13(f)), a player touched (13(h), 13(i)), the second bounce on one side with
  no hit between (13(b)), walls and fence after a bounce in play (rule 12), and a bounce back on the hitter's side
  read as a return the log does not have. It sets aside logged contacts where the ball's image path does not change
  (turn at most 6 degrees, speed changing by less than half) and contacts at the picture's top edge (60 px of a
  1080-px frame: **an assumption that the video is 1080-p broadcast**, as both matches are). Its confidence is
  P(real), the contact finder's p calibrated on the 5 labelled dev rallies (60 contacts; at most 0.80), times P(side
  or team): **so it can never reach 0.90 on this pipeline's contacts and never calls a point**; it leans or says
  what it did not see.
- **What it cannot read:** a ball that leaves the court after its bounce and is not returned (13(c)); a ball stuck in
  the fence (15(a)); sound (the bounce and the hit are heard on the broadcast); players' reactions; and any deciding
  contact the ball track never had (the track's gaps: Rotterdam 0:28's return and far bounces, Rotterdam 0:21's two
  near bounces, dev 34's net, dev 7's return). A contact typed wrongly is read as typed: Kuwait 0:27's deciding
  volley is in the log as "net" and "other" (the near left player's wrist 0.62 to 0.70 of his box height from the
  ball, beyond the racket rule's 0.35), and after the point the near right player's touch and the ball's bounce at
  the net beside him are in the log as his hits, so version 1.3 still says Can't tell there
  (`docs/point_diagnosis_s.md`).
- **The ball passing a player in the picture is often logged as that player's hit** (6 of the 19 logged hits in the
  labelled dev rallies have no labelled hit); the path test sets aside only those where the ball's path does not
  change (2 of the 6). The others (a ball turning near a player who did not touch it) are read as hits.
- **Within about a metre of the net the side of a bounce can't be read from its pixel:** there 1 m of floor is about
  15 px and 1 cm of height about 0.9 px, so a ball 7 cm up (a frame from its bounce) maps 0.4 m further (Kuwait
  0:27's bounce at the net maps 0.49 m beyond it while it is in front of it). P(side) still comes from the in/out
  call's sigma, which does not include this.
- **Not a clean held-out test:** session P looked at the 12 eval endings by eye before version 1.3 was written; on
  eval it leans right on 6 and wrong on 1, as version 1.1 does.
- **Affects:** the point call shown nowhere by default; docs/point_calls_v1_3.md lists every rally.
- **Status:** open; version 1.1 stays the default (docs/point_calls_v1_3.md says why).

### 2026-12-08 (session S): an app run now cuts a page for every rally; the whole-rally fit may not reach them all

- **What:** the web app's runs (src/scripts/run_clip.py) cut a clip page for every live shot with a rally log
  (build_demo.py --every-rally), not only the 3 longest; the match view can open every rally and names its teams.
  The background whole-rally fit (src/scripts/run_fit.py) keeps its 15-minute limit per rally and takes the longest
  first, so on a long run some rallies show the usual view without the finer flights until it gets to them (or at
  all, if the app stops first). Each page adds about 1 to 2 MB of page data and 5 to 8 MB of video to a run (and
  the hosted mode's 24-hour clean-up deletes them with the run). run_video.py and the demo's 8 clips keep the rule
  of the 3 longest.
- **Status:** by design.

### 2026-12-08 (session P): the point call needs a double bounce the camera sees; 8 of the 12 eval points end otherwise

- **What:** version 1.1's point call reads the contacts after the rally's last racket hit and calls the point only on
  padel's double bounce (two bounces in a row on one side, no hit between, within 2.5 s). Every other ending is left
  at "Can't tell" (a "no call" with its reason) or, where another rule fires, a leaning for a reason that is not the
  real one. On the 12 eval points it was scored on, by eye from full-resolution close-ups of every labelled contact
  after the last hit (`src/demo/qa/p/endings/`, docs/final_report_P.md, item 3b): **4 double bounces** (eval 18, 20, 41,
  67), **3 straight into the glass or the fence before bouncing** (39, 43, 62), **1 likely out over the far glass after
  a bounce** (63), **1 into the net** (86), **no player hit**, **3 can't tell** (45: the label ends the rally 0.2 s
  after the last hit; 65: a scramble at the net; 84: which came first, the glass or the floor, is unclear). Version
  1.1 gives the right reason on 3 of 12 (18, 20, 67), leans the right winner for another reason on 3 (41, 43, 86),
  the wrong winner on 1 (62) and no call on 5.
- **What a later version could read** (not built, nothing tuned): the ball's path standing in for a hidden bounce (a
  ball that comes down steeply after crossing the net and then leaves over the receivers' glass must have bounced);
  a ball that meets the glass or the fence before any bounce on the far side (3 of 12 here); the players slowing to a
  walk as the rally's end. Measured for that last one, from the tracks (0.5 s displacement of each foot point): all
  four players are under 1.5 m/s 2 s after the last labelled hit on 4 of the 11 points measured, but also 2 s after
  16 of the 75 earlier labelled hits of the same rallies (21%): a weak sign on its own. The broadcast never cut
  within 2 s of the last hit (0 of 12; 2.6 to 11.1 s, median 4.9 s).
- **Affects:** the point call (version 1.1 calls no point at 0.90 on eval) and the scouting's winners and errors
  (withheld, since no rally's winner is called).
- **Status:** open.

### 2026-12-08 (session P): the pipeline reads only the picture

- **What:** sound is never used. A first look (`data/scratch_p/sound.py`, docs/final_report_P.md, item 3b): the
  Rotterdam source carries its audio (AAC, commentary and the court); the 8 demo clips as the page serves them and the
  Kuwait window as downloaded carry none. On the 5 labelled dev rallies, 13 of the 19 labelled racket hits have a
  sharp onset (a "click", 1 to 8 kHz) within 2 frames, against 42 to 47% by chance at that many clicks (about 1.4 a
  second); 218 of the 231 clicks have no labelled hit near them (24 of those are near a labelled bounce or wall
  contact). On the spectrograms the court's impacts are audible under the commentary (broadband stripes to 8 kHz),
  and the crowd and the commentator fill the last seconds of each clip looked at (3), from about the point's end.
- **Affects:** nothing today. A later version could use the click's timing to place a hit the picture sees blurred,
  and the crowd's noise as a sign the point has ended, if the broadcast's audio is kept with the video (the app's
  rewrite drops it).
- **Status:** open (not used).

### 2026-12-08 (session P): players' reactions are not used

- **What:** the pipeline does not read how players react after a point. Padel partners touch hands after most
  points, won or lost (seen at the end of eval 18 and 20; at eval 86, the tournament point, the winners drop their
  rackets and embrace), so a touch of hands says a point ended, not who won it; and broadcasts often cut to a close-up
  right after the point, which the live-play filter drops with the rest of the non-live shots.
- **Status:** open (not used).

### 2026-12-08 (session P): YouTube links: whether YouTube lets the hosted app download is not known yet

- **What:** both modes of the web app have the YouTube box since session O: on your own computer (local mode) a part
  of up to 10 minutes, in the hosted app up to 60 seconds; with both times empty the whole video runs if it is within
  the limit. YouTube often refuses downloads from cloud servers. Whether it answers the hosted app on Modal is the
  line `src/scripts/go_live.py` prints on deploy day ("YouTube from the hosted app: works" or "YouTube refused the hosted
  app: <reason>"): **not known yet**. From this Mac it answered (a compilation video, 8 Dec, both modes).
- **Also:** some match videos are not downloadable from some countries: on 7 Dec both match videos this project uses
  (the Rotterdam final and the Kuwait final, beIN SPORTS USA) were refused from this Mac's network in India ("The
  uploader has not made this video available in your country").
- **Never worked around:** no cookies, accounts or proxies. When YouTube refuses, the page gives its reason and
  suggests downloading the part and uploading it.
- **Status:** open until the deploy.

### 2026-12-08 (session P): the pose weights state no licence of their own

- **What:** RTMPose-m (body7, OpenMMLab's ONNX export that rtmlib 0.0.16 loads) states no licence for its weights;
  MMPose's code is Apache-2.0, and four of the seven datasets it was trained on (AI Challenger, MPII, PoseTrack18,
  sub-JHMDB) have research-only terms (SOURCES.md). No licence clearly grants a public server's use.
- **Decided (7 Dec):** the hosted app is a free, non-commercial demo of this case study, with the models credited on
  its pages (docs/GO_LIVE.md). Any commercial use would need pose weights with a stated licence: a new version,
  scored again.
- **Status:** accepted for the submission.

### 2026-12-08 (session P): on other venues the calls beyond the court are weak (from session N)

- **What:** on Premier Padel Madrid P1 (1:10 to 1:40 of the compilation, SOURCES.md) the app found the court on every
  sample (session N's fallback), but **every call abstains**: 15 calls, 10 of them in/out, all leaning in (their
  bounces' event p 0.15 to 0.61); most contacts typed "other"; the clip starts mid-rally, so the logged "serve" is a mid-rally hit (the serve block
  says it looks like a return); one inferred arc climbs to about 7.5 m with no detections. The camera is about twice
  as far as Rotterdam's (focal length 6,140 px against 2,730; 47 m behind the near baseline and 17 m up against 17.5 m
  and 8.2 m), and the pipeline's pixel limits were set at Rotterdam's scale. On the World Padel Tour rally (2:10 to
  2:40) one far player goes unboxed for stretches (4 players on 43% of frames).
- **Affects:** the web app on other venues; nothing scored.
- **Status:** open; nothing was tuned (docs/final_report_N.md, item 3).

### 2026-12-07 (session N): the frozen court fit draws a wrong court on Madrid P1 and passes its own check

- **What:** on Premier Padel Madrid P1's broadcast (a compilation's Madrid point, SOURCES.md), the frozen court fit
  passes its check (median line error 0.2 to 0.4 px) on a court drawn too short: the centre line lies on the real
  centre line and the far service line on the net's white tape, which is more than half the line points, while
  the near service line lies 30 px from any paint. Why it lands there: Madrid's floor is hue 112-113 (the frozen
  range ends at 112) and dims towards the near wall (value 192 at the wall's middle, under 190 at its corners), so
  the floor mask ends near the service line and the near-half guess is too short. This is the 2026-12-02 entry
  below ("the court fit's line error is a self-check, and it can pass a wrong fit") seen on another venue.
- **Evidence:** `src/demo/qa/n/court/madrid_f450_frozen_fit_full.jpg` (not committed; docs/final_report_N.md, item 1).
- **Affects:** the web app on other venues. The app's court fallback (padel.court.fallback, session N) checks each
  painted line on its own and refuses these fits, but it runs only on shots the frozen fit did not find (fewer
  than 90% of samples passing). On the 30 s tested the frozen fit passed 84%, so the fallback ran and replaced
  them with right fits; a Madrid clip where the frozen fit's wrong court passed 90% would be shown wrong.
- **The line-by-line check on the frozen Rotterdam run** (3 ok samples per shot, 137 in all; report N): it
  refuses 3. One is visibly off (shot 34, frame 10413: the near-left corner, hidden by a player, about 80 px out);
  two look right by eye but their far service line is 7.6 px off (shot 30, frame 8491) or missing from the line
  mask (shot 7, frame 1213). So the check is strict at the far end: it can refuse a usable fit, never pass one the
  pooled check refuses.
- **Status:** open. A later version could apply the line-by-line check to every shot in the app's runs (at the
  cost of those few refusals).
- **2026-12-08 (session P): done, in the app's runs only.** With `--court-fallback` (run_clip.py), every frozen
  sample that passed is checked line by line; one with a painted line off paint counts as not ok, and a shot that
  drops under 90% goes to the fallback and is refused if the fallback fails too. Measured on every stored ok sample
  before the change: on the frozen Rotterdam run it refuses 3 of 2,446 (shots 7, 30 and 34 above, one sample each,
  every shot still at 94% or more: **no Rotterdam shot is refused**, and no demo clip's shot falls under 90%); the
  app's reference run keeps 69 of 69; on the Kuwait run, 10 of 340, all on a shot of close-ups already at 36%. The
  frozen pipeline (`run_video.py`'s default) never runs it. Sheet: `src/demo/qa/p/line_check/failed_samples.jpg` (not
  committed); docs/final_report_P.md, item 2.

### 2026-12-07 (session N): the app's court fallback assumes a single-colour floor below the net, seen from behind

- **Assumes:** the main camera behind one end, high up, with the near half of a single-colour court in the lower
  middle of the frame (rows 55-85%, the middle 30% across), where the fallback measures the floor's colour; a
  floor at least 75% as bright there as in that box; a court whose far half is separated from the near half by
  the net's darker band. A grey court (Brussels P2 in the same video) has no colour to measure and is refused; a
  red floor (OpenCV hue near 0, where it wraps) would get a one-sided hue range (none seen so far).
- **Status:** open; on the clips tried it found Madrid's and a WPT court's lines (every line on paint, checked by
  eye) and refused the grey court.

### 2026-12-07 (session N): the app takes only 29.97, 30, 59.94 or 60 fps footage

- **What:** the web app refuses 23.98, 24, 25 and 50 fps video, and says so on the upload page before anyone
  uploads (and in the README). 59.94 and 60 fps footage keeps every other frame.
- **Why:** every limit in the pipeline is counted in frames at 29.97 fps, for example two bounces on one side count
  as a double bounce only within 75 frames (2.5 s) of each other (`padel.events.calls_v1_1.DOUBLE_BOUNCE_MAX_FRAMES`);
  the contact, flight and serve windows are frames too. Nothing was measured at any other rate.
- **Fix, later:** count the limits in seconds, then measure again on labelled footage at each rate before
  accepting it.
- **Status:** open (a known limit, stated up front; not a silent failure).

### 2026-12-07 (session N): the app's time box read "2.10" as 2.1 seconds (fixed)

- **What:** the YouTube box's start and end accepted decimals, so "2.10" to "2.40" (meant as 2 min 10 s to 2 min
  40 s) fetched 2.1 to 2.4 s: 10 frames from the video's opening, which showed another tournament. The run then
  said "no court" (`data/uploads/7413b19f7ce5f447`).
- **Status:** fixed (padel.app_rules.youtube_section): a dot is refused with a request for a colon, and a part
  shorter than the page's shortest clip (6 s) is refused.

### 2026-12-07 (session M): on a short upload the court fit often finds no court, even from the broadcast camera

- **What:** the court stage (`src/scripts/fit_court.py`) starts each run from one "automatic reference": a cold fit
  (no starting homography) on the middle frame of at most 8 main-camera shots, keeping the best. The cold fit
  fails on most broadcast frames: on a 20 s Rotterdam dev cut (540 to 560 s), of 12 frames tried every 20 frames
  (60 to 280) it gave no homography on 7 and a line error of 5 to 25 px on 5 (a pass needs under 4 px); it passes
  on frame 138 (0.70 px), the middle of one shot. A 20 s clip has only 2 main-camera shots, so only 2 middle
  frames are tried. When neither passes, every live shot fails its check and the web app stops with "This app needs the
  broadcast camera behind one end of the court. I couldn't find the court lines in this video." The full
  Rotterdam run had dozens of shots to try, which is why the demo never met it.
- **Found by:** the earlier app's lossy rewrite of every upload (x264 CRF 14). On that 20 s cut it moved pixels by
  0.65 grey levels on average, and the cold fit on frame 138 went from 0.70 px to no fit at all: the run stopped
  at the court. The app now rewrites losslessly (the upload's pixels unchanged; decisions.md, session M), and the
  same cut passes again, but only because frame 138 does.
- **2026-12-08 (session P), what a re-encode costs (session M's item 1):** the same pixels reproduce the demo
  exactly (dev 80's cut through the app: 49 of 49 log events at the same frame; eval 20: 59 of 59; the same calls).
  A lossy re-encode of the same frames (x264 CRF 14) moved a quarter to a third of the events (33 of 49 and 45 of
  59 matched within 2 frames) and flipped calls that sit near a threshold (eval 20's point call lost one of its two
  floor bounces and became no call; dev 80's serve verdict changed), so the app's rewrite is lossless. An upload is
  already some encoder's copy of a broadcast: two copies of the same moment can give different events.
- **Also:** the reference is tried only on "dev" shots by frame index (`src/configs/splits.yaml`, made for the
  Rotterdam video's own timeline), so on an upload longer than 2 minutes the shots between 120 and 240 s (and
  every other 2-minute block) are never tried.
- **Affects:** the web app on short clips (the hosted mode's 60 s limit above all). Not the frozen Rotterdam run.
- **Status:** open; the court stage is part of the frozen pipeline, so the app does not change it. A later version
  could try the cold fit on more frames of each shot before giving up.

### 2026-12-06 (session L): on three demo clips the logged "serve" is the receiver's return

- **What:** the rally builder takes the first racket hit that follows a bounce beside the hitter's feet as the
  serve (`padel.events.serve_calls.find_serve`). A real serve's landing also falls beside the receiver's feet,
  and the receiver hits it 0.4 to 0.5 s later, so on eval 18 (3.80 s), Kuwait 3 (2.14 s) and eval 20 (14.41 s)
  the logged serve is a return. Session L's serve check (`padel.viz.serve_bounce`, display only, bounds chosen
  on dev) finds the ball came over the net in the 2 s before each of those bounces (a racket hit or a fitted
  point on the other half), and on eval 18 and Kuwait 3 the hit it came from was made from behind the service
  line and lands in the diagonal service box: the real serve, 1.4 to 1.6 s earlier. On eval 20 the serve is at
  the clip's first frame (it lands in the diagonal box at 0.77 s), and the score graphic reads 15-15 for the whole
  clip, so session K2's "previous point" (the first 10.7 s) is most likely the start of the same point.
- **Evidence:** `src/demo/qa/l/serve/` (crop sheets before each logged serve, eval 20 at 0 to 3 s and 10 to 16 s,
  the 3 s before eval 20), `data/scratch_l/score_*.jpg` (score graphic crops), `docs/final_report_L.md`.
- **Affects:** the frozen and version 1.1 logs of these shots (start, serve calls, and the first rally's
  contacts); the eval labels were reviewed from the pipeline's proposals, and eval 20's and 18's labelled serve
  is the same return (6126, 4041), so the labels may share the mistake. Nothing is changed: the logs, the
  scores and the labels are frozen.
- **Status:** open; on the page (display only) the serve block says "Server's own bounce: not seen: the ball came
  over the net ...", and the serve found where it lands is shown with the play before the log. A pipeline rule
  ("a rally starts at a serve that follows the server's own bounce") is written up for a later version in
  docs/decisions.md (session L).
- **2026-12-08 (session P), in numbers:** on the 8 demo clips, 3 of the 6 logged serves are a later shot (eval 20)
  or the return (eval 18, Kuwait 3); the page's test of the server's own bounce flags all 3 and passes the 3 real
  ones (Kuwait 15, dev 80, dev 30). The review labels are wrong on both eval clips (eval 20's serve at 6126; eval
  18's at 4041, between the serve and the return). Kept a finding for this submission: the labels and the scores
  stay frozen, so the eval serve figures are softer than they look. The test is on the page, not in the calls.

### 2026-12-06 (session L): the rebuilt rally's filled-in path is often far from the ball

- **What:** the page's "whole rally, rebuilt" view (version 2 preview, display only, behind the "Flights" and
  "Ball path on the video" switches) gives the ball a position on almost every frame of play, solid where a
  detection supports it and dashed where physics and the anchors filled it in. On dev, with every third run of 10
  frames of detections hidden from the solve, the dashed path sits a median 26 px (p90 234 px) from the hidden
  detections: most of the error is where a missed bounce or hit lies inside a gap, which one flight between two
  anchored moments cannot show. Gaps longer than one flight (2.5 s: the ball out of play or lost) are left empty.
- **Assumptions:** one camera, gravity and drag, no spin; each hit is anchored at the hitter's wrist lifted onto
  the vertical plane through their feet (0.5 m); a hit between two hits in a row by one team is inferred by padel's
  logic, at the detection nearest the other team's wrist, else halfway; the serve's own bounce is drawn as a
  vertical drop from 1 m at the bounce point. Heights are uncertain by about half a metre, a high ball's position
  along the court by up to a few metres.
- **Evidence:** `src/demo/qa/l/rebuild_on_video_shot_080.jpg`, the QA table in `docs/final_report_L.md`.
- **Affects:** the rebuilt view only; it is not the default and nothing is scored.
- **Status:** open; it needs the missed contacts (a contact detector, or a search over knot positions in gaps).

### 2026-12-06 (session L): the logs often have one team hitting twice in a row; version 1.2 could not be validated

- **What:** padel's logic says a team never hits the ball twice in a row, but the logs often have two racket hits
  in a row by the same end with nothing logged on the other half between (7 pairs in the 5 labelled dev rallies;
  24 retypes over the dev shots under version 1.2). On dev, most such pairs are not a false hit but a missed one:
  dev 30's 8819 and 8894 and dev 80's 24816 and 24848 are all labelled racket hits, with the other team's hit
  between them missing (near volleys at the net are the ones most often missed). Version 1.2
  (`padel.events.hits_v1_2`: retype the weaker hit of such a pair, and a hit at floor height out of every wrist's
  reach as a floor bounce) raised dev racket precision from 0.68 to 0.76 at no labelled hit lost, but its second
  dev check failed: no logged racket hit in the labelled dev rallies sits on a labelled floor bounce, so it shows
  no more floor bounces (8 of 28 either way), and the user's "ground hits captured as hits" cannot be measured on
  dev. **Assumption** (version 1.2 only): the ball's height is lifted onto the vertical plane through the hitter's
  feet (one camera).
- **Evidence:** `docs/hits_check_dev.md`.
- **Affects:** racket precision and the point calls that read the last hit; version 1.2 is not used, not scored
  and not on the page (`PIPELINE_VERSION = "1.1"`).
- **Status:** open; it needs more dev labels with floor bounces logged as hits, or a hit detector that sees the
  near volleys.

### 2026-12-06 (session L): the serve check measures in box heights and often cannot see the server's bounce

- **Assumption:** sizes are in the server's box height, taken as 1.7 m, so a crouching server's box reads the
  drop and the sideways motion larger. The bounce's court point uses the floor homography (the ball is on the
  floor there); a far bounce a frame off maps further back.
- **What:** the server's own bounce is often not tracked (the ball in the hand is hidden by the body, or it
  bounced before the cut): eval 18's and Kuwait 3's serves, eval 20's and dev 7's at the first frame. There
  the serve is found only where it lands (a hit from behind the service line whose first bounce is in the
  diagonal box), which a groundstroke from the back can also do; it is shown only where it explains a logged
  "serve" that came over the net, or at a clip's first frame. Dev 50's labelled serve (at the shot's first frame)
  is not found by either.
- **Affects:** the page's serve line and the play shown before the log; nothing scored.
- **Status:** open.

### 2026-12-06 (session K3): the whole-rally fit on the side view is checked only where the ball was detected

- **What:** the page's side view and 3D view now draw, by default, session I's whole-rally fit (version 2
  preview, display only, not scored). A flight of it is drawn if it passes the side view's physics checks and its
  path sits within 12 px RMS of its detections. **Assumption:** between detections the path is the model's
  (gravity, drag, no spin, one camera), not something seen; a flight with few detections is confirmed only where
  they are. On dev 30, flight 338 to 356 (9.9 px) has detections only near its start; the rest of its 19 frames
  is unconfirmed, and the checked view's inferred arc for the same frames lies 18.5 m away along the court
  (the page leaves that arc out rather than show the ball jump).
- **Also:** one camera fixes depth along its line of sight to about 0.8 m, so the fit and the checked flights can
  disagree about where along the court the ball is at the same moment (eval 20, frame 839: 4.6 m apart at about
  5 m up). The "ball: near court / far court" label reads the drawn path, so near the net it can be wrong.
- **Evidence:** `src/demo/qa/k3/v2_on_video_shot_080_drawn.jpg`, `..._near-bound.jpg` (dev 80 and 30), the stills
  `src/demo/qa/k3/before_*` and `after_*`, and the QA table in `docs/final_report_K3.md`.
- **Affects:** the page's side view, 3D view and its "ball now" label only; no score, call or log.
- **Status:** open; the "Flights" switch shows the checked flights instead.
- **2026-12-08 (session P), the 3D in numbers:** the whole-rally fit draws the side view and passes the physics
  checks on 76 of 78 flights of eval 20 (session K), but it is display only; the rebuilt every-frame path (session
  L) misses held-out detections on dev by a median 26 px against the 12 px bound a drawn flight must meet, so it is
  a switch, not the default. **The calls use the single flights** (session C3's fit of each stretch of track), of
  which 25 of 54 break a physics check on the demo clips (the side view hides them).

### 2026-12-05 (session K2): a point played before the serve in the same shot is not logged

- **What:** the rally builder makes one rally log per live shot, starting at the serve it finds
  (`padel.events.rally_builder`); anything earlier in the shot is dropped. On eval 20 the clip's first 10.7 s
  are the previous point in full play (racket hits at about 3.0, 4.7, 7.4 and 8.6 s, floor bounces at 0.8 and
  6.1 s), then the ball is passed to the server (12.7 s), who bounces it (14.0 s) and serves (14.5 s). The log
  starts at the serve, so the page's first tag came at 14 s. All those contacts are in the ball track and among
  the pipeline's contact candidates (15 candidates before 11.6 s); none reaches a log.
- **Evidence:** `src/demo/qa/k2/before_first_tag_shot_020.jpg` (one frame per second) and crop sheets of each
  candidate (session K2, `docs/final_report_K2.md`). The other demo clips show only the ball passed to the
  server (eval 18, Kuwait 3), the server getting ready (Kuwait 15, dev 32, 80, 30), or a rally already under way
  at the cut (eval 67, 0.3 s).
- **Affects:** any shot holding more than one point; the eval scores count only the logged rallies.
- **Status:** open; it needs a pipeline change (a rally per serve, or a mid-point rally before the first serve),
  so the frozen pipeline keeps it. The page now says, before the first tag, "Not logged before 13.98 s: the
  previous point, then the ball passed to the server" (display only). **Read again in session L (6 Dec):** the
  score graphic does not change in eval 20 and the 13.98 s bounce came over the net, so the first 14 s are most
  likely the start of the same point (entry above); the page now shows that play from the first frame.

### 2026-12-05 (session J): the frozen point call never read the rally's end

The frozen pipeline's point call (version 1.0) stopped at the first contact its rules read as point-ending and, when play went on, abstained at 0.00 while still showing that overruled verdict's winner (11 of 12 eval leanings), so calls version 1.1 (a fix after the freeze, `docs/results/eval_v1_1.md`) judges the contacts after the last racket hit with padel's double bounce and says "no call" without evidence; it still calls no point at 0.90 (it leans right on 6 of 12 eval rallies, no call on 5), and its eval figures are not a clean held-out test.

### 2026-12-05 (session I): the 3D camera sits up to 10 px off the court fit at the near corners

- **What:** the pinhole camera recovered from each floor homography
  (square pixels, zero skew, principal point at the image centre) does not
  reproduce that homography exactly. At the court's four corners, over every
  camera sample of the demo clips, it is off the homography's lines by a
  median 1.8 to 2.1 px on the Rotterdam clips (95th percentile 5 to 6 px,
  worst 6 to 10 px, at a near corner) and 0.3 to 0.4 px on the Kuwait clips.
- **Seen in:** the page's 3D view, whose "broadcast camera" projects
  through these cameras: its court lies on the video's lines by eye
  (`src/demo/qa/i/view3d_broadcast_on_video_shot_067_0322.jpg`), a few pixels off
  near the camera.
- **Affects:** every 3D output that uses the camera (flights, heights at the
  net), most near the near baseline; G's check put the net tape within
  1.5 px, so the middle of the court is fine. No score changes.
- **Status:** open. Version 2's first item (one full camera per shot from the
  net tape and the glass tops as well as the floor lines) would fit the
  principal point too.

### 2026-12-05 (session I): no display rule found that shows more of the ball without more false circles

- **What:** two ways to put the ring on more frames were tried on the dev
  clips (30, 32, 80) and turned down, so the ring stays under 60% of the
  frames on every Rotterdam clip (session H3's entry below). Keeping a
  detection at a logged contact (the fix proposed for eval shot 67, frame
  285) added rings that were off the ball in about 9 of 30 crops. Joining
  two runs across a gap of up to 12 frames put the dimmed ring on a player's
  body or the crowd in most of about 78 bridged frames: where the track
  loses the ball for that long, the ball is usually hidden.
- **Why it cannot be fixed in the drawing:** the frames without a ring are
  mostly in gaps of more than 12 frames with no track point at all; every
  frame with any track point is only 43% of dev 30 and 58% of dev 32.
- **Evidence:** `src/demo/qa/i/dev_added_contacts.jpg`,
  `src/demo/qa/i/dev_added_gap12.jpg`, docs/decisions.md (session I).
- **Affects:** what the page and the videos show; no score.
- **Status:** open. Version 2: more detections (TrackNetV3 as a second
  opinion in WASB's gaps, or a ball model trained on padel).

### 2026-12-05 (session I): the ring blinks off in short gaps, and the off-ball measure is coarse

- **What:** session H3's dimmed ring through a gap of 1 to 3 frames sat off
  the ball in 8 of 32 such frames on the dev clips, against 3 of 75 crops of
  rings on a detection. The detections either side of a gap often jump
  between the ball and its ghost (the broadcast's doubled image), so the
  path smoothed between them misses both. The ring is now drawn only on
  frames with a detection (`RING_IN_GAPS = False` in
  `padel.viz.ball_track`); the trail still runs through the gap.
- **Cost:** the ring blinks off 11 to 32 times a minute, for 1 to 3 frames
  each, so it comes up more often per rally than before G (eval 18: 36
  appearances for 17 racket hits; before G 18; H3 29). Ring share falls by
  0.6 to 2.9 points (eval 20 48.8%, 18 55.9%, 67 51.7%).
- **The measure:** by my eye on 80-crop sheets (G's method, eval clips,
  unclear crops in brackets), seconds per minute off the ball before G /
  H3 / now: eval 20 4.8 (10.1) / 1.7 (6.4) / 0.8 (4.9); eval 18 3.3 (6.1) /
  1.8 (4.5) / 0.4 (3.1); eval 67 2.2 (6.5) / 2.3 (4.2) / 1.2 (4.7). With the
  gap ring, eval 67 was not below before G on this larger sample (H3's own
  40-crop sheets said 1.7 against 3.3): one crop moves a figure by about
  0.4 s per minute, so differences under 1 s per minute are not resolved.
  Eval 67 now misses the brief's half-of-before-G target (1.1) by 0.1.
- **Evidence:** `src/demo/qa/i/dev_dim_rings.jpg`, `src/demo/qa/i/dev_full_rings.jpg`,
  `src/demo/qa/i/shot_0{20,18,67}_ring_{before,after}.jpg` (with the gap ring),
  `src/demo/qa/i/nogap/shot_0{20,18,67}_ring_after.jpg` (without).
- **Affects:** what the page and the videos show; no score. Eval shot 67,
  frame 285 now shows no ring (H3: a dimmed point 38 px from the ball).
- **Status:** `RING_IN_GAPS = True` brings back H3's ring. A labelled ball
  position on each sampled ring frame would replace the by-eye measure.

### 2026-12-05 (session I): body contacts are no longer tagged

- **What:** the six body contacts in the demo clips are logged with kind
  "other", and racket hits follow every one in the same rally, though a ball
  hitting a player ends the point. They are now hidden with the untyped
  contacts (`padel.viz.tags.FAMILY`); "all contacts" shows them.
- **Affects:** the page's and the videos' tags only; no score.
- **Status:** a body contact the pipeline gets right is hidden too. The
  typing of body contacts was never scored on its own.

### 2026-12-04 (session H3): the ring is on screen more, but under 60% of the frames on every Rotterdam clip

- **What:** the default ball drawing is now "track" (`padel.viz.ball_track`):
  a ring on every run of 4 or more consistent detections. The ring shows on
  51%, 57% and 54% of the frames of eval shots 20, 18 and 67, 49%, 58% and
  30% of dev 32, 80 and 30, and 68% and 76% of Kuwait 3 and 15. The brief's
  60% is missed on all six Rotterdam clips: the track's own detections
  cover only 37 to 64% of their frames, and a ring carried past a run's end
  sat off the ball in about 56 of 66 dev crops, so it was turned off.
- **Off the ball:** by eye on the eval crop sheets, 0.8, 0.9 and 1.7 s per
  minute on shots 20, 18 and 67 (3.2, 3.5, 3.4 counting unclear crops as
  off), against 6.1, 5.2 and 3.3 before session G. Shot 67 misses the
  brief's half-of-before-G target (1.65) by one crop of 38. G and H's
  stricter drawing was 0.6 to 1.7 s per minute on a ring shown about half
  as often.
- **ASSUMPTION:** a detection that lands within 25 px (or 0.6 of the ball's
  speed per frame) of where the last two predict it is the same ball. A
  false point near the ball's path can join a run; a bounce or hit breaks
  one, and a new run starts there.
- **A bounce detection can be dropped as a jump.** On eval shot 67 the
  detection at the logged floor bounce (frame 285) lies 51 px from the
  straight line through the two before it, and the next one is back on
  that line, so it is dropped; the ring there is a dimmed point between its
  neighbours, about 38 px from the ball, for one frame. Found on an eval
  still, so the rule was not changed in session H3 (that would be tuning
  on eval); the fix to try on dev is never to drop a detection at a logged
  contact (tried in session I on the dev clips: it added more false circles
  than real ball, so it is not used; entry above).
- **Rally-end tags cannot name their rule:** the rally log's outcome reason
  is "play continues after frame N, which the rules read as point-ending",
  so the "Point" tag says who it leans to, not "double bounce" or "mesh
  after a bounce". (Session J: calls version 1.1's point tag names its rule;
  see the session J entry.)
- **Evidence:** `src/demo/qa/h3/clean_ball_qa.json`,
  `src/demo/qa/h3/shot_0{20,18,67}_ring_after.jpg`,
  `src/demo/qa/h3/shot_0{30,32,80}_ring_dim_{gap,end}.jpg`,
  `src/demo/qa/h3/shot_0{67,20}_before_after_*.jpg`, `docs/final_report_H3.md`.
- **Affects:** what the page and the videos show; no score.
- **Status:** open. Version 2 tracks the ball by whole flight pieces.

### 2026-12-04 (session H): bend cuts rarely fire; the clean ball still shows on only 18 to 44% of a clip's frames

- **What:** session H cuts a piece where its path bends when one quadratic
  cannot fit it, and lets the curve gate's RMS limit grow with speed (the
  larger of 5 px and a quarter of the median speed in px per frame, at most
  10 px). The ring now shows on 22% (eval shot 20), 40% (18), 29% (67), 32%
  and 44% (Kuwait 3 and 15), 27%, 39% and 18% (dev 32, 80, 30) of the
  frames; 6 of 8 are still under 40%. **Bend cuts fired only 3 times** in
  the 8 clips; most of the gain is the speed-scaled limit. Eval shot 67,
  frames 285 to 332, is still hidden: the bend at frame 300 is found, but
  the 9 detections before it sit 10 to 13 px off any quadratic.
- **The ring is off the ball a little more often**, because it is on screen
  more: by eye on the eval crop sheets, 1.1, 1.8 and 1.4 s per minute off
  the ball on shots 20, 18 and 67 (G: 0.6, 1.7, 0.9), or 2.3, 4.8 and 2.8
  counting every unclear crop as off (G: 1.5, 5.0, 3.2). About three "off"
  crops per sheet cannot resolve differences this small.
- **ASSUMPTION:** a fast ball's detections lead it, so a larger RMS is
  allowed on fast pieces (`padel.viz.ball_pieces.rms_limit`). A fast piece
  of something else that moves fast (a racket head) could pass as well;
  none was seen on the crop sheets.
- **Evidence:** `src/demo/qa/h/clean_ball_qa.json`, `src/demo/qa/h/shot_0{20,18,67}_ring_after.jpg`,
  `src/demo/qa/h/shot_0{30,32,80,20,18,67}_ring_added.jpg` (only the ring frames
  H adds), `docs/final_report_H.md`.
- **Affects:** what the page and the videos show; no score.
- **Status:** open. Version 2 tracks the ball by whole flight pieces.

### 2026-12-04 (session H): 12 drawn side-view flights start in mid-air

- **What:** flights that fail only "starts away from a contact" are now
  drawn, with a hollow circle at their first point: 12 on the 8 demo clips.
  They start where C3 cut a track segment at a contact candidate that the
  rally log later dropped, so the part of the flight between the real
  contact and the circle is missing from the side view. Passing the other
  checks does not prove their depth is right (the one-camera problem in the
  entry below).
- **Evidence:** `src/demo/qa/h/side_shot_0{20,18,67}_h.png`; per clip counts in
  `docs/final_report_H.md`.
- **Affects:** the side view and its deck still only; no score.
- **Status:** open. `SHOW_MIDAIR_STARTS = False` in `padel.viz.side_view`
  hides them again.

### 2026-12-04 (session G): two thirds of the fitted flights break physics as drawn

- **What:** of the 54 fitted 3D flights E's side view drew on the 8 demo
  clips, 37 fail at least one of session G's checks and are now hidden: 23
  start more than 2 frames from any logged contact (12 fail only that), 19
  start or go behind the glass (11 start behind the near glass, 1 goes
  behind it; 4 start behind the far glass, 3 go behind it), 4 pass under the
  net, 3 leave through a side wall or over a wall top (a flight can fail
  more than one). 17 are drawn (session H: 29, drawing the 12 that fail only
  the start check, marked). This is the one-camera depth problem: a fit can slide a
  flight along the camera's line of sight, under the net or behind the
  glass, and still match the pixels.
- **Inferred arcs** (the flight joining two asserted contacts where the
  track was lost) are drawn on 10 gaps, and one more was rejected (a 12.5 m
  lob between two hits 3 s apart, most likely across a missed bounce). They
  assume the two contacts are real and that nothing touched the ball in
  between; a hit's height is a wrist lifted onto the foot's plane (reads 10
  to 20% low), else 1 m.
- **Evidence:** `src/demo/qa/g/side_view_qa.json`, `src/demo/qa/g/side_shot_0{20,18,67}_{before,after}.png`.
- **Affects:** the side view and its deck still only; F's speed and height
  labels are shown on drawn flights only; no score uses any of it.
- **Status:** open. Version 2 solves each rally as one physics problem
  anchored at its contacts, with the net and walls as limits.

### 2026-12-04 (session G): the clean ball is on screen for only 14 to 43% of a clip's frames

- **What:** the demo now draws the ball only on track pieces that pass every
  gate (`padel.viz.ball_pieces`: 8 detected frames, 60% of the piece
  detected, the fitted curve within 5 px RMS, more than 12 px of movement,
  no start on a player's head or feet). On the 8 demo clips the ring shows
  on 14% (eval shot 20), 37% (18), 28% (67), 32% and 43% (Kuwait 3 and 15),
  21%, 36% and 16% (dev 32, 80, 30) of the frames; 7 of 8 are under the 40%
  the brief asked to flag. Before, a ring sat on 43 to 88% of the frames,
  wherever the track had a point. Most hidden pieces fail "fewer than 8
  detected frames" (the rally log's many contact candidates cut the track
  short) or "off its fitted curve" (5 to 10 px on fast balls, where WASB's
  point leads the ball). Where the log misses a contact, a long piece of
  real ball spans the turn and fails the curve gate whole: eval shot 67,
  frames 285 to 332 (42 detected, 74 px RMS) are hidden.
- **Evidence:** `src/demo/qa/g/clean_ball_qa.json`, the crop sheets
  `src/demo/qa/g/shot_0{20,18,67}_ring_{before,after}.jpg`, `docs/final_report_G.md`.
- **Affects:** what the page and the videos show; no score (the hidden
  pieces stay in the track every score was computed from). The gates were
  not loosened to raise the share; the "raw detections" switch shows every
  point.
- **Status:** open, by design for now. Session H raised it to 18 to 44%
  (the entry above). Version 2 tracks the ball by whole flight pieces
  instead (`README.md`, "Version 2").

### 2026-12-04 (session G): the clean ring is still off the ball now and then

- **What:** judged by eye on 115 crops from the three eval clips (every k-th
  frame with a ring), the ring sat off the ball on 8 (all dimmed frames,
  where no detection is on the curve) and 15 were unclear (mostly a lob
  seen against the crowd); before, on 14 of 118 crops, with 11 unclear.
  In time: about 0.6 to 1.7 seconds per minute off the ball after, against
  3.3 to 6.1 before (more if every unclear crop is off). These are a
  person's looks at stills, not a labelled measure.
- **Also:** a piece's 3D flight behind the glass is only noted
  (`reflection_note`), never hidden, because today's fits also put true
  flights there; the brief's "mirror of a stronger piece" test cannot fire
  inside one track (one point per frame). Every logged floor contact gets a
  floor ellipse, the same set as the minimap and the event panel, so false
  floor candidates on the far half get one too.
- **Status:** open; display only.

### 2026-12-03 (session F): most missed bounces are lost in the ball stage, where TrackNetV3 sees them

- **What:** of the 94 eval bounces added on the second look (the ones the
  review never proposed), 52 never reach a contact candidate: 29 have no
  WASB peak within 30 px and ±1 frame of the labelled ball, 23 had a peak
  but the final track was elsewhere; 19 more were in the track with no
  candidate within ±3 frames. TrackNetV3 had a peak at 93 of the 94 and at
  28 of the 29 WASB missed. Dev the same (22 added: WASB 17, TrackNetV3 21).
- **Evidence:** `docs/results/bounce_funnel_eval.md` ("added" columns),
  `docs/results/error_analysis.md`, `docs/figures/errors_added_lost_at_wasb_peak.jpg`.
- **Affects:** bounce recall (7% asserted, 34% every candidate on eval), and
  every call that needs the bounce.
- **Status:** open; the pipeline is frozen. WASB was chosen without a
  labelled bake-off (CLAUDE.md); "Next" puts TrackNetV3 back in.
  *2026-12-09 (session U, added by Y):* tried on dev as version 1.4: the bounces reach the track, but the contact
  stage then adds as many false bounces as real ones, so the ball stage is no longer where most dev bounces are lost
  (Known failures, 2026-12-09).

### 2026-12-03 (session F): the side view's speed and height rest on first-order uncertainties

- **What:** each flight's speed just after its contact and its highest point
  are shown only where the fit's relative uncertainty is under 15%. The fit
  stores each parameter's standard deviation but not their correlations, so
  the uncertainty treats them as independent, and the height's uncertainty
  uses the drag-free derivative (d top / d vz = t). Both numbers rest on one
  camera, which fixes depth along its line of sight only to about 0.8 m;
  the speed is the fitted speed at the first frame after the contact.
- **Affects:** the labels on the page's side view and the deck still; no
  score uses them. Over Rotterdam's 185 good flights, 104 of 145 speeds and
  148 of 185 heights are shown.
- **Status:** an assumption, said in `padel.viz.overlay_data` and here.

### 2026-12-03 (session F): at the fastest frames WASB's point can lead the ball

- **What:** the frame-sync check on the new eval demo clip (shot 67) found
  the cut clip frame-exact against the source (offset 0 on six mid-clip
  frames), but on the fastest frames WASB's peak lies ahead of the ball
  along its path by about 25 px at 1080p (clip frames 285 and 475), where
  TrackNetV3's lies between the two frames' balls.
- **Evidence:** `src/demo/qa/f/sync_check_shot_067.jpg` (not committed; QA).
- **Affects:** the drawn ball at speed, and contact frames by up to a frame
  (inside the scorer's ±3).
- **Status:** open; not measured beyond this clip.

### 2026-12-03 (session F): hits are counted for the far team only on the new demo clip

- **What:** on eval shot 67 the page's rally-stats line reads "hits A 6,
  B 0" at 0:22 (clip frame 687), while the near team (B) plainly plays the
  lob drawn at that frame: hits on the near half are typed otherwise or
  attributed to the far team. The same far-half bias as the false bounces.
- **Affects:** the rally-stats line and per-team hit counts in scouting.
- **Status:** open.

### 2026-12-03 (session E): at the frozen threshold every call abstains

- **What:** a call's logged confidence is its own confidence times P(real)
  of its bounce or serve, and the dev-fitted contact step rarely gives a
  bounce P(real) near 1, so no in/out, serve or outcome call reaches 0.90.
  On eval 0 of 35 calls are made; answering each by its leaning, 63% are
  right. Given that the bounce is real, the in/out geometry is overconfident
  instead: 25 in/out calls at about 1.00 confidence are right on 64%.
- **Evidence:** `docs/results/eval.md` (coverage and reliability tables, both
  confidences); dev the same (0 of 21 calls made).
- **Affects:** every officiating call; the product, as frozen, proposes and
  defers rather than decides.
- **Status:** open; not changed after the freeze. "Next" in
  `docs/final_report.md` says what would change. Session F: the in/out
  numbers above compared with answers that meant the service line, so in/out
  is no longer scored against them; the serve calls still all abstain (0 of
  8 eval calls made).

### 2026-12-03 (session E): the surface type is the weakest stage

- **What:** every labelled eval bounce had a contact candidate within 3
  frames, but 44 of 97 were typed wrong: 19 left "other" by the image rules,
  7 floor and glass confused near the camera, 12 removed by the physical
  rules (7 one-bounce, 5 one-swing after being typed a hit), 5 taken for a
  hit. Where a good 3D flight fit chose the type it is right on 15 of 17;
  where the image rules chose, 33 of 65. Glass is worst (14 of 36).
- **Evidence:** `docs/results/error_analysis.md`, `docs/results/bounce_funnel_eval.md`,
  crop strips `docs/figures/errors_*.jpg`.
- **Affects:** bounce detection by surface, in/out (a mistyped bounce gets no
  in/out call), double bounce, the far-bounce search.
- **Status:** open.

### 2026-12-03 (session E): false bounces pile up on the far half, some on reflections

- **What:** of the 118 logged bounce-typed candidates on eval that match no
  label, 114 the reviewer called "not a contact", and 86 are on the far half.
  A flight-free mirror test puts 11 of the 291 eval proposals answered "not a
  contact" on a reflection, 10 of them in the far back glass (shot 18 and 67
  most); C3's reflection removal caught none of them (it needs a fitted
  flight beside the reflection).
- **Evidence:** `docs/results/error_analysis.md`, `docs/figures/errors_reflection.jpg`.
- **Affects:** bounce precision among all candidates (32%); the minimap and
  event log of the far half. The same on another match: on the Kuwait window
  four wall contacts fire within a few frames on a ball at the far back fence
  (shot 15, frame 3653), and shot 3 counts 7 far bounces against 1 near after
  14 s.
- **Status:** open.

### 2026-12-03 (session E): the serve finder finds few serves

- **What:** 2 of 14 labelled eval serves (3 of 5 dev) were paired with a
  logged serve. The rule needs a seen self-bounce beside the server and a
  low hit.
- **Affects:** every serve check; the scouting groups that need serves.
- **Status:** open.

### 2026-12-03 (session E): on another match the camera stage stopped on a court fit no camera can produce

- **What:** on the Kuwait window a court sample marked ok had a homography
  that no pinhole camera with the principal point at the image centre
  produces (1/f^2 <= 0), and `src/scripts/build_cameras.py` raised and stopped
  the run. Such a sample now gets no camera (a commit after the freeze; the
  46 Rotterdam camera files are unchanged, checked by re-running the stage
  into a copy of `data/derived/`). It also says the court fit's ok flag
  passes some impossible fits on footage nobody checked.
- **Affects:** another video's cameras, flights and wall contacts in the
  affected samples.
- **Status:** fixed for the crash; the court fit's self-check is still weak
  on unseen footage.

### 2026-12-03 (session E): the demo clips include an eval shot the reviewer skipped

- **What:** the fixed clip rule (`padel.viz.clips`, pre-label live shots with
  a good court fit, longest first) picks eval shot 47, which is labelled live
  play but was skipped in the rally review as "not a live point". The rule
  was not changed to drop it.
- **Affects:** one of the page's three eval clips.
- **Status:** fixed 2026-12-03 (session F): the rule now leaves out every
  shot the reviewer marked as not a live point (rally skipped, or shot label
  not live); the eval clips are shots 20, 18 and 67.

### 2026-12-02 (session D2, added by E): the demo page has only run in node

- **What:** the page's script has been run in node with a fake DOM on the
  real data, never in a real browser; overlay alignment in Chrome and Safari
  is unchecked by the sessions (the user opens it before submitting).
- **2026-12-08 (session P):** since session J the page also runs in headless Chrome (playback, stills, console
  errors); sessions O and P loaded every clip and switch at three widths with no console error. Safari is still
  unchecked.
- **Status:** open.

### 2026-12-02 (session D, added by E): non-floor contacts used to carry a floor point

- **What:** before C4, a racket, net or "other" contact's `court_m` was the
  homography of a ball in the air ((2.59, 37.16) m on dev shot 80). C4 made it
  null unless the flight or a wall places it in 3D; logs before C4 have the
  old values.
- **Status:** fixed (C4).

### 2026-12-02 (session D, added by E): the demo's scouting panel is match-wide

- **What:** the scouting panel on the page covers all live shots of the
  highlights (dev and eval), not the clip being played.
- **Status:** accepted; the page says so.

### 2026-12-02 (sessions D and D2, added by E): runs of floor contacts and a serve leaning FAULT on the demo clips

- **What:** D2 saw floor contacts in runs a few frames apart along one flight
  (dev shot 80, 24613-24626; shot 30, 8882-8895 and 9016-9032) and serves
  leaning FAULT (0.98, 0.99) because an unseen bounce counted 0.5. E1's
  physical rules and the "not seen" abstention fixed most of both: two
  contacts of shot 80's run remain (24613 and 24626, 13 frames apart), and
  on eval the one-bounce rule removed 7 real floor bounces while removing 21
  false or duplicate ones (`docs/results/error_analysis.md`). D also saw
  floor bounces placed outside the side walls (shots 30 and 32); C4's
  side-wall retype handles those (2 of its 7 eval retypes were real glass
  contacts, 5 not contacts at all).
- **Status:** mostly fixed; the remaining cases are above.

### 2026-12-02 (session E1): the one-bounce and one-swing rules keep one by a rank, and leave longer runs

- **What:** two floor contacts under 12 frames apart with no hit between, or
  two hits by one team under 15 frames apart with nothing on the other half
  between, are not both kept (padel.events.physical_rules). The kept one is
  chosen by a rank (flight fit, then rally structure or wrist swing, then
  candidate strength), which can pick the wrong frame of a pair. A run longer
  than the window can keep two: dev shot 80 keeps 24613 (far) and 24626
  (near), 13 frames apart, of D2's four-contact run along one flight. A hit
  between two floor contacts keeps both (dev shot 30, 8886 and 8895, with
  C3's racket hit at 8894).
- **Evidence:** on the 25 dev rally logs, floor contacts near 76 to 52 and
  far 45 to 35, hits near 43 to 38 and far 137 to 87 (docs/e1_report.md).
  These are counts, not accuracy.
- **Affects:** bounce and hit counts, in/out calls, the serve finder (dev
  shot 77's serve, found before through a rising-ball "bounce" at 23595, is no
  longer proposed: the rule keeps the flight's floor at 23591, where the ball
  arrives too fast for the self-bounce test).
- **Status:** open; the review's answers say how many retyped contacts were real.

### 2026-12-02 (session E1): a section download from YouTube hides its first frames with an edit list

- **What:** yt-dlp's `--download-sections "*60-240"` copied whole GOPs, so the
  Kuwait file starts at the keyframe before 60 s and hides 69 frames with an
  edit list. OpenCV reported 5,464 frames and decoded 5,395; the pipeline
  takes the frame count from the container (`padel.io.video.video_info`), and
  `detect_shots.py` stops when the two disagree.
- **Status:** worked around: `src/scripts/download.py --kuwait` rewrites the window
  losslessly (x264 `-qp 0`), and checks that the counts agree.
  `src/scripts/run_video.py` assumes any video it is given has been made the same
  way.
- **2026-12-08 (session P):** the web app rewrites every upload the same way (lossless, 29.97 fps; session M).

### 2026-12-02 (session E1): the shot features need at least 5 main-camera shots in one cluster

- **What:** `src/scripts/shot_features.py` finds the main camera as the best of the
  k-means clusters (8 clusters) holding at least 5 shots
  (`padel.shots.prelabel.MIN_MAIN_CLUSTER_SHOTS`). A smoke run on the first
  8 shots of the Rotterdam video (frames 0-1387, dev) stopped there with
  `ValueError: max() arg is an empty sequence`: no cluster had 5 shots.
- **Affects:** `src/scripts/run_video.py` on a short video. The Kuwait window (3
  minutes) should hold enough shots (Rotterdam has about 6 shots a minute,
  half of them live), but this was not checked.
- **Status:** worked around 2026-12-04 (session G), for the local app: with
  fewer than 8 shots or no cluster of 5, the main camera is the shot most
  like the wide-view prompt and every shot within 0.80 cosine of it
  (`prelabel.main_camera_by_prompt`). It is a weaker rule, never tested
  against labels: one odd wide shot (a crowd panorama) could become "the
  main camera" of a short clip. Rotterdam and Kuwait cluster as before
  (checked equal on Rotterdam).

### 2026-12-02 (session E1): another video's live shots and demo clips rest on weaker rules

- **What:** for a video other than Rotterdam, `src/scripts/run_video.py` takes the
  live shots from the zero-shot pre-label rule (the dev-trained shot
  classifier is not saved as a model to apply elsewhere), and its demo clips
  need a court fit whose own check passes on 90% of the shot's samples instead
  of a visual verdict (nobody looked). The court fit's self-check can pass a
  wrong fit (entry below, 2026-12-02).
- **Status:** accepted for a demo of unseen footage; no accuracy is claimed there.

### 2026-12-02 (session E1): a server's lifted front foot is judged as if it stood on the floor

- **What:** the serve's front foot is the ankle nearer the net, placed by the
  camera on a plane 8 cm above the floor. A foot lifted in the step into the
  serve maps further from the camera than it is. On dev shot 80 (24430) the
  front foot is in the air over the service line at the hit and the call
  leans NO at 0.87; one camera cannot tell a raised foot from a planted one.
- **Status:** open; it abstains at the 0.9 bar.

### 2026-12-02 (session C4): far-side floor bounces are still mostly missing

- **What:** on dev rally logs, far floor contacts went from 44 to 48 (near:
  84). The rally-structure search (padel.events.far_bounces) found 4 far
  bounces on dev rallies (1 on eval, 2 on straddling shots). Of the 45 dev
  windows that needed one (a far hit with no far floor contact before it and
  no volley seen), 19 never show the ball on the far floor in the image: the
  floor point runs out to 40-57 m and back, lobs the far player took in the
  air, so mostly no bounce is missing there; in most others the track has
  no detection at the bounce (the ball lost near the far floor or against
  the far glass), or the window's far hit is false.
- **Evidence:** `data/qa/events/c4/counts_per_half.csv`, `topview_dev.jpg`,
  `far_bounces_dev.jpg`; dev examples in docs/day2_report_C4.md.
- **Affects:** far in/out calls and far double bounces stay rare; the review
  has to add most far bounces.
- **Status:** open. The search runs for the far half only.

### 2026-12-02 (session C4): the rally-structure windows rest on unreliable hits

- **What:** each window ends at a far hit by C2's rules, and C2 over-counts
  far hits (145 against 42 near on dev, before C4). A false far hit makes a
  window where no bounce is due (dev shot 80, frames 24816-24848: the "hit"
  at 24848 is a still false point); a missed near hit merges two exchanges
  (the window then starts at the earlier far hit). Hits within 15 frames are
  merged as one swing.
- **Affects:** which windows are searched; a false window can only add a
  bounce where the kick also passes (5 to 30 m/s, rising after).
- **Status:** open.

### 2026-12-02 (session C4): near floor contacts are duplicated

- **What:** 23 of the 84 near floor contacts on dev rallies sit within 8
  frames of another near floor contact on the same half (for example dev
  shot 32, frames 9372, 9376 and 9380). A ball cannot bounce twice in a
  quarter of a second; these are the near back glass and the floor typed
  alike (C2's note) or two candidates on one bounce.
- **Affects:** the near/far balance (the near count is inflated as well as
  the far count being short), near in/out calls, double-bounce outcomes.
- **Status:** open.

### 2026-12-02 (session C4): far floor points cluster on and beyond the far baseline

- **What:** the top views show many far floor contacts at y 19.5 to 21 m
  (dev shots 11, 34, 50, 58, 72). A ball a frame from its bounce is above the
  floor and maps beyond it; a far back-glass contact typed floor maps there
  too. One of C4's own bounces (dev shot 80, frame 24798, y 20.05 m) may be
  the glass contact right after a deep bounce: there both fall inside one
  3-frame window.
- **Affects:** far in/out calls near the baseline, the most common far bounce.
- **Status:** open; their sigma is honest about the frame error (one frame
  of image speed), not about the glass/floor confusion.

### 2026-12-02 (session C4): shot 32's real serve is no longer proposed

- **What:** C3 proposed dev shot 32's serve (hit 9227). It was found because
  the old track jumped to a fixed false spot (1124, 145) three frames after
  the hit, which made the ball seem to turn at 9227. C4 removes fixed spots;
  the real ball after the serve has only weak, broken detections (runs of 2
  frames), so no hit candidate exists and the serve is missed.
- **Affects:** dev shot 32 (a demo clip) now logs "no serve seen".
- **Status:** open; the review adds it.

### 2026-12-02 (session C4): serve self-bounces are often seen only from the bounce on

- **What:** before a serve the ball is in the server's hand or falling
  beside the body, and the track often starts at the bounce itself, rising
  (dev shot 32 from 9216, shot 27 from 8083). No candidate is found at the
  bounce (C2's windows need 3 frames before it), so the serve rule has no
  self-bounce.
- **Affects:** serve proposals (13 of 46 shots after C4).
- **Status:** open.

### 2026-12-02 (session C4): a false detection on the net band is not removed

- **What:** dev shot 32, frames 9736-9737: a white spot on the net's bottom
  band (score 0.48) beat the real ball 35 px away (0.32). It fires in 3
  frames of the shot, so it is not a fixed spot.
- **Status:** open; a rule against the net band would drop real balls crossing it.

### 2026-12-02 (session C4): the still-point rules drop some real balls

- **What:** fixed spots and isolated still runs are removed from the track
  (padel.ball.track). On dev 183 of 6,103 detections went; of 16 removed
  runs checked by eye, one (dev shot 32, frame 9481) looked like a slow real
  ball, and others were real balls held or resting (in a hand, at the net),
  which are not in play.
- **Status:** accepted; the rules are narrow on purpose (runs next to a jump
  are kept).

### 2026-12-02 (session C4): the court-jump check needs a still picture and trusts the first sample

- **What:** padel.court.jumps flags a fit whose court lines move by more than
  20 px (median over the landmarks) while the image moves by at most 4 px.
  A wrong fit during a pan or zoom is not caught, and the first ok sample of
  a shot is the first anchor, so a shot that starts with a wrong fit would
  flag the right ones after it. The players of a changed shot need
  `src/scripts/run_players_assign.py` again (pose), which `build_review.py`
  does not run.
- **Evidence:** over the 46 live shots it flagged dev shot 30 (9071-9121) and
  shot 25 (7669) only; `data/qa/events/c4/court_jumps/`.
- **Status:** accepted for this clip.

### 2026-12-02 (session C3): a floor bounce and a racket contact further along the same ray fit the pixels alike

- **What:** the brief's sanity check, "bounce heights from the free fits should
  be close to 0", does not hold and cannot be read as asked. At the 6 dev
  contacts fitted as floor bounces where the free (racket) type also fitted
  validly, the free point sat at 0.14 to 1.37 m (median 0.69 m), always at
  the nearest player's foot y: the hitter prior (0.75 m) sets the free point's
  depth, and along the camera's ray the pixels do not. The free fit cost about
  3 more in score than the floor fit, about its extra parameter's penalty.
- **Meaning:** between floor and racket the joint fit's choice rests mostly on
  the parameter penalty and C2's rule type (the prior), not on the pixels;
  the physics checks and the hitter rules (reach, wrist) do the rest. The
  floor point itself is well placed only if the contact really is a bounce.
- **Status:** open; data/qa/events/c3/ and docs/results/flight_sanity_dev.md.

### 2026-12-02 (session C3): the flight's contact type is no better than C2's rules where they disagree

- **What:** a joint flight fit types a contact by the plane that explains the
  frames best (padel.ball.contact_fit). Checked by eye on the 13 dev
  candidates where a good fit and C2's rules named different surfaces
  (`data/scratch_c3/disagree2*.jpg` while developing, not kept): the fit looked
  right about 3 times (for example shot 34, frame 10101, a forehand the rules
  called floor), the rules about 4 times (shot 80, frame 24752, a far hit the
  fit put on the far glass; shot 80, frame 24613, a ball by the net the fit put
  on the near back mesh at 3.8 m, a depth error), and 6 were unclear.
- **Mitigation:** the flight's answer is used only where it names the same
  surface family as the rules, or where the rules said "other"; elsewhere the
  rules' answer stays with a note ("the flight fit says ..."). Before two
  further rules (the hitter's reach, a wrist near the hit) the free type also
  won by default wherever the plane types failed their physics checks.
- **Affects:** 178 of 1,524 candidates use the flight's answer, 1,346 keep the
  rules'. Not measured against labels.
- **Status:** open; the reviewed contacts will show which is right more often.

### 2026-12-02 (session C3): most contacts get no good joint fit

- **What:** 219 of 1,626 contacts of the flight stage have a good joint fit
  (frames explained within 4 px RMS, 80% inliers, a physically valid type with
  weight 0.8 or more). The rest lack frames on one side (the ball lost at the
  hit), fit badly, or no type passes the physics checks.
- **Status:** open; those contacts keep C2's answer.

### 2026-12-02 (session C3): the mirror test catches few of the glass reflections

- **What:** a candidate is rejected as a reflection only when it sits within
  6 px of the mirror image of a flight trusted in 3D, in a frame where that
  flight is on a detected ball within 3 m of the glass (padel.ball.reflections).
  Few segments have such a flight, so over all 46 live shots only a handful of
  candidates are rejected (see docs/day2_report_C3.md for the count), and the
  reflections seen tracked in C2's QA videos are mostly not caught.
- **Seen on dev shots (by eye, not measured):** shot 12, frame 2511: a striped
  ball image on the left glass exactly at the mirror point, a convincing
  reflection. Before the guards, real balls were rejected as their own
  reflections (shots 2, 12, 77) and a far-wall spot was taken for the mirror
  of a ball 18 m away (shot 75); the guards removed those.
- **Not found:** no segment fitted clearly better behind a glass wall than in
  the court (the behind-wall rule never fired): with one camera, an in-court
  flight explains a reflection's pixels about as well.
- **Affects:** tracks that follow a reflection, and the contacts and calls
  built on them.
- **Status:** open. Counts per shot: `data/qa/events/c3/reflections_per_shot.csv`.

### 2026-12-02 (session C3): one camera barely sees the ball's depth along a flight

- **What:** a flight fitted to one segment of the 2D track (padel.ball.flight)
  explains its pixels to 1 to 2 px whatever its depth along the camera's line
  of sight, within metres. On synthetic flights with 1.5 px noise, fits as
  good in pixels as the true state were 2 to 6 m off in depth, and the fitted
  speed towards or away from the camera was off by up to half.
- **Mitigation:** the covariance reports it (`sigma_position_max_m`); a
  segment whose start position is uncertain by more than 1 m is "weak" and
  keeps C2's 2D answer; the court fit prefers flights inside the court; and
  the 3D answers (landing points, wall points, hit heights) come from joint
  fits at contacts, where the floor or wall plane fixes the depth.
- **Affects:** ball speeds (only the speed across the image is reliable),
  any 3D answer from a segment without a good contact fit, and the mirror
  test for reflections (it uses only flights trusted in 3D).
- **Status:** open, by the physics of one view. A second camera would fix it.

### 2026-12-02 (session C3): the ball's time within a frame is uncertain by half a frame (interlacing)

- **What:** a fast ball often appears as two or three striped copies, one per
  interlaced field, half a frame apart (dev shot 30, frames 8573 and 8574),
  and the detector picks either copy. Consecutive steps of the 2D track
  alternate between short and long (for example 17, 48, 15, 10, 39 px on
  shot 30, frames 8572-8581), which no smooth flight can follow exactly.
- **Mitigation:** each detection's residual is its distance to the projected
  path within a quarter frame either side of its frame (TIME_TOLERANCE_FRAMES).
- **Affects:** contact times (a fitted contact time is good to about a
  quarter frame at best), speeds along the path.
- **Status:** open; deinterlacing the source before detection was not tried.

### 2026-12-02: before the review, every call abstains

- **What:** contact probabilities are 0.5 until the learned step is
  trained on reviewed dev rallies, and every call is conditioned on its
  event being real (confidence times the event's p), so no call reaches the
  0.9 bar: all 43 serve verdicts and checks, all 251 in/out calls and every
  rally outcome abstain in today's logs. Each keeps its leaning (p and the
  evidence).
- **Affects:** the live page and any number reported before
  `src/scripts/after_review.py` has run.
- **Status:** expected; the review fixes the probabilities.

### 2026-12-02: the serve rule fires on back-court hits

- **What:** the serve is the first racket contact by a player whose foot
  point is behind their service line (the plan's rule). When a shot joins a
  rally under way, the first back-court groundstroke passes this test, so 43
  of 46 shots get a "serve".
- **Status:** open; the review's serve answers (and S for no serve) measure it.

### 2026-12-02: contact types come from hand-set rules, tuned by eye on three dev shots

- **What:** `padel.events.contact_type` types each candidate with rules
  (racket, player, net, wall, floor, other). The thresholds were set by
  looking at the candidates of dev shots 30, 32 and 80 only
  (`data/qa/events/contacts_shot_*.jpg`); no labels exist yet.
- **Seen failing (by eye):** side-glass contacts with no x reversal in the
  image are typed "other" (shot 32, frame 9658); hits where the ball is lost
  at the racket are missed or found 2 to 3 frames off; about a third of all
  candidates are "other".
- **Ambiguous by geometry:** a contact on the near back glass and a floor
  bounce look the same from this camera (both kick the ball up the image,
  and an airborne ball in front of the near glass maps into the court), so
  floor calls within 6 m of the near back wall carry a note. Wall contacts
  within 0.3 m of a panel edge, or at a corner, carry a note too.
- **Confidence:** every contact has p = 0.5 until the learned step is
  trained on reviewed dev rallies, so every call that rests on contacts
  (the rally outcome) abstains until then.
- **Status:** open; Thursday's review labels measure it.

### 2026-12-02: the camera is wrong when the broadcast view changes within a shot

- **What:** at the end of dev shot 30 (frames 9071 to 9121) the view widens.
  The floor homography still fits the painted lines, but the recovered focal
  length falls to 1,800 to 2,150 px (shot median 2,700) and the projected net
  top lands 20 to 30 px (at 720p) below the tape, so heights there are
  wrong. Shot 25, frame 7669 is similar (floor reprojection 38 px).
- **Tried:** fixing the camera's position to the clip median (a fixed mount
  that only pans, tilts and zooms) and fitting only f and the rotation. That
  made these frames worse (over 100 px off on the floor) and broke a zoomed-in
  sample that was right (shot 41), so the views are not a pure zoom from one
  spot. Dropped.
- **Mitigation:** a camera sample is marked not ok when its floor
  reprojection exceeds 10 px or its f is more than 15% from the shot median;
  later stages skip 3D answers there. 33 of 2,446 samples are flagged.
- **Status:** open.

### 2026-12-02: the ball track can follow a second ball or lose the ball at hits

- **What:** seen by eye on dev shots 30, 32 and 80
  (`data/qa/events/ball_track_disagree_shot_*.jpg`, no metric):
  - **Two balls in view.** In shot 30 (frames 8728 to 8730) a ball lies by a
    player's feet (rank 1, score 0.75 to 0.80) while the track follows a
    moving ball near the net. One track can hold only one ball; which one is
    "the" ball in play is not known to the tracker.
  - **Hits leave gaps.** Around racket contacts the ball is blurred or hidden
    by the racket, and the peaks there are weak or on the racket, so the
    track often has a gap at exactly the frame a contact needs.
  - **Rank 1 on the racket or the head.** In many frames rank 1 sits on a
    racket, a head or a logo (scores 0.18 to 0.51) while the ball is rank 2
    or 3; the track picks the ball there, which is the point of the Viterbi.
  - **Short real stretches are dropped.** A ball seen strongly in one frame
    between weak ones (shot 80, frame 24879, score 0.57, the ball with
    interlacing stripes; also 24480, 24909) is removed by the switch cost and
    the 3-frame minimum run. On the 25 dev shots, 21 of 3,959 frames with a
    rank-1 score of 0.5 or more end up with no ball in the track.
- **Affects:** contact detection (item 3) at hits, and any call whose
  contact falls in a gap.
- **Status:** open; the review's added misses will measure how much it costs.

### 2026-12-02: players who leave the court through the side doors are dropped

- **What:** padel lets a player run out of the court through the openings
  beside the net to play the ball. The player filter keeps only people
  within the court plus 0.5 m at the sides (plan), so a player outside is
  dropped, while the umpire and ball kids rightly are.
- **Evidence:** shot 37, frame 10726: a near player's foot point maps to
  x = -1.13 m, y = 9.15 m (1.1 m outside the left side wall, just short of the
  net) and is filtered out. Shot 37 has all 4 players in only 59% of frames.
  When the player comes back, ByteTrack gives a new id (near_left #0, then #14).
  `data/qa/players_shot_037.mp4`, `players_shot_037_sheet.jpg`.
- **Affects:** player tracks and scouting during outside play (rare but
  typical of pro padel), and any rule needing the hitter during such a point.
- **Status:** open. A fix would allow a wider side margin only near the net
  doors (about y = 8 to 12 m), where officials do not stand. Not done tonight.

### 2026-12-02: the court fit's line error is a self-check, and it can pass a wrong fit

- **What:** `line_err_px` is the median distance from the projected painted
  lines to the nearest bright, thin, unsaturated pixel. That mask also
  holds the net tape, white clothing and ad text. During development, a
  visibly wrong fit on frame 24030 scored 2.0 px, under the 4 px "ok" bar.
  On the stats graphic (shot 69) and the trophy ceremony (shot 89), 20% and 4%
  of samples were marked ok although neither shows a court.
- **Evidence:** `data/qa/court_dev/three.jpg` (development), `data/qa/court_montage.jpg`.
- **Affects:** any use of `ok` as a guarantee. The true error against
  clicked landmarks is not measured yet.
- **Status:** mitigated. Fits are chosen by the mean of capped distances
  (which punishes misses), views whose centre line is more than 15 degrees
  from vertical are rejected, and every shot was checked by eye
  (`src/configs/court_visual_verdicts.yaml`, applied by
  `src/scripts/apply_court_verdicts.py`): 46 of 50 candidate live shots are ok,
  and the 4 that are not (intro, close-up, graphic, ceremony) are marked not
  ok in their files. True error needs the eval court clicks (session B's
  `label_court.py --purpose eval`).

### 2026-12-02: painted lines alone do not fix the court's width

- **What:** the painted lines are two service lines and one centre line.
  Shrinking the projected court along the service lines keeps every point on
  paint, so the fit needs the floor's outline (the wall bases) to pin the
  width. Under this arena's lights only the near half of the floor is bright
  enough to segment, so the outline term uses the near half.
- **Evidence:** `src/tests/test_court_fit.py`; a lines-only refinement ended 37 px
  off at the corners.
- **Affects:** frames where the near half is not segmented (another
  arena or lighting). Those frames are refined only from the previous
  sample or the reference H, which holds the width but cannot correct it.
- **Status:** open; fine on all main-camera shots of this clip by eye.

### 2026-12-02: TransNetV2 misses same-camera jump cuts and some cuts into close-ups

- **What:** at its official threshold (0.5), TransNetV2 (transnetv2-pytorch
  port) found 70 shots in the clip, and the longest "shot" ran 95.6 s. The
  highlights editor joins consecutive points shot from the main camera with
  plain hard cuts: the view stays the same but the players and the score
  jump. TransNetV2 scores those at about 0. It also scored four hard cuts
  from the main camera to a close-up at 0.18 to 0.50, and one dissolve at 0.45.
- **Evidence:** frame pairs checked by eye (`src/scripts/qa_frame_pairs.py`):
  11 jump cuts (frames 2335, 5030, 5677, 14247, 15675, 16926, 17378, 18008,
  18988, 22312, 24402), and hard cuts or dissolves at 3956, 8442, 10421,
  18511, 21781.
- **Affects:** every stage that runs per shot. A missed jump cut puts two
  points in one shot, so tracks and the background median span both.
- **Still missed:** short same-camera dissolves. Shot 50 holds two points
  joined by a dissolve at about frame 15168-15171 (players ghosted in frame
  15170): the largest frame difference is 1.1 grey levels (under the
  3.0 spike floor) and TransNetV2 scores 0. Every player track restarts there
  (`data/qa/cut_15171.jpg`, `data/qa/players_shot_050.mp4`). Found from the
  player QA; not fixed tonight, because changing the cut rules renumbers
  the shots and invalidates every per-shot output computed tonight (ball,
  court, players: hours of compute). Decide before the shot labels are
  made. A track-restart check (`src/scripts/qa_track_restarts.py`: every kept
  player id replaced by new ids within 3 frames) over all 50 candidate shots
  flags only this one frame, so the miss looks isolated. That check is not
  exhaustive: across a jump cut with players in similar places, ByteTrack
  can keep the same ids.
- **Status:** worked around. A second rule cuts where one frame's grey
  difference to the frame before is a local peak, at least 3 grey levels,
  and well above the motion on both sides (`padel.shots.boundaries`). With
  both rules: 91 shots, longest 37.3 s. Of the 21 cuts only the new rule
  found, 16 were checked by eye: 15 are real cuts and 6795 is probably a
  false one (an ad-board change). 75, 1210, 10427 and 21781's neighbours
  were not checked. Each shot records which rule cut it (`cut_rule`), so
  the morning's shot labels measure both rules. **Not blind:** the rule's
  thresholds were set by looking at frames from both dev and eval blocks,
  before any labels existed. No labels were used, but eval boundary scores
  for this rule are not fully independent of eval footage.

### 2026-12-02: TransNetV2 runs through a PyTorch port whose parity was not re-checked

- **What:** TensorFlow was not installed (docs/decisions.md), so the
  official model runs through the transnetv2-pytorch port with converted
  weights. The port claims identical output to TensorFlow; we did not
  verify that.
- **Affects:** shot boundaries, if the port differs.
- **Status:** open. The shot-label scores measure the end result either way.

### 2026-12-01: TrackNetV3 `predict.py --large_video` spends most of its time building the median

- **What:** in `--large_video` mode, upstream builds the background median by
  seeking to every frame with OpenCV (`cap.set(CAP_PROP_POS_FRAMES, i)`).
  Each seek decodes about 16 frames before the target. On our lossless
  bake-off clips that is about 0.2 s per frame, so about 2 minutes for a
  20 s shot before any inference. Making every frame a keyframe (`-g 1`) did
  not help (0.29 s per seek, because lossless intra frames decode slowly).
  The seeks are exact.
- **Evidence:** 30 consecutive seeks on `data/bakeoff/clips/a_block0.mp4`,
  timed and compared pixel for pixel with sequential decoding.
- **Affects:** TrackNetV3's end-to-end speed on this Mac, and so the bake-off
  FPS. The in-memory mode avoids the seeks but holds every 1080p frame twice
  and copies them to a worker. That is too much memory for a 16 GB Mac
  (see the `predict.py` stall entry below).
- **Status:** the bake-off reports TrackNetV3's FPS both end to end and with
  the median build timed separately and subtracted. Our own pipeline wrapper
  should compute the median from frames it has already decoded.

### 2026-12-01: TrackNetV3 `train.py` cannot fine-tune or resume as released

- **What:** `train.py` has no option to start from pretrained weights. Its
  `--resume_training` raises `KeyError: 'max_val_acc'` on the released
  checkpoint. With torch 2.14 it also cannot reload its own checkpoints:
  `torch.load` raises `UnpicklingError`, because `max_val_acc` is saved as a
  NumPy float and torch ≥ 2.6 loads with `weights_only=True` by default.
- **Evidence:** the released `TrackNet_best.pt` has keys `epoch`, `model`,
  `optimizer` and `param_dict` only. A checkpoint built the way `train.py`
  builds one fails `torch.load` with default arguments.
- **Affects:** any fine-tuning run, and resuming after a Colab disconnect.
- **Status:** fixed by `src/third_party/patches/tracknetv3_init_weights.patch`
  (adds `--init_weights`, loads our own resume checkpoint with
  `weights_only=False`). Applied in the working copy, so the submodule commit
  is unchanged. See `docs/finetune_tracknetv3.md`.

### 2026-12-01: PadelTracker100 frames cannot be rebuilt from public video

- **What:** PadelTracker100 labels index frames of two edited 30 fps exports
  that the authors did not publish. Each export is spliced from about 3 hours of
  broadcast: 77 segments for the women's final and 95 for the men's. The
  segment start times are not published. Both source broadcasts on YouTube
  (`tCuZ6i-aVbY` women's, `Mdq42o4jdg0` men's) are private.
- **Evidence:** `docs/data_audit_padeltracker100.md`, section 1; numbers from
  `src/scripts/audit_padeltracker_frames.py`. yt-dlp reports "Private video" for
  both IDs.
- **Affects:** fine-tuning the ball model on PadelTracker100 (Step 4a). Its
  labels cannot be paired with images.
- **Status:** blocked. Waiting on a decision: ask the authors for the exports,
  rebuild the segment offsets from another copy of the broadcasts, or train on
  our own labels.

### 2026-12-01: TrackNetV3 with its badminton weights is not usable on padel as is

- **What:** in the smoke test (`src/scripts/smoke_tracknetv3.sh`, source frames
  5845 to 6144, untuned), TrackNetV3 reported the ball visible in 266 of 300
  frames. Some of those detections are false positives on court text, the net
  band and the crowd, and some sit 10 to 50 px off the ball.
- **Evidence:** a by-eye check of 24 evenly spaced frames, not a measurement:
  about 8 on the ball, about 5 near it, about 8 clearly wrong, 3 unclear. The
  CSV has 4 jumps over 150 px between consecutive frames, up to 815 px between
  frames 1 and 2, which is physically impossible in 33 ms. Review images are in
  `data/smoke/review/` (gitignored).
- **Affects:** every ball-based call, if these weights are used directly.
- **Status:** expected. The weights were trained on shuttlecocks. Next steps
  are fine-tuning on PadelTracker100 and comparing against WASB tennis on our
  labelled dev rallies. Upstream's overlay writer also truncates fps to an
  integer (29 instead of 29.97); our own overlay writer must not.

### 2026-12-01: iCloud Drive evicts files from the project folder

- **What:** the repo sits under `~/Desktop`, which this machine syncs to iCloud
  Drive. With the disk 92% full, macOS evicted 12,704 files from `.venv` and 28
  from `.git`, keeping only cloud copies. Python then blocked for minutes on
  `read()` while each file was downloaded again.
- **Affects:** local development speed only, not results.
- **Status:** the venv now lives at `~/.venvs/padel-cv`, linked as `.venv`.
  `data/` and `weights/` are not affected yet but could be. Moving the repo out
  of `~/Desktop` would remove the risk.

### 2026-12-01: TrackNetV3 `predict.py` stalls on macOS with its default batch size

- **What:** with the default `--batch_size 16`, `predict.py` sets
  `num_workers = 16`. On macOS, PyTorch DataLoader workers are spawned, not
  forked, so each worker receives a pickled copy of every full-resolution
  frame. For a 10 s 1080p clip that is about 1.9 GB per worker.
- **Evidence:** on a 16 GB M4 the first smoke run paged heavily (process state
  `U`) and had made no progress after 10 minutes.
- **Affects:** local runs of upstream TrackNetV3 on macOS only. On Linux
  (Colab, Kaggle) forked workers share memory.
- **Status:** worked around in `src/scripts/smoke_tracknetv3.sh` with
  `--batch_size 1`, which means one worker. Batch size does not change the
  output, because the temporal ensemble keeps a rolling buffer across batches.
  Our own wrapper will read frames lazily instead.

### 2026-12-01: yt-dlp cannot solve YouTube's "n challenge" with node

- **What:** yt-dlp 2026.10.21 with yt-dlp-ejs 0.8.0 and node 25.6.1 fails with
  `TypeError: a.addOnDisposeCallback is not a function` (YouTube player
  `b485e332`).
- **Evidence:** warning in the `src/scripts/download_data.py` log; yt-dlp says
  "Some formats may be missing".
- **Affects:** download speed (throttled to about 1.4 MiB/s) and possibly which
  formats are offered. The format we wanted (1080p H.264, format 270) was
  still offered and downloaded. 1080p at 29.97 fps is the most YouTube serves
  for this video.
- **Status:** accepted. Re-check with a newer yt-dlp if a re-download is ever
  needed.

## Version 2 (after submission): what would fix the biggest entries above

Not built; the pipeline stays frozen. In order:

1. **One full camera per shot** from the net tape and the glass tops as well
   as the floor lines (session G's check found today's camera puts the tape
   within 1.5 px, so the floor-only fit is not what sinks flights).
2. **Each rally solved as one physics problem** anchored at its contacts,
   with the net and the walls as hard limits, so no flight can pass under
   the tape or behind the glass; expect depth errors of 0.2 to 0.5 m instead
   of about 0.8 m along the camera's line of sight. A preview on one dev
   rally (session I, [docs/v2_preview.md](v2_preview.md), not scored):
   it recovers a simulated rally's heights within 0.13 m, and on dev shot 32
   draws 583 frames of physically valid path against today's 154. But its
   reprojection RMS doubles (5.3 to 10.1 px), because the rally log misses
   most contacts and the fit has to find them itself.
3. **Ball tracking by whole flight pieces**, with the mirror test for glass
   reflections, instead of one point per frame.
4. **WASB fine-tuned on our own padel frames** (or TrackNetV3 back in the
   ball stage), where most missed bounces are lost today.
5. **TrackNetV3 as a second opinion only where WASB's track has a gap:** it
   had a peak at 93 of the 94 eval bounces the pipeline missed (session F),
   and running it only in the gaps keeps most of WASB's speed (TrackNetV3
   5.6 fps, WASB 34.5 fps).
   *2026-12-09 (session U, added by Y):* built and stopped on dev as version 1.4 (Known failures, 2026-12-09); it
   needs the contact stage refitted on filled tracks first.
6. **Lighter models:** pose and player detection take 78% of the run time
   (session E's timing). Pose every other frame on the GPU would save about
   45 of 116 minutes (session E's estimate), and smaller models (RTMPose-t,
   RF-DETR Nano) could save more; each is to be measured on dev before it is
   adopted.
7. **A hosted upload page** on a pay-per-use GPU, taking uploads only:
   YouTube blocks cloud servers, and its terms forbid downloading.
   *2026-12-08 (session P):* built as the web app (sessions M to O; docs/DEPLOY.md), not deployed yet; its
   hosted mode takes YouTube video links too (parts up to 60 s), and whether YouTube answers it is checked
   on deploy day (the YouTube entry under Known failures).
   *2026-12-09 (added by Y):* it was running on Modal when session V checked it (docs/final_report_V.md), but it is not hosted
   for this review; it runs locally with `src/scripts/app.py`.
8. **Fresh labels from other matches** to score all of it: the Rotterdam
   eval rallies have now been looked at too often to judge a new version.

## Data caveats

### 2026-12-03 (session F): the labels were corrected after the first eval score

- **What:** after E scored eval once, the reviewer reopened every finished
  rally and added the bounces the pipeline missed (94 eval, 22 dev inside the
  rallies; 38 more fell before the serve hit or after the end and are not in
  the label files), and eval was scored once more. The first score is kept
  beside the new one (`docs/results/eval_first_labels.md`).
- **Why it is not tuning:** the pipeline, its thresholds, calibration and
  rally logs did not change (frozen at `e89f7c5`; the logs in
  `docs/outputs/v1_0/rallies/` are the ones scored the first time), and nothing was
  chosen by looking at a score. The labels gained what the first pass should
  have held: the misses step had been pressed through. The new run's
  first-labels block equals the first score exactly.
- **Affects:** recall now counts bounces the pipeline never proposed;
  precision moved a little (8 candidates now match an added bounce; the
  reviewer had answered "not a contact" to the proposal at each of those
  frames in the first pass).
- **Status:** said at the top of `eval.md` and in the README.

### 2026-12-03 (session F): the contact model was fitted before the second look

- **What:** the learned contact step was fitted on the dev labels before the
  missed bounces were added: of its 102 dev candidates (37 real then), 4 it
  learned as "not a contact" match a bounce added later (shot 7 frame 1256,
  shot 80 frames 24622, 24626, 24715).
- **Affects:** P(real) is likely a little low for candidates like these, so
  fewer bounces are asserted at 0.5. Refitting would change the pipeline, so
  it was not done.
- **Status:** open; under "Next".

### 2026-12-03 (session F): in/out is validated on serves only

- **What:** the reviewer's in/out answers mean in front of or behind the
  service line, the rule for a serve's bounce only. So in/out is scored as
  the serve's lands-in-box check: 1 eval call and 3 dev calls (the pipeline
  pairs a serve with 2 of 14 eval and 3 of 5 dev labelled serves). Where a
  serve's bounce also has an in/out answer, it agrees with the lands-in-box
  answer on 7 of 10 eval serves (3 of 4 dev); 2 of the 3 eval disagreements
  are floor bounces 3 frames after the labelled hit, too soon for the serve's
  bounce (most likely the server's own). The in/out answer cannot show a
  serve landing in the wrong box across the centre line. Rally in/out is
  checked only where the rally gives the truth (30 of 31 eval bounces
  followed by play lean in) and without labels (2 of 6 eval out-leaning
  calls are followed by an asserted contact).
- **Evidence:** `docs/results/eval.md`, "In/out: what these labels can
  check"; `docs/results/in_out_labels.md` (the labelled positions agree with
  the service line on 100 of 106 eval and 27 of 28 dev bounces).
- **Status:** a property of the labels.

### 2026-12-03 (session F): the second look doubled some labels

- **What:** 10 of the 94 added eval bounces (1 of 22 dev) lie within ±3
  frames of a labelled contact of the same type (shot 20, frames 6182 to
  6186: four glass labels), most likely one event labelled twice. One
  prediction can match only one of them, so the other counts as a miss.
- **Affects:** recall, slightly: without them 7.2% asserted and 35.4% every
  candidate, against 6.8% and 33.5%.
- **Status:** the labels are not changed; `eval.md` gives both.

### 2026-12-03 (session E): the labelled set is small, and holds no added misses

- **What:** 14 eval and 5 dev rallies (the brief asked for roughly 15 to 30;
  one more eval rally was skipped as not a live point), 97 eval and 20 dev
  bounces, 14 and 5 serves. No missed contact was added in any rally (every
  `added` list in `data/review/answers.json` is empty, in both passes), so
  every labelled contact is a confirmed or retyped proposal: missed racket
  and player hits were not labelled, and neither were missed bounces.
- **Affects:** every recall is recall among the pipeline's own proposals;
  true detection recall is measured only by the 100 random ball frames (the
  final track has no point on 36% of the frames with a visible ball). Hits
  get precision only, as a lower bound. Intervals over 14 rallies are wide.
- **Status:** the missed bounces were added on 3 Dec (session F, above);
  missed hits still are not.

### 2026-12-03 (session E): the in/out labels follow the service line

- **What:** 18 of the 20 eval floor bounces labelled "out" lie beyond a
  service line (within 3.05 m of a back wall), and 18 of the 20 lie inside
  the 10 × 20 m lines by their labelled pixel; only 2 of 29 labelled "in"
  are beyond a service line. The labels agree with "out = beyond the service
  line" on 45 of 49 eval bounces, with "out = outside the lines" on 31.
  In a padel rally the whole enclosed floor is in; the service line matters
  only for the serve.
- **Affects:** the in/out score (63% right if every call answered) measures
  this mismatch more than the geometry.
- **Status:** settled on 3 Dec: the reviewer confirmed K meant behind the
  service line. In/out is scored on serves only since session F (above).

### 2026-12-03 (session E): the labels hold duplicates, and two passes agree on about half the contacts

- **What:** one event proposed twice a few frames apart was often confirmed
  twice: 4 pairs of eval floor bounces under 12 frames apart with no hit
  between (shot 18, 5013/5017/5021) and 15 pairs of racket hits of one swing.
  Two passes over 6 rallies (still pictures, then a lead-up video) agree on
  53% of contacts (kappa 0.41) once the "other"-to-"not a contact" rule
  change is set aside, and on 92% of in/out answers; the second pass rejected
  many contacts the first accepted.
- **Evidence:** `docs/results/label_agreement.md`, `docs/results/error_analysis.md`.
- **Affects:** every contact score: differences of a few points are inside
  the label noise.
- **Status:** a property of the labels.

### 2026-12-03 (session E): side and player in the rally labels are the pipeline's guesses

- **What:** the review page let the reviewer change a guess's type, not its
  side or player, so a confirmed contact's `side` and `player_slot` are the
  pipeline's own. Nothing scores them; the bounce funnel takes each bounce's
  half from its labelled pixel through the homography (it disagrees with the
  label's side on 1 of 94 eval bounces).
- **Status:** a property of the labels.

### 2026-12-02: the reviewed labels are model-assisted

- **What:** Thursday's labels come from the browser review (`src/review/`): the
  reviewer confirms or corrects the pipeline's proposals rather than
  labelling from scratch.
  - **Contacts:** the reviewer sees each proposed contact with the
    pipeline's guess (type, side, in/out leaning) and answers it. Proposals
    anchor the answer: a plausible wrong guess is easier to accept than to
    catch.
  - **Recall depends on the misses the reviewer adds.** Contacts the
    pipeline never proposed enter the labels only if the reviewer spots them
    while the clip plays at half speed. Missed misses inflate the measured
    contact recall.
  - **Positions:** confirmed contacts keep the pipeline's ball position;
    only added misses are clicked. Position errors of confirmed contacts are
    therefore not measured by these labels.
  - **Shots:** the shot review shows the pre-label and accepts it with one
    key, so shot labels can lean towards it (the pre-label is saved with
    each label, so the acceptance rate can be reported).
  - **Serve checks** are answered with nothing pre-filled, but the page goes
    to the pipeline's proposed serve frame first.
  - **Ball (Part 3):** the reviewer judges the tracked position shown, so it
    measures the track's precision on the sampled frames; a ball the
    reviewer does not notice elsewhere is a missed recall error.
- **Mitigation:** every label file says `model_assisted: true` and names
  the commit that made the proposals; added misses carry `source: added`.
  The eval rallies were chosen by a seeded rule before any pipeline output
  was looked at (`data/review/plan.json`).
- **Status:** a property of the labels; report it beside every number.

### 2026-12-02: the shot set is small

- **What:** the clip has 91 shots by our cut rules: 50 in dev blocks, 34 in
  eval blocks, and 7 that straddle a block edge (used for neither). 50 are
  candidate live shots.
- **Affects:** the shot classifier trains on at most 50 shots and is scored
  on at most 34, so per-class numbers will have wide intervals.
- **Status:** inherent to one 15-minute highlights package; report counts
  beside every shot metric.

### 2026-12-02: NumPy prints spurious matmul warnings on this Mac

- **What:** NumPy 2.2 with Apple Accelerate raises "divide by zero / overflow
  / invalid value encountered in matmul" for finite inputs (k-means, the
  shot classifier, the ByteTrack Kalman filter). Checked: the results are
  finite and identical in float64.
- **Affects:** log noise only.
- **Status:** ignored; do not take these warnings as evidence of NaN.

### 2026-12-01: the fast ball shows interlacing comb stripes in the Rotterdam clip

- **What:** the file is flagged progressive, but in fast flight the ball often
  appears as alternate-line stripes, sometimes with a faint second copy about
  20 px away. A frame or two later it can be a solid blob again. This looks
  like an interlaced broadcast that was not fully deinterlaced before upload.
- **Evidence:** source frame 612 (clip `a_block0`, index 159) at 8x zoom.
  ffprobe reports `field_order=progressive`.
- **Affects:** ball detectors (a striped, split ball looks unlike the
  training data) and labelling (which copy is "the ball"). The two copies
  are about 1/60 s apart, so the timing ambiguity is under one frame.
- **Status:** labelling rule added to `src/scripts/label_ball.py`: click the
  brightest striped body, ignore faint copies. Not corrected in the video.

### 2026-12-01: PadelTracker100 is 25 fps footage shown at 30 fps, with mostly model-made ball labels

- **What:** in both matches, one frame in every six repeats the one before it.
  The ball box does not move, and these repeats are spaced exactly 6 frames
  apart. The paper also says that only 3,000 frames were annotated by hand.
  A YOLOv8 detector labelled the rest; whether anyone reviewed them is not
  stated.
- **Evidence:** `docs/data_audit_padeltracker100.md`, section 1. In the
  women's labels, 4,302 of the gaps between still-ball frames are exactly 6
  frames. Data in Brief 65 (2026) 112546, Section 4.3.1.
- **Affects:** a multi-frame ball model trained on these frames sees a frozen
  ball every sixth frame, which never happens in our native 29.97 fps footage.
  Accuracy measured against these labels is agreement with another detector,
  not with ground truth.
- **Status:** design constraint. Only our hand-labelled Rotterdam rallies give
  a true score. Decide whether to drop the repeated frames when preparing
  training data.

### 2026-12-01: lobs leave the top of the broadcast frame

- **What:** in the smoke clip the ball goes up out of the frame on a lob at
  about frame 46 and comes back at about frame 80, so it is off-screen for over
  a second. TrackNetV3 correctly reports it as not visible for that stretch.
- **Affects:** trajectory clean-up, bounce detection and in/out calls. A gap in
  the track can mean "out of frame" as well as "missed". A lob's landing is
  only seen on the way down, and its peak is never seen.
- **Status:** design constraint. The trajectory stage must treat out-of-frame as
  its own state, and calls that depend on the unseen part must abstain.

### 2026-12-01: PadelTracker100 v2 pose keypoint order differs between the two matches

- **What:** `2022_BCN_FinalF_1_pose.json` lists the 17 keypoints in standard
  COCO order (`nose, left_eye, right_eye, ..., left_shoulder, right_shoulder,
  ...`). `2022_BCN_FinalM_1_pose.json` lists them with left and right swapped
  for eyes, shoulders, elbows, wrists, hips, knees and ankles, but not for ears.
- **Affects:** any use of PadelTracker100 poses for training or checking pose
  models. Either the M file's metadata names are wrong or its data order is.
- **Status:** not yet resolved. Before using these poses, check on a few frames
  which order matches the image (for example, which shoulder is nearer the
  camera for a player facing it).

### 2026-12-01: PadelTracker100 court y-axis appears flipped relative to ours

- **What:** the homography files use the same 10 m x 20 m extent as our court
  model, but players near the main camera sit at y of about 18 m. In our
  convention the near baseline is y = 0, so theirs looks like
  `y_theirs = 20 - y_ours`. Their x already runs left to right, as ours does.
- **Affects:** any reuse of their homographies or court positions.
- **Status:** inferred from the first entry only. Verify on several frames
  before converting.

### 2026-12-01: primary footage is 29.97 fps and about 2 Mb/s H.264

- **What:** the highest quality YouTube offers for this video is 1920x1080 at
  30000/1001 fps, with the video at about 1.96 Mb/s. In PadelTracker100 the
  ball is about 8x8 px at 1080p, so it smears into a streak in fast shots and
  compression blurs it.
- **Affects:** ball detection recall, bounce timing (one frame is 33 ms), and
  every ball-based call.
- **Status:** a property of the source, not fixable. Must be reflected in event
  confidences.

## Assumptions

### 2026-12-02 (session E1): the server's ankles are 8 cm above the floor, and the shoe reaches 10 cm past the ankle

- **What:** the server-behind-the-line call places each ankle keypoint by the
  camera on the plane z = 0.08 m and adds 0.10 m towards the net for the
  shoe (src/configs/events.yaml, padel.events.serve_calls). Both are typical
  adult values, not measured on these players. Through the floor homography
  alone the ankle maps about 0.2 m towards the net for a near server, which
  made both dev serves lean NO (0.96 and 0.86).
- **Affects:** server_behind_line only. The serve finder's own "behind the
  service line at the self-bounce" test still uses the foot point through
  the homography.

### 2026-12-02 (session E1): the serve's target box comes from the server's slot

- **What:** the diagonal box is chosen from the server's slot (left or right
  by x order within the team, fixed for the whole shot), not from where the
  server stands at the serve. On dev shot 9 the far_right server stands at
  x 4.6 m and the landing at (9.04, 8.28) m is called out of the near-left box.
- **Status:** open; the review's serve answers will show whether it matters.

### 2026-12-02 (session C4): one far floor bounce before every far hit unless volleyed

- **What:** padel.events.rally_structure assumes the padel rule that the
  ball touches the receiving side's floor once before the receiver hits it,
  unless volleyed; a volley is assumed when the receiver stands nearer the
  net than the far service line (by 0.5 m) or C3's hit is at least 1.8 m
  high. Players behind the line who volley (overheads on lobs) are not
  caught by the position test; most of them show as windows where the ball
  never reaches the far floor in the image, and nothing is added there.
- **Affects:** where far bounces are searched.

### 2026-12-02 (session C4): the far kick reads the image's vertical speed as the ball's vertical speed

- **What:** padel.events.far_bounces divides the change of the image's
  vertical velocity by the camera's pixels per metre of height at the floor
  point. That assumes the ball is at its floor point at the bounce frame
  (true at a bounce) and that the ball's speed along the court changes
  little at a floor bounce, so the image kick comes from the vertical flip.
- **Affects:** the kick's size in m/s (accepted at 5 to 30 m/s).

### 2026-12-02 (session C4): a rally-structure bounce may be a frame off

- **What:** its in/out call adds the ball's image speed times one frame to the
  pixel sigma, in quadrature with the configured 4 px (about 0.5 m along the
  court on the far half).
- **Affects:** those in/out calls abstain more.

### 2026-12-02 (session C4): the side walls close the court

- **What:** padel.events.enclosure assumes the FIP enclosure: a floor point
  more than 2 sigma beyond a side wall's line is a contact on that wall, its
  material from the panel where the image ray meets the wall (FIP stepped
  layout, not measured on this court).
- **Affects:** 9 dev contacts changed from floor to glass or mesh.

### 2026-12-02 (session C3): the serve rule needs a seen self-bounce and a low hit, and the waist check rests on one camera

- **What:** a serve is proposed only when a floor bounce behind the service
  line, within 1.5 m of the server's feet, from a slowly arriving ball (under
  8 m/s by the flight, or 0.15 box heights per frame in the image), is
  followed by a racket contact by that player from behind the service line,
  with the ball at most 0.3 m above their hips (padel.events.serve_calls).
  Otherwise the rally starts mid-point and its log says so.
- **The waist check is in metres:** the ball's height at the hit comes from
  the fitted flight where it is used; otherwise from its camera ray cut by
  the vertical plane across the court through the server's foot point. The
  hip height is the hip keypoints lifted onto that same plane. Both rest on
  one camera (C2's) and on the hips and the ball being level with the feet
  along the court; sigma 0.15 m for a lifted ball, 0.08 m for the hips.
- **Affects:** serves that are not seen whole (the shot starts after the
  bounce, or the bounce is missed) are not proposed; the review's serve step
  then only asks to confirm "no serve visible".
- **Status:** by design; Thursday's reviewed serves will measure it.

### 2026-12-02 (session C3): the hitter is found by a wrist lifted onto the plane through the player's feet

- **What:** for a racket contact from a good flight fit, the hitter is the
  player whose wrist keypoint, lifted into 3D onto the vertical plane across
  the court through their foot point, is nearest the fitted hit point
  (padel.events.flight_contacts). An arm reaching forward or back by 0.7 m
  moves the lifted wrist's height by about 0.15 m.
- **Status:** by design.

### 2026-12-02 (session C3): the ball's flight is gravity plus quadratic drag, with no spin

- **What:** `padel.ball.flight` models a flight as a = g - k |v| v with k from
  the FIP ball's size and mass midpoints, air at 20 C and Cd 0.55 (SOURCES.md).
  Spin (the Magnus force) and wind are left out, and the court is taken as
  flat at z = 0 with vertical walls (src/configs/court.yaml).
- **Effect:** a topspin or slice shot bends by up to tens of centimetres over
  a long flight; that shows as a worse fit (the segment may then be split or
  left to C2's answer), not as a wrong surface.
- **Status:** by design.

### 2026-12-02 (session C3): every 3D ball position rests on one camera and C2's camera model

- **What:** contact points, landing points and ball heights come from fitting
  physics to one camera's pixels through C2's per-frame pinhole camera
  (padel.court.camera), interpolated between its 10-frame samples. Any error
  in that camera (focal length, the fixed principal point) moves every 3D
  answer. Where a camera sample is flagged, the frames around it have no
  camera and no 3D answer.
- **Status:** by design; checked by eye on synthetic data only (src/tests/test_flight.py).

### 2026-12-02: player names rest on shirt colour and on partners keeping their sides

- **What:** `padel.scouting.identity` puts each shot's near and far pairs
  into two teams by torso colour (k-means over all shots, seed 0) and names
  partners by their own side of the court (for the far team, court-x right
  is their left).
- **Assumes:** the two teams wear clearly different shirts all match (true
  here: dark against white), and partners keep their sides (drive and
  backhand), as pros mostly do. A switch for one point, or a player who
  covers the middle, is misnamed for that shot.
- **Not measured:** no identity labels; the naming confidence is a margin
  through a sigmoid, not calibrated. Every scouting metric is therefore
  capped at "indicative".
- **Status:** by design; mapping team_A/team_B to the players' names is manual.

### 2026-12-02: one live shot is one rally

- **What:** every live shot gives one rally candidate, because the
  highlights editor cuts between points. A shot holding two points (a missed
  cut, like shot 50's dissolve) gives one long rally.
- **Status:** by design for highlights; wrong for full-match footage.

### 2026-12-02: the ball height at the serve assumes the ball is level with the server's feet

- **What:** the serve event's below_waist call carries
  `ball_height_m_camera`: where the camera ray through the ball meets the
  vertical plane across the court through the server's foot point. A ball
  struck 0.5 m in front of or behind the feet moves that height by about 0.1
  to 0.2 m on this camera. Evidence only; the waist decision is session B's
  image-space comparison with the hips.
- **Status:** by design; stated in `src/padel/events/serve_calls.py`.

### 2026-12-02: a call is no more certain than the event it is about

- **What:** each call's confidence is multiplied by its event's detection
  probability (in/out by the floor contact's p, the serve checks by the
  serve contact's p). This treats "the event is real" and "the answer is
  right given the event" as independent, and p stays the answer's
  probability given a real event (what the scorer's calibration measures).
- **Status:** by design.

### 2026-12-02: wall contacts: the wall is chosen from the image trajectory

- **What:** an x reversal of the image velocity means a side wall; a
  downward kick on the far half the far back wall; an upward kick on the
  near half the near back wall. The contact's 3D point is where the image
  ray meets that wall's plane, and its panel gives glass or mesh.
- **Assumes:** the camera axes roughly line up with the court's (true for
  the main camera: x across the image, y up the image), and the wall
  geometry of `src/configs/court.yaml`. A ball reversing in x for another reason
  (a racket hit near a side wall) is taken as a wall contact unless a player
  rule claims it first.
- **Status:** by design.

### 2026-12-02: gravity is assumed to bend the image path by under 3 px/frame

- **What:** a contact candidate needs more than gravity can explain: a
  downward velocity change under 3 px/frame over the 3-frame window is
  ignored. That bound is right for the far half (about 2.3 px/frame); near
  the camera gravity reaches about 4.6 px/frame, so a slow near-side lob top
  can still become a candidate.
- **Status:** by design.

### 2026-12-02: the 3D camera is recovered from the floor homography alone

- **What:** `padel.court.camera` turns each homography sample into a pinhole
  camera (focal length, rotation, position), then refines it by least
  squares so the camera's floor image matches H.
- **Assumes:** square pixels, zero skew, the principal point at the image
  centre and no lens distortion. With these, the refined camera still differs
  from H by about 4 to 5 px at the worst point of a 1 m floor grid (median
  over shots); H has one more degree of freedom than this camera.
- **Checked by eye, not measured:** the projected net top lands on the white
  net tape and the projected glass tops on the real ones on shot 12 at full
  resolution, and on all 46 main-camera shots at montage size
  (`data/qa/events/camera_montage.jpg`).
- **Affects:** everything 3D: which wall panel a contact sits on (glass or
  mesh) and the ball height at the serve. Heights are only as good as f.
- **Status:** by design; samples that disagree are flagged (next entry).

### 2026-12-02: the wall layout is the FIP stepped layout, not measured on this court

- **What:** `src/configs/court.yaml` models the back walls as 3 m glass plus 1 m
  mesh and the side walls as FIP "Variant 1": glass 3 m high for 2 m from
  each back wall, then 2 m high for 2 m, mesh above, and a mesh fence 4 m
  high for the first 7 m from each end and 3 m high in the central 6 m.
- **Checked:** the glass tops and corner edges line up on the frames. The
  1 m mesh above the back glass is hard to see on this broadcast (the corner
  posts do rise above the glass), and the doors in the side fence near the
  net are not modelled.
- **Affects:** the glass or mesh answer for a wall contact near a panel edge
  (the contact stage reports the distance to the nearest edge).
- **Status:** open; Premier Padel's panoramic court may differ in detail.

### 2026-12-02: the ball model was chosen without labels

- **What:** the events pipeline uses WASB (tennis weights) for the ball
  (`src/configs/ball.yaml`). The labelled bake-off against TrackNetV3 has not
  been run: no ball labels exist yet.
- **Reasons:** speed (about 6 times faster on this Mac) and session A's
  impression from about 24 QA frames that WASB's score separates ball from
  non-ball better. Neither is a measured accuracy.
- **Affects:** every ball, contact and call output.
- **Status:** open. Run the bake-off when its labels exist; switching models
  is one line in `src/configs/ball.yaml` plus a re-run of the events stages.

### 2026-12-02: ball tracks use one step limit per shot and straight-line gap filling

- **What:** `padel.ball.track` lets the ball move at most about 207 px
  between consecutive frames: 35 m/s at 29.97 fps, at the near baseline's
  image scale (about 142 px/m), plus 25%.
- **Assumes:** the ball never looks bigger (closer to the camera) than 1.25
  times the near baseline's scale, and never flies faster than 35 m/s. The
  limit is loose on the far side (71 px/m), where a jump to a distractor
  within 207 px is allowed and only the heatmap scores decide.
- **Gap filling** is a straight line over up to 5 missing frames. Across a
  racket hit or a bounce the true path has a corner, so interpolated points
  there are off the ball (seen on dev shots 30 and 32: interpolated points
  beside the racket at frames 9228, 9295 and 9805).
- **Status:** by design; not measured against labels.


### 2026-12-02: ball candidates are raw heatmap peaks, not one ball per frame

- **What:** the pipeline ball runs (`src/scripts/run_ball.py`) keep up to 3 local
  maxima of each model's heatmap with value 0.05 or more, instead of each
  model's own single-ball rule (WASB: blob above 0.5 plus its 300 px tracker;
  TrackNetV3: largest blob above 0.5). The 300 px gate entry above applies
  only to `src/scripts/run_wasb.py`, not to these runs.
- **Affects:** the bake-off scores depend on the score threshold applied to
  rank 1 (session B's `eval_ball.py` sweeps it). A trajectory step must
  still pick one candidate per frame.
- **Status:** by design (shared data contract).

### 2026-12-02: TrackNetV3's background median is per shot, from resized frames

- **What:** upstream takes the median of full-resolution frames over the
  whole video, then resizes it. We take it per shot (never across a cut), from
  up to 200 evenly spaced frames, each resized to 512x288 first, to keep
  memory at about 90 MB instead of about 1.2 GB. The result is close to
  upstream's but not bit-identical.
- **Assumes:** the camera barely moves within a shot. A pan smears the median,
  which weakens TrackNetV3's background cue for that shot.
- **Affects:** TrackNetV3 candidates only.
- **Status:** by design; not measured against upstream's order.

### 2026-12-02: a player's court position assumes the feet are on the floor

- **What:** `foot_m` maps the foot point (ankle midpoint, or the box's bottom
  centre when an ankle score is under 0.3) through the floor homography.
- **Assumes:** the foot point is on the floor. During a jump or a smash the
  point is above the floor and maps too far from the camera (larger y on
  the near side, beyond the true spot on the far side).
- **Affects:** scouting distances, speeds and positions, and the play-area
  filter for jumping players near the margins.
- **Status:** by design; the error is not measured.

### 2026-12-02: player slots are fixed per track for the whole shot

- **What:** each track gets the slot (near or far, left or right) it held in
  most frames of the shot, as the plan asks. Partners who swap sides during a
  point keep their majority slot. When the tracker loses a player and starts
  a new id, the new id gets its own majority slot, so one slot can be held by
  two ids in a shot.
- **Affects:** per-slot scouting metrics; any rule that needs the hitter's
  current side.
- **Status:** by design. QA counts the ids per slot (`src/scripts/qa_players.py`).

### 2026-12-02: no players on the first frame of each shot

- **What:** ByteTrack (trackers 2.6.1) confirms a track only from its second
  frame, and a new tracker starts at every cut, so the first frame of every
  shot has no players.
- **Affects:** 1 frame per shot (about 0.2% of live frames).
- **Status:** accepted.

### 2026-12-01: WASB's 300 px tracking gate is used unchanged at 1080p

- **What:** WASB's online tracker drops ball candidates 300 px or more from
  the previous frame's ball. Upstream tuned this on 1280x720 tennis, and we
  keep 300 px at 1920x1080. That makes the gate tighter: 16% of the frame
  width instead of 23%.
- **Affects:** WASB in the bake-off. A ball that truly moves more than 300 px
  between frames, such as a smash seen close to the camera, would be dropped
  for one frame. A false detection far from the real ball is also blocked.
- **Status:** kept as upstream for a zero-shot comparison
  (`MAX_DISP_PX` in `src/padel/ball/wasb.py`). Revisit if the bake-off crops
  show dropped fast balls.
