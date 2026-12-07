# Final report, session O (a clean, professional look for the app and the demo page)

**This start: 02:48:49 (+04), Tue 8 Dec 2026.** Time rules from it: item 4 starts by 09:03 at the latest; nothing new
but item 6 and the report after 11:18; everything stopped at 12:18; O.done by 12:48.

Start checks: on `main` in /Users/shridharpawar/Computer_vision_test; no other overnight session running (the only
`run_overnight.sh` is O's; three VS Code Claude processes are interactive IDE sessions, left alone); tree clean, HEAD
4d2f634 (session N's last commit); no earlier start of this session (no final_report_O.md). Fingerprint: 865 files
checked, 0 changed or missing, 0 new. Free space: 17 GiB.

## Status

| Item | Started | State |
| --- | --- | --- |
| 0. Start checks | 02:48 | done |
| 1. Audit | 02:51 | **done** 02:56 (stills in `demo/qa/o/before/`; list below) |
| 2. The results viewer | 02:56 | **done** 03:20, committed 868892f (page tests pass; fingerprint unchanged) |
| 3. The app's pages | 03:20 | **done** 03:24, committed 526ebea |
| 3b. YouTube links in both modes | 03:25 | **done** 03:44, committed 4f42ab6 (tests pass; the real checks on 8010 below) |
| 4. The demo page's front | 03:45 | |
| 5. Checks | | |
| 6. Stills and the report | | |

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
