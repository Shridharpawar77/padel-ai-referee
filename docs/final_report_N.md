# Final report, session N (the app finds the court on other venues)

**This start: 22:58:10 (+04), Mon 7 Dec 2026.** Time rules from it: item 2 starts by 00:58 at the latest; nothing new
but item 5 and the report after 05:58; everything stopped at 07:28; N.done by 07:58.

Start checks: on `main` in /Users/shridharpawar/Computer_vision_test; no other overnight session running (the only
`run_overnight.sh` is N's; three VS Code Claude processes are interactive IDE sessions, left alone; a `python -m
http.server 8030` is yours, left alone); tree clean, HEAD e0acfb0 (session M's last commit; go_live.py has not been run
since); no earlier start of this session (no final_report_N.md). Fingerprint: 865 files checked, 0 changed or missing,
0 new. Free space: 19 GiB.

## Status

| Item | Started | State |
| --- | --- | --- |
| 0. Start checks | 22:58 | done |
| 1. Reproduce and find the cause | 23:05 | **done** 23:35 (cause below; sheets in `demo/qa/n/court/`) |
| 2. The fix | | not started |
| 3. Madrid end to end | | not started |
| 4. Frame rates stated before the upload | | not started |
| 5. Checks and the report | | not started |

## Item 1: why the app found no court

**Three things, in the order they bit.**

1. **The app never ran the part of the video you asked for.** Your three runs tonight (`data/uploads/cb6a02bb171c6350`,
   `98411ae05c320816`, `7413b19f7ce5f447`, their state.json) asked for 0 to 0.40, 1.05 to 2.09 and 2.10 to 2.40. The
   time box (`padel.app_rules.parse_time`) reads a dot as a decimal point, so "2.10" became 2.1 **seconds**: yt-dlp
   fetched 0.3 to 1.04 s from the very start of the video (the 2.10 run: 10 frames, one 0.33 s shot). Those frames are
   a Paris Premier Padel Major rally from the video's opening, in sunlight (`demo/qa/n/court/upload_7413_frame5.jpg`),
   not Madrid. The cold fit refused them ("start not plausible": the whole court is lit, so the near-half guess is
   the whole court; `app_run_2p1s_f4_frozen.jpg`).
2. **The video is a compilation:** yt-dlp reads its title as "The Best POINTS in All of Padel HISTORY" (TOP PADEL,
   7:26, 2024). The Madrid P1 point (Lebron/Galan against Chingotto/Tello, "MADRID P1" on the net) runs from about
   1:07 to 2:09 (`preview_040_130_contact.jpg`, one tile every 3 s). 2:10 to 2:40 is a close-up of Lebron, then a
   Brussels P2 rally on a grey court and a World Padel Tour rally on a blue court (`madrid_130_160_contact.jpg`).
3. **On the real Madrid footage the frozen fit still says "no court", by a narrow margin.** 1:10 to 1:40, fetched
   with the app's own yt-dlp call and rewrite (`data/scratch_n/fetch_clip.py`): one shot (frames 0 to 900, live,
   p_live 0.997, main camera). The fit passed its own check on 76 of 91 samples (84%) at a median 0.30 px, but the
   app counts a shot as calibrated only at 90% (`MIN_SELF_CHECK_OK_SHARE`), so it stops. The 15 samples that fail
   are the first 15 (frames 0 to 140): they have no previous fit to start from, the automatic reference (the cold
   fit on frame 450) failed too, and the cold fit itself passed on only 2 of the 91 samples (frames 150 and 390);
   after frame 150 each sample starts from the previous one.

**Why the cold fit fails on Madrid** (numbers from `data/scratch_n/court_diag.py`, which replays
`padel.court.fit.fit_frame` step by step with the frozen code; JSON lines in `data/scratch_n/diag_*.jsonl`):

| | Rotterdam dev 80 (f341) | Kuwait (f679) | Madrid 1:10-1:40 (f450) | WPT court, 2:10-2:40 (f691) |
| --- | --- | --- | --- | --- |
| Floor colour (OpenCV H, S, V, median of the lower middle) | 102, 240, 208 | 110, 206, 236 | **112, 222, 231** (H 112-113) | **114**, 203, 253 (H 111-116) |
| Floor mask (frozen: H 95-112, S >= 150, V >= 190), share of the frame | 24.7% | 26.6% | 16.1% | 12.9% |
| Its three largest regions (a region counts from 3%) | 8.3, 6.0, 5.9% | 9.4, 6.2, 5.6% | 4.7, 4.0, 2.4% | 4.1, 3.8, 1.5% |
| Near-half hull | 4-sided | 4-sided | **not 4-sided** | **none** (the kept regions' hull is under 10% of the frame) |
| White-line mask, pixels | 126,617 | 171,129 | 86,234 | 92,601 |
| Straight segments in the line mask (diagnostic only; the fit uses none) | 235 | 316 | 188 | 195 |
| Best fit's median line error (bound 4 px) | 0.21 px, ok | 0.31 px, ok | none | none |
| Refused because | | | no 4-sided quad | no near-half hull |

- **The lines are there** (your point): the white-line mask finds Madrid's lines (`madrid_f450_frozen.jpg`, bottom
  left). The fit never gets to them: it needs a first guess from the near half's floor, and that guess is what fails.
- **(a) The floor colour.** The frozen range (95 to 112) was set on Rotterdam (102). Madrid's floor sits on its top
  edge (half its pixels at 113), so the mask loses about a third of the floor (16% of the frame against Rotterdam's
  25%). Your hint was right about the colour.
- **(b) The court's size in the picture.** Madrid's camera shows the near half at about 17% of the frame against
  Rotterdam's 23%. The painted lines (service line, centre line) and a player cut the near half's floor into
  pieces, and at Madrid's scale each piece is under the 3% minimum (`FLOOR_MIN_COMPONENT_SHARE`), so the hull loses
  a service box and is not 4-sided. **Widening the hue alone does not fix it:** at 104 to 120 the mask grows to 21%
  but the hull is still not 4-sided on all 6 frames tried (`madrid_f450_hue104_120.jpg`). Joining the pieces too (a
  closing wider than a painted line) makes the cold fit pass on all 6 (`data/scratch_n/try_close.py`).
- **The WPT court in 2:10 to 2:40** is the pure colour case: hue 114, outside the range; with the range centred on
  its own hue the cold fit passes on 3 of 3 frames (0.0 to 0.24 px). **The Brussels grey court** has no coloured
  floor at all (the mask is empty; `w130_brussels_f233_frozen.jpg`), and the pre-label did not call it the main
  camera.

**Session M's "short clips often get no court" is a related but different cause.** On Rotterdam the colour is well
inside the range and the mask is whole, but the cold fit is fragile anyway: on the 540 to 560 s cut
(`diag_rot540.jsonl`), of 6 frames, 1 passed (0.0 px), 3 converged 23 to 28 px off, 1 had no 4-sided quad and 1 (a
different camera) had no floor. A long run hides this (many shots, 8 reference frames, each good sample carried to
the next); a short clip has few tries, so a few failures at a shot's start drop it under 90%. Madrid adds the colour
and the size on top, so there the cold fit fails nearly everywhere.

Clips (ffprobe): the app's 2.10 run: 1920x1080, 30 fps, 10 frames, 0.33 s. Madrid 1:10-1:40 and 2:10-2:40: 1920x1080,
30 fps from YouTube (yt-dlp's best 1080p), rewritten by the app's rewrite to 29.97 fps, 900 frames, 30.03 s. All
under `data/madrid/` (gitignored).
