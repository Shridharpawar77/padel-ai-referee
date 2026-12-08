# Final report, session P (the repo ready to go public)

**In short:** the repo is safe to make public (no credential anywhere in its history, no file over 2.3 MB, no video
or weights ever committed, no AI attribution on main, one no-reply author, and `git push origin main` is a
fast-forward): nothing for you to fix. In the app's runs every court fit is now checked line by line, so a court
drawn wrong is refused (on Rotterdam it would refuse 3 of 2,446 samples and no shot; the reference run and Madrid
are unchanged). The words on the video are the list's plain words ("Bounce · Near side, left · Leans in, not called
(0.57)", "Far team, left"). How the 12 eval points end, by eye: only 4 in a double bounce the camera sees, the one
ending the point call reads; sound and the players' slowing down are weak cues on their own (both measured, nothing
used). LIMITATIONS.md, the README (the numbers and the scoring command, which now prints them, on the first screen),
the footer's credit line and links, and `scripts/final_links.py` for your last step are done. **Nothing the pipeline
found moved:** the fingerprint (865, 0, 0), `calls_versions.py --check`, go_live's dry run (55 of 55 events, the calls
the same on 9 of 9), every page-data file byte-identical; 705 tests pass; 56 page loads with no console error. Your
first step: deploy ("Left for me").

**This start: 09:57:24 (+04), Tue 8 Dec 2026.** Time rules from it: nothing new but item 8 after 16:27; P.done by
17:27.

Start checks: on `main` in /Users/shridharpawar/Computer_vision_test; no other overnight session running (the only
`run_overnight.sh` is P's; three VS Code extension processes are interactive IDE sessions, left alone; a
`python -m http.server 8030` is yours, left alone); tree clean, HEAD 9c20e87 (session O's last commit); no earlier
start of this session (no final_report_P.md). Fingerprint: 865 files checked, 0 changed or missing, 0 new. Free
space: 16 GiB.

## Status

| Item | Started | State |
| --- | --- | --- |
| 0. Start checks | 09:57 | done |
| 1. Safe to make public | 09:58 | **done** 10:00, committed c2ec660: nothing wrong (below) |
| 2. The line check on every app shot | 10:01 | **done** 10:25, committed 2d71b0b (every check passed) |
| 3. Plain words on the video | 10:09 | **done** 10:27, committed 1151c78; the four deck stills retaken after item 6 (below) |
| 3b. How points end, and sound | 10:16 | **done** 10:24 (read-only; tables below, sheets in `demo/qa/p/endings/` and `demo/qa/p/sound/`) |
| 4. LIMITATIONS.md | 10:28 | **done** 10:31, committed b0e5545 |
| 5. README | 10:31 | **done** 10:37, committed 0b36da7 |
| 6. The footer | 10:37 | **done** 10:39, committed 595db29 (re-exported, swapped in; deck stills retaken) |
| 7. The last links script | 10:39 | **done** 10:41, committed 0e86119 |
| 8. Checks and the report | 10:41 | **done** 11:02 (all passed; below); report committed with P.done |

No pause (`~/padel-overnight/logs/P.runs.log`: one try, started 09:57:20).

## Item 1: safe to make public (found nothing wrong)

Read-only; `data/scratch_p/item1_audit.py` and `item1_more.py` (gitignored). No history was rewritten.

- **Secrets: none.** Every blob in the history (1,397 blobs from `git rev-list --objects --all`, all of them
  reachable from main; text blobs read in full) and every commit message on every ref were searched for Modal token
  ids and secrets (`ak-`, `as-`, `MODAL_TOKEN_*`), Hugging Face (`hf_`), GitHub (`ghp_`, `gho_`, `github_pat_`),
  OpenAI-style `sk-`, AWS, Google and Slack keys, Roboflow keys, private-key blocks, and any `api_key`, `secret`,
  `token` or `password` assigned a quoted value: **0 hits**. No file named `.env`, `.modal.toml`, `credentials`,
  `*.pem`, `*.key`, `.netrc` or `id_rsa` was ever committed. In the working tree the only such names are two
  `cacert.pem` files (public CA bundles inside a gitignored scratch venv, data/scratch_m/). `~/.modal.toml` was not
  opened.
- **Size: nothing near GitHub's limits.** The 15 largest blobs are all versions of the demo's `overlay.json`
  (demo/data/shot_020, shot_018, kuwait_shot_003), 1.98 to 2.25 MB each. No blob over 50 MB (0 over 100 MB). No video,
  weights or archive (`.mp4 .mov .mkv .pth .pt .tar .onnx .safetensors .ckpt .bin .zip`) was ever committed on any
  ref. The 20 images ever committed are the figures in docs/figures/ (charts and stills for the deck). The whole
  history is 200 MB of blobs uncompressed, 35 MB packed (`.git` is 36 MB).
- **Attribution on main: none.** main's 229 commit messages have no "Co-Authored-By", no "Generated with" and no
  "Anthropic"; the 5 lines matching "Claude" name the project's `CLAUDE.md` file. For your information, not a rule
  break: CLAUDE.md (the brief) is tracked, and the session reports' start checks name the IDE's assistant processes
  (docs/final_report_K3, L, M, N, O; docs/decisions.md lines 1609 and 1682), so a reader will see how the work was
  run. The other local refs (`backup-before-rewrite`, `overnight-b`, `refs/original/refs/heads/main`) do hold 9
  attribution lines each in commits that are not on main: they are never pushed by `git push origin main`.
- **Authors on main:** one, on all 229 commits, author and committer alike: `Shridhar Pawar
  <34366550+Shridharpawar77@users.noreply.github.com>` (GitHub's no-reply address, so no personal email goes public).
- **The push:** `git rev-list --left-right --count origin/main...main` gives `0 168`: main is 168 commits ahead of
  `origin/main` (ef73c54, "Merge branch 'overnight-b'", 2 Dec) and 0 behind, and `git merge-base --is-ancestor
  origin/main main` holds, so **`git push origin main` is a fast-forward**. This is against the last fetched
  `origin/main`; asking GitHub for its live head (`git ls-remote`) needed an approval nobody could give. If the remote
  changed since 2 Dec, git refuses the push rather than overwrite it. Push main only: never `--all`, `--mirror` or
  `backup-before-rewrite`.

## Item 2: the line-by-line court check on every app shot

**First, the measure (read-only, before any change):** session N's check (`padel.court.fallback.lines_on_paint`: each
painted line's median distance to paint under 4 px, a line counted where 1 m of it is in the frame) applied to
**every** stored "ok" court sample, frames read in order (`data/scratch_p/line_check_measure.py`; JSON per run and the
sheet in `demo/qa/p/line_check/`).

| Run | Shots | Samples | Ok samples | Refused by the check | Shots at 90% before → after |
| --- | ---: | ---: | ---: | ---: | --- |
| go_live reference run (dev 80's 22.8 s cut, through the app) | 1 | 69 | 69 | **0** | 1 → 1 (69 of 69 kept) |
| Rotterdam, the frozen run (every candidate live shot) | 50 | 2,587 | 2,446 | 3 | 46 → 46 |
| Kuwait run (never through the app) | 8 | 379 | 340 | 10 | 6 → 6 |

- **No shot of the 8 demo clips falls under 90%**: eval 20 (shot 20) 112 of 112, eval 18 107 of 108, eval 67 77 of
  77, dev 32 86 of 86, dev 80 69 of 69, dev 30 64 → **63** of 64 (98%), Kuwait 3 101 of 101, Kuwait 15 83 of 83. So
  there is no sheet of a demo shot falling under; the sheet shows every refused sample instead
  (`demo/qa/p/line_check/failed_samples.jpg`):
  - Rotterdam shot 7 f1213 (far service line 30 px, the cap: missing from the line mask), shot 30 f8491 (far service
    line 7.6 px) and shot 34 f10413 (far service line 4.6 px): N's three, found again. By eye all three courts sit on
    the lines (34 slightly off at the far end); the check is strict at the far service line, as N found. Each shot
    loses one sample and stays at 94 to 98%.
  - Kuwait shot 7 (close-ups at the net; 10 of its 28 samples "ok", 36%): every one refused, two of them visibly
    wrong (a court drawn on a close-up of feet and net, the centre line 28 px off). It was under 90% already.
- **Eval 20 has no shot under 90%**, so session M's same-pixels result (eval 20 through the app gives the demo's 59 of
  59 events) cannot move and was not re-run.

**The change** (`scripts/fit_court.py`, only behind `--court-fallback`, which only `run_clip.py` passes; reasons in
docs/decisions.md, session P): every frozen sample that passed is checked line by line (`recheck`, now on every
shot); one that fails counts as not ok (`failed_line_check`, N's flag). A shot still at 90% keeps its checked samples;
one under 90% goes to N's fallback, whose samples replace the checked ones only when more pass, so a shot the
fallback cannot fit stays under 90% and is refused (the page draws it nowhere; under half the live shots, the run
stops with N's message). Where the fallback is not used, the **checked** samples are kept, not the frozen ones (N kept
the frozen ones). A shot whose samples all pass is returned as it was, so its court file is not rewritten. New
records: `line_check` (failed, ok shares before and after), the fallback's `ok_share_line_check`, and summary.csv's
note "line check refused N samples". `recheck` reads the shot's frames once, in order: with one seek per sample the
reference run's court stage took 38.6 s against session M's 8.4 s; now 16.5 s on a busy Mac (2 s of it the check).

**Checks, all passed:**

- **The reference run keeps 69 of 69**, and the app's new run of the same cut through hosted mode on 8010 has
  **identical court samples** (no `line_check` record) and an event log identical in every field but meta.
- **`scripts/go_live.py http://127.0.0.1:8010 --dry-run`**, twice (once before the in-order reading, once after):
  every check passed, **55 of the Mac's 55 log events within 2 frames, the calls the same on 9 of 9**, "YouTube from
  the hosted app: works", the 61 s upload refused, the home page and two samples with no console error.
- **Madrid 1:10-1:40 through `run_clip.py`**, from a copy of N's upload (`data/scratch_p/madrid*/`, rewritten as the
  app does), twice (both versions of `recheck`): **the same court as N's run**, 91 of 91 samples, the same starts, every
  H identical (max difference 0); the fallback used, "ok 84% → 0% after the line check → 100%" (the line check
  refuses all 76 of the frozen fit's wrong "ok" samples first). Both runs' 68 rally-log events and calls are
  identical to N's (`data/scratch_p/compare_madrid.py`).
- **Tests** (`tests/test_court_fallback.py`): new `test_a_frozen_fit_with_one_line_6_px_off_paint_is_never_drawn`
  (the far service line 5.8 px from paint, the pooled error 0 px: every sample refused, the shot under 90%, and when
  the fallback fits a court its samples replace the frozen ones), `test_a_frozen_fit_within_4_px_on_every_line_is_unchanged`
  (a line 2.8 px off: the same object back, the fallback never called), `test_the_line_check_is_off_in_run_videos_stages`.
  Changed in setup only (their assertions unchanged): N's `test_the_fallback_never_runs_when_the_frozen_fit_found_the_court`
  and `test_the_fallback_is_kept_only_when_more_samples_pass` now stand in for the video's frames (`iter_frames`),
  since the check reads frames on every shot. The whole suite: 693 pass.
- Fingerprint 865, 0 changed or missing, 0 new.

## Item 3: plain words on the video

Display only (demo/app.js; nothing under demo/data/ changed). The panel on the video now uses the event list's own
functions, so the two say the same thing:

| On the video | Before | After |
| --- | --- | --- |
| A bounce | Bounce · abstained 0.57, leans IN | Bounce · Near side, left · Leans in, not called (0.57) |
| A hit | Hit · team_A_left | Hit · Far team, right |
| The serve | Serve · abstained 0.42, leans FAULT | Serve · Near team, left · Leans fault, not called (0.42) |
| A wall | Wall · glass | Off the glass · Far back wall |
| The serve's lines | Server's bounce at 0.47 s (frame 14), behind the line: p 0.97, no call (0.40 < 0.90) | Server's bounce behind the line (at 0:00): leans yes, not called (0.40) (the "Server: team_B_left" line dropped: the serve's own line names the server) |
| The stats line | Rally 1 · 0:12 · hits A 6, B 0 · bounces 3 near, 3 far | Rally 1 · 0:12 · hits: far team 6, near team 0 · bounces: 3 near, 3 far |
| Before the log | ... picks it up at 14.41 s: serve at 0.00 s ... | ... picks it up at 0:14: serve at 0:00 ... |
| The players' boxes | team_A_right | Far team, left (where each plays in this rally) |
| A row the log leaves out | Serve (found where it lands, its own bounce not seen; not in the rally log) | Serve · Far team, left · not in the rally log |

A serve's verdict is now said like a bounce's in/out ("Serve · ... · Can't tell", not "... · Serve: Can't tell"),
which also shortens the list's serve item. The list's "Likely it happened (0.68)" stays off the video (the data's
badges never had it; the lines stay short over the picture). The ids, the data's own badges and the full legend stay
in Advanced (the player table and the full event log).

**Stills, before and after** (the video with its overlay, 1920 x 1080 page), `demo/qa/p/words/`:
`eval20_bounce_{before,after}.png` (0:26), `eval20_hit_{before,after}.png` (0:20), `kuwait15_bounce_{before,after}.png`
(0:01), `kuwait15_hit_{before,after}.png` (0:14).

**The rendered videos keep their words** (not re-rendered). Where a visitor can see them: the demo site ships no reel
(`scripts/export_site.py` copies only the page's files; `demo/media/demo_reel_*.mp4` stay local), so only in the app,
as the "video with the overlay burned in" download of a run, which was in the run page's banner above the video. It
moved into Advanced, just before the full event log, with one line: "It is drawn with the pipeline's own words, as
in the full event log below (...), not the plain words of the video above." (scripts/app.py `OVERLAY_DOWNLOADS`; new
test `tests/test_app.py::test_the_overlay_videos_download_is_in_advanced_with_its_note`, and one new assertion in
`test_a_run_page_shows_progress_until_done_then_the_viewer`: no download offered when no overlay video was made).

**The page test's changed assertions** (`tests/js/demo_page.js`), each computed from the same rows:

1. "the header on top at <frame>" and "gone at the log" (session L's line before the log): the data's text with its
   seconds as m:ss, instead of the text as it is.
2. `badge "..." drawn at frame <f>`: the list's words for that row (what · who or where · call), instead of the data's
   badge.
3. `serve line "..." drawn`: each of the serve item's plain lines, instead of the data's lines, plus their count (the
   data's lines less the server's).
4. `"..." drawn at frame 0` (K2's line before the first tag): its seconds as m:ss.
5. `statsLine(12)`: "Rally 1 · 0:00 · hits: <side> team 1, <side> team 0 · bounces: 0 near, 1 far", the sides read
   from the clip's players, instead of "hits A 1, B 0".

New: every shown tag on all 8 clips is drawn once on its own frame as its own panel line, equal to the list item's
words, starting with the row's event word, with each call's words from the data; and no `team_A`/`team_B` id is drawn
on the video. Every other assertion is unchanged. Four mutants of app.js fail the test: the old badge, an id on a
player's box, the serve lines raw, the seconds not as m:ss (`data/scratch_p/mutants.py`).

**Deck stills:** retaken after item 6 (the footer and its links are on the pages), see item 6.

## Item 3b: how points end, and a first look at sound (read-only; nothing tuned)

### How the 12 eval points end

The 12 eval rallies version 1.1's point call was scored on (a winner labelled). The call and its reason from
`results_v1_1/rallies/`; "by eye" from close-ups at full resolution around every labelled contact after the label's
last racket hit, with the whole frame 2 s after it and at the shot's end (`demo/qa/p/endings/crops_<shot>.jpg`), and
the wide sheets the brief asked for, a still every 0.2 s from 1 s before the last logged hit (or the label's, when the
log missed the last hits) to 3 s after (`eval_shot_<shot>.jpg`; their tiles are too small to see the ball, hence the
close-ups). The players' speeds come from the tracks (0.5 s displacement of each foot point); the cut is the shot's
end. `data/scratch_p/endings.py`, `ending_crops.py`; the numbers in `demo/qa/p/endings/endings.json`.

| Eval | Won by | Version 1.1's call (its reason) | How it ended, by eye | Label's end | Cut after the last hit | All four walking 2 s after |
| --- | --- | --- | --- | --- | ---: | --- |
| 18 | far | leans far, 0.01 (double bounce, near side): right | **Double bounce**, near side, after the near side glass | double bounce | 6.1 s | yes |
| 20 | far | leans far, 0.17 (double bounce, near side): right | **Double bounce**, near side, off the side glass | double bounce | 3.8 s | no (a near player sprints) |
| 39 | far | no call (no two bounces in a row after the last hit) | **Straight out:** the near player's lunging return into the fence on her own side | mesh | 3.5 s | no |
| 41 | far | leans far, 0.00 ("ball hit a near player"): right winner, wrong reason | **Double bounce**, near side (the log missed the rally's last 5 s) | double bounce | 4.1 s | no |
| 43 | near | leans near, 0.06 ("own mesh: dead ball"): right winner, wrong reason | **Straight out:** the far player's ball into the near back glass before bouncing | wall first | 2.9 s | yes |
| 45 | far | no call (nothing logged after the last hit) | **Can't tell:** the label ends the rally 0.2 s after the last hit, cut before its end (the shot runs on) | net | 6.3 s (the shot) | no |
| 62 | far | leans near, 0.14 ("fell on the hitter's own side"): **wrong** | **Straight out:** the near team's return into the far fence before bouncing | mesh | 6.4 s | no |
| 63 | near | no call (no racket hit seen) | **Likely out after a bounce:** the near player's diving volley bounces far and rises to the top of the far glass | unclear | 5.8 s | no |
| 65 | far | no call (one bounce after the last hit) | **Can't tell:** a scramble at the net (it touches the net, bounces on both sides) | double bounce | 6.1 s | not measured (two far players untracked) |
| 67 | far | leans far, 0.30 (double bounce, near side): right | **Double bounce**, near side | double bounce | 2.6 s | yes |
| 84 | near | no call (nothing logged after the last hit) | **Can't tell:** off the far back glass, then bouncing on unplayed; which came first is unclear | wall first | 3.6 s | yes |
| 86 | near | leans near, 0.10 ("glass before the floor, near side"): right winner, wrong reason | **Net:** the far team's ball into the net, after more hits than the labels hold (the tournament point) | net | 11.1 s | no (play goes on) |

- **By eye: 4 double bounces** (18, 20, 41, 67), **3 straight into the glass or the fence** (39, 43, 62), **1 likely
  out after a bounce** (63), **1 net** (86), **no player hit**, **3 can't tell** (45 cut, 65 and 84 unclear from
  stills). So 8 of the 12 points end without a double bounce the camera shows, and the point call (built on a seen
  double bounce) has nothing to read on them. Version 1.1's reason is right on 3 of 12 (18, 20, 67); its leaning on
  6 (41, 43 and 86 by another rule), wrong on 1 (62), no call on 5.
- **The broadcast never cuts within 2 s of the last hit:** 0 of 12 (2.6 to 11.1 s, median 4.9 s). Highlights cut
  *rallies* (45: the label says the rally was cut before its end) more than they cut right after the point.
- **All four players under walking speed** (1.5 m/s) 2 s after the last labelled hit: 4 of 11 measured (18, 43, 67,
  84). But 2 s after the earlier labelled hits of the same rallies it is 16 of 75 (21%): on its own a weak sign of a
  point's end. Seen on the close-ups: the far pair touch hands at the end of 18 and 20; at 86 the near pair drop their
  rackets and embrace; at 39 and 62 a loser puts hands on hips or head.

### Sound, a first look

| File | Audio track (ffprobe) |
| --- | --- |
| The 8 demo clips as the page serves them (`demo/media/<id>.mp4`, cut by `padel.viz.media`) | none |
| The Rotterdam source (`MO6ZyevAtdU.mp4`: the 6 Rotterdam clips and all 5 labelled dev rallies) | AAC, 44.1 kHz, stereo (commentary and the court) |
| The Kuwait window as downloaded (yt-dlp format 137) | none |

**Clicks against the labelled dev hits** (the 5 dev rallies, the source's audio; `data/scratch_p/sound.py`, settings
fixed before looking: 1 to 8 kHz energy, a click where its rise is over the median + 6 MAD of the rises, clicks at
least 0.12 s apart):

| Dev rally | Labelled racket hits | With a click within 2 frames | Clicks | Clicks with no labelled hit near (of them near a labelled bounce or wall) |
| --- | ---: | ---: | ---: | ---: |
| 7 | 1 | 0 | 21 | 21 (3) |
| 30 | 5 | 3 | 69 | 66 (10) |
| 34 | 5 | 3 | 29 | 26 (0) |
| 50 | 1 | 1 | 38 | 37 (6) |
| 80 | 7 | 6 | 74 | 68 (5) |
| **All** | **19** | **13 (68%)** | **231** | **218 (24)** |

At this many clicks (about 1.4 a second) a random moment has a click within 2 frames 42 to 47% of the time, so 68% is
above chance but far from a hit detector, and 94% of clicks are not labelled hits (missed hits were never added to the
labels, so a few are real hits; bounces, the glass, footsteps, the crowd and the commentary make the rest). A lower
threshold (3 MAD) gives the same 13 of 19 with 270 clicks. My first run had a bug (the median of the rises was 0, so
every peak was a click); fixed before these numbers.

**The spectrograms** (`demo/qa/p/sound/spectrogram_<clip>.png`, the 6 Rotterdam clips, the rally log's hits marked):
the court is audible under the commentary: sharp broadband stripes to 8 kHz (impacts) beside the commentary's
harmonic stacks (0.3 to 5 kHz); many logged hits sit on a stripe, and many stripes fall between hits. On the three I
looked at (eval 20, eval 67, dev 80) a loud broadband wash (the crowd and the commentator) fills the last seconds,
starting at or a little before the point's end (eval 67: about 1.5 s before the final hit).

## Item 4: LIMITATIONS.md, current

Added only, each dated 2026-12-08 (session P); nothing removed or reworded (committed b0e5545). Lines 1 to 205 read by
me; every line of the rest read by a read-only helper with the ten topics, which found no other overlap.

| Topic | What was there | Added |
| --- | --- | --- |
| The serve (session L) | the logged serve is the return on eval 18, Kuwait 3, eval 20; the labels "may share the mistake" | the counts: 3 of the 6 logged serves on the demo clips are a later shot or the return; the page's own-bounce test flags all 3 and passes the 3 real ones; the labels are wrong on both eval clips (6126, 4041); kept a finding, so the eval serve figures are softer than they look; the test is on the page, not in the calls |
| Version 1.2 (session L) | both rules stopped on dev, unscored, with the two reasons | nothing: already there |
| The 3D | K3's and L's entries (the 12 px bound, the 26 px median) | 76 of 78 eval 20 flights pass physics but display only; 26 px against the 12 px bound, so a switch; the calls use the single flights, 25 of 54 of which break a check |
| Re-encodes (session M) | the lossy rewrite tipped a clip's court fit into "no court" | the same pixels reproduce the demo exactly (49 of 49, 59 of 59); a lossy re-encode moved a quarter to a third of the events and flipped calls near a threshold |
| Other venues (session N) | Madrid's wrong court, the fallback's assumptions, frame rates, the time box | item 2's change and what it refuses on Rotterdam (3 of 2,446 samples, no shot); a new entry from N's report: beyond the court every Madrid call abstains, the camera twice as far, a WPT far player unboxed |
| The pose model's licence | nothing | RTMPose-m body7 states no licence, 4 of 7 training sets research-only; the hosted app is a free, non-commercial demo, credited |
| How points end | nothing | item 3b's count (4 of 12 double bounces), what a later version could read, the walking cue's weakness (21% after earlier hits) |
| Sound | nothing | not used; which files carry sound; 13 of 19 dev hits with a click within 2 frames against 42-47% chance |
| Players' reactions | nothing | not used; hands touch after most points won or lost; broadcasts cut to a close-up |
| YouTube | the time-box fix; old download notes | both modes since O; whether YouTube answers the hosted app is not known until deploy day; both match videos refused from India on 7 Dec |

Three dated notes where an old line is now out of date: the page has run in headless Chrome since session J (the
"only run in node" entry), the app's rewrite is lossless (the run_video assumption), and the Version 2 list's "hosted
upload page, uploads only" is built and takes YouTube links.

## Item 5: the README for a reviewer

Committed 0b36da7. The first screen: a paragraph on what this is, the three links ("Live page:" with `LIVE_PAGE_URL`,
the form item 7's script replaces; "Live app:" with `LIVE_APP_URL`, exactly as go_live.py's pattern matches, checked;
"Deck (PDF): docs/deck.pdf"), the scoring command, the headline table with the file each number comes from
(bounces on the 14 eval rallies, the 0.90 abstention, version 1.1's point call, the serve finding), and the brief's
deliverables with where each is. Section 5 says both modes' limits (length, size, frame rates, the main camera),
YouTube in both modes (times with a colon or none; 10 minutes locally, 60 seconds hosted; checked on deploy day from
the hosted app), the daily cap, and other venues (another colour fitted by the fallback, a grey court refused, a
camera farther back leaving most calls at "Can't tell", the line check on every shot). New: **Credits** (each model,
dataset and video with its source and licence, matching SOURCES.md) and **Submitting** (the order, with item 7's
command). Removed as out of date: the old "Start here" bullets (their facts are in the table), "About 480 tests",
YouTube only on your own computer, the Version 2 list's "hosted page, uploads only".

**Each command checked by running it:** the scoring command on the frozen logs writes a JSON identical to
docs/results/eval.json in every field but meta, and **now prints the frozen numbers** (it printed only "wrote ...";
scripts/score_eval.py prints scripts/headline.py's rows, the same cells as eval.md's headline table: 72.2% [52.4,
91.7] (13/18), 6.8% [2.9, 10.9] (13/191), ... 0 calls at 0.90, 5 of 8 by their leaning; new test
`test_score_eval_prints_the_headline_it_wrote`; `headline.at_threshold` answers "n/a" for a curve with no calls, which
only the tests' tiny split has); `--write-md` gives the same tables as eval.md (only the title and the run line
differ); `scripts/download.py --check` ("Everything is in place": the six weights and the video by SHA-256); the
pipeline on a video through `scripts/run_clip.py` (item 2's Madrid runs) and `run_video.py --help`; the app in local
mode on 8011 (home with the YouTube box, a sample: 200) and in hosted mode on 8010 (item 8); the tests (item 8). Not
run: a fresh clone and `pip install` (no network installs in this session; session I's fresh-clone check is the
last).

## Item 6: the footer

Committed 595db29. "Models: RF-DETR (Roboflow), RTMPose (OpenMMLab), WASB, TransNetV2, OpenCLIP. A free,
non-commercial demo." with a link to the README's credits, in the footer of the demo page (and so of the app's
samples and runs, which serve it), the app's home, and the app's progress page (which had no footer). `METHOD_URL` =
the README, `DECK_URL` = docs/deck.pdf on GitHub, in demo/app.js and upload/home.js. docs/GO_LIVE.md's licence
question: decided (7 Dec: hosted as a free, non-commercial demo, credited on its pages), its facts kept; docs/DEPLOY.md
points to it. New test file `tests/test_footer.py` (all three footers; the same two links in both scripts).
**Re-exported:** `scripts/export_site.py --out dist/site_p --serve-check` (50 files, 92.5 MB, 51 URLs fetched byte for
byte); against the previous site (`data/scratch_p/compare_sites.py`, session O's, copied): **all 41 page-data files,
videos and stills byte-identical**, only app.js and index.html differ, no file under demo/data/ changed since
9c20e87; swapped in as dist/site, the previous kept as **dist/site_before_p**.

**The four deck stills, retaken** with the new words, the same moments, 1920 x 1080, `demo/qa/p/deck/`:
`1_home.png` (the app's home, hosted mode), `2_eval20_bounce.png` (eval 20 at 0:26: on the video "Bounce · Near side,
left · Leans in, not called (0.57)", the players "Far team, left" and so on, the list beside it saying the same),
`3_flight_side_view.png`, `4_scouting.png`. No console error while taking them.

## Item 7: the last links script

Committed 0e86119. `scripts/final_links.py --page <https://….pages.dev> --deck <the PDF> [--dry-run]`:

- checks its inputs first (an https link; a PDF, by its first bytes, under 20 MB; the README's "Live page:" line) and
  refuses with the reason, changing nothing;
- writes the link into the README's "Live page:" line (its first word, so a second run updates it) and the exact
  placeholder anywhere in docs/*.md or the pages' HTML (none today; old reports only mention its name);
- copies the PDF to docs/deck.pdf;
- checks that the page answers with the demo's front (its title and its front section) and that the app's link
  (LIVE_APP_URL in demo/app.js) answers, one line each, never fatal;
- commits the changed files by path ("Live page <link> and the deck (docs/deck.pdf), put in by
  scripts/final_links.py"), never pushes; `--dry-run` writes and commits nothing.

Tests (`tests/test_final_links.py`, network mocked, commit recorded): the README line replaced once (go_live's line
untouched, an old report's mention untouched, the deck copied, one commit of README.md and deck.pdf); a non-PDF and a
25 MB file refused with nothing changed; a link that is not https refused; a dry run writes nothing; a link that does
not answer reported, not fatal; a page that is not the front reported. On this repo, a dry run with a `.invalid`
link: only README.md would change, both checks reported ("LIVE_APP_URL ... still empty"), nothing written. Also in
docs/GO_LIVE.md, after the upload step.

## Item 8: the checks (all passed)

- **Fingerprint:** 865 files checked, 0 changed or missing, 0 new: at the start, after every item and at the end.
- **`scripts/calls_versions.py --check`:** version 1.0 rebuilds results/rallies's 46 logs, version 1.1 results_v1_1's
  46; every field but the calls equals the frozen log's on all 46.
- **The whole suite: 705 pass** (689 at session O's end; 16 new: the line check 3, the overlay download 1, the
  scorer's printed headline 1, the footer 4, final_links 7).
- **`scripts/go_live.py http://127.0.0.1:8010 --dry-run`** against hosted mode on this Mac, after items 2, 3 and 6 (the
  app restarted on the final code): every check passed: hosted mode with the YouTube box (60 s; another site refused),
  a 61 s upload refused before anything runs, the home page and two samples with no console error and every panel
  drawn, dev 80's 22.8 s cut uploaded through the page and run to its results (219 s against this Mac's 211 s), the
  JSON download, **55 of the reference's 55 log events within 2 frames, the calls the same on 9 of 9**, and "YouTube
  from the hosted app: works" (from this Mac). It changed no repo file. (Its usual warning: no X-Forwarded-For on this
  Mac, so every visitor counts as one address; go_live checks it again on Modal.)
- **No console error** (`data/scratch_p/sweep.py`, session O's, copied: every clip, both view tabs and the 3D
  presets, every Advanced switch on and off, each Flights and Ball path choice, a seek, a list click, a timeline
  click, the arrow keys and space; at 1280 x 800 and 390 x 844; and a check that the page is never wider than the
  screen): the demo (dist/site, the front and 8 clips) 18 page loads, the hosted app (home, 8 samples, a finished
  run's page) 20, the local app (home, 8 samples) 18: **0 errors in 56**.
- **Cloudflare Pages' limits** (dist/site): **50 files** (limit 1,000), 92.5 MB, **none over 25 MiB**. The five
  largest: media/kuwait_shot_003.mp4 12.60 MiB, media/shot_020.mp4 10.98, media/kuwait_shot_015.mp4 10.56,
  media/shot_018.mp4 10.22, media/shot_032.mp4 8.00.
- **Nothing left running:** the apps on 8010 and 8011, the site servers, the test runs' whole-rally fits (the last one
  stopped with its workers) and every browser are stopped; 8010 and 8011 are free. Your 8003 and 8030 were never
  touched. Free space at the end: 14 GiB (16 at the start: the Madrid runs, the test runs, the stills).
- **One slip of mine, undone at once:** I started a site server on port 8012 (the rules allow 8010 and 8011 only) and
  stopped it within a minute, before it was used; it served the work-in-progress site to this Mac only.

## Left for me

1. **Item 1 found nothing to fix.** If `git push` (step 7) is refused as not a fast-forward, something changed on
   GitHub since 2 Dec (this session could only read the last fetched `origin/main`): stop and look; never force.
2. **Deploy the app:** `cd ~/Computer_vision_test && ~/.venvs/modal/bin/modal deploy deploy/modal_app.py` (the image
   changed in session O, node and yt-dlp, so the first build takes longer; this session changed the app's code and
   pages, a quick layer).
3. **`~/.venvs/padel-cv/bin/python scripts/go_live.py <the app's link>`:** it checks the live app, sets the app's link
   in demo/app.js and the README, re-exports the demo and commits; its last lines say whether YouTube works from the
   hosted app ("YouTube from the hosted app: works" or "YouTube refused the hosted app: <reason>").
4. **Upload `dist/site/` to Cloudflare Pages** (a new project the first time; "Create a new deployment" after). It is
   within Cloudflare's limits (item 8).
5. **Finish the deck:** use the page's link, go_live's last lines and the four deck stills (`demo/qa/p/deck/`:
   1_home.png, 2_eval20_bounce.png, 3_flight_side_view.png, 4_scouting.png), then export it as a PDF (under 20 MB).
6. **`~/.venvs/padel-cv/bin/python scripts/final_links.py --page <the page link> --deck <the PDF>`** (add `--dry-run`
   first to see what it would do): the page link into the README, the PDF to docs/deck.pdf, both links checked, one
   commit, no push.
7. **`git push origin main`** (main only: never `--all`, `--mirror` or `backup-before-rewrite`; after this report main
   is about 180 commits ahead of `origin/main` and 0 behind), then make the repository public in GitHub's settings
   (Settings, General, Danger Zone, Change visibility).
8. **Local folders you can delete once you are happy** (all gitignored; review the list first), 5.9 GB in all:
   - dist/ site copies, about 92 MB each: `dist/site_before_k3`, `dist/site_k3_item2_kept`, `dist/site_before_l`,
     `dist/site_l1`, `dist/site_l1_kept`, `dist/site_l3a`, `dist/site_l3_kept`, `dist/site_before_m`,
     `dist/site_before_o`, `dist/site_o_first`, `dist/site_o_second`, `dist/site_o_wip`, `dist/site_o_live_check`
     (16 MB), `dist/site_before_p`, `dist/site_p_wip`; and `dist/probe_k3.html`, `dist/probe_l.html` (tiny).
   - scratch folders: `data/scratch_k2/` 19 MB, `data/scratch_k3/` 1 MB, `data/scratch_l/` 209 MB, `data/scratch_m/`
     2.5 GB counted (its `image_app/` hard-links the weights, so less is really freed), `data/scratch_n/` 192 MB,
     `data/scratch_o/` 121 MB, `data/scratch_p/` 346 MB (this session's scripts, the Madrid and hosted test runs).
   - test runs: `data/madrid/` 249 MB; `data/uploads/cb6a02bb171c6350`, `98411ae05c320816`, `7413b19f7ce5f447` (1 MB
     each); `data/app_test/` 717 MB **except** `dev80_src24402.mp4`, `go_live_reference.json` and
     `go_live_reference_run/` (go_live.py reads those three).
   - stills and sheets: `demo/qa/k3/` 2 MB, `demo/qa/l/` 120 MB, `demo/qa/m/` 49 MB, `demo/qa/n/` 15 MB, `demo/qa/o/` 53
     MB, `demo/qa/p/` 27 MB (keep `demo/qa/p/deck/` until the deck is done).
   - Keep: `data/demo_v2_rebuild/` (the page's rebuilt block is made from it), `data/go_live/`, `dist/site/`.
