# Final report, session K (Saturday 5 Dec 2026: the side view draws the whole rally, the serve's details, where the ball is now)

Started **11:44:02 (+04)**, Sat 5 Dec 2026. Deadlines: start nothing new 13:29; stop everything 13:59; K.done by 14:14.
Folder /Users/shridharpawar/Computer_vision_test, branch main, clean tree at f830b9c. Free space: 17 GiB at the
start, 16 GiB at the end. Fingerprint at the start: 865 files checked, 0 changed or missing, 0 new.

**Read this first: the session paused.** It stopped at about 11:55, while I was reading the serve checks for
item 3, and was resumed at **14:22**, 8 minutes after the 2 h 30 min end. The plan says to go straight to the
report, so I did. **Only item 1 ran** (its fits ran on by themselves while the session was paused). **The page is
unchanged:** no switch, no whole-rally fit on the side view, no "ball now" dot, no serve block, no rebuild. Session
J's `dist/site/` is still the one to upload.

## Status

| Item | Started | State |
| --- | --- | --- |
| 1. Whole-rally fits | 11:45 | **done**: 6 of 8 clips finished, 2 stopped at the 75-minute limit with their finished chains kept |
| 2. Side view draws the whole rally | not started | **not done** (session paused; past the end on resume) |
| 3. The serve's details | 11:50 (reading only) | **not done**: read the serve log rows and `padel.events.serve_calls`; nothing written |
| 4. Rebuild | not started | **not done**; nothing on the page changed, so nothing needed rebuilding |
| 5. Report and finish | 14:22 | done: this report, tests, fingerprint, commit, K.done |

## 1. The whole-rally fits (session I's version 2, unchanged)

- **Script:** `scripts/v2_demo_fit.py <clip>`. It imports `scripts/v2_preview.py`'s own steps (knots at the
  asserted contacts and the track's sharp turns, chains split at gaps over 15 frames, start guesses, and
  `padel.v2.rally_fit.solve_chain` with the same 600-evaluation budget per solve), so the solver is session I's.
  It writes `data/demo_v2/<clip>.json` after each chain: per chain its knots (each marked asserted, turn,
  inserted by the fit, or chain end), evaluations, status and time; per flight its knots, its path (m, one point
  per clip frame), the side view's own failed checks and the solver's reprojection RMS.
- **Run:** one process per clip, one thread each (`OMP_NUM_THREADS=1`, `VECLIB_MAXIMUM_THREADS=1`), from
  `data/scratch_k/launch_k.py`, each stopped after 75 minutes; logs in `data/scratch_k/`.
- **Dev 32 reused:** its contacts, track and flights are unchanged since session I (J's calls 1.1 changed only
  the rally and point rows), so session I's stored fit was copied into the same format
  (`--reuse-session-i`); it has no per-flight solver RMS.
- **A slip, fixed:** the Kuwait clips first read Rotterdam's cameras for the same shot number and found no chain
  (10 s, no output used). The script now reads `data/runs/kuwait_2026/derived` for Kuwait clips; relaunched at
  11:46.

| Clip | Chains solved | Finished | Solve time | Flights passing the side view's checks | Frames of path passing | Knots the fit inserted | Per-flight solver RMS, median / worst |
| --- | --- | --- | --- | --- | --- | --- | --- |
| eval 20 | 12 of 12 | yes | 56.1 min | 76 of 78 | 945 | 48 | 7.7 / 211.6 px |
| eval 18 | 5 of 6 | **no** (stopped at 75 min, in chain 6) | 34.6 min for the 5 | 31 of 35 | 387 | 26 | 5.1 / 200.6 px |
| eval 67 | 6 of 6 | yes | 29.2 min | 46 of 48 | 652 | 35 | **19.1** / 407.2 px |
| Kuwait 3 | 6 of 6 | yes | 66.4 min | 65 of 66 | 908 | 47 | 7.9 / 135.6 px |
| Kuwait 15 | 2 of 4 | **no** (stopped at 75 min, in chain 3) | 24.8 min for the 2 | 22 of 23 | 272 | 16 | 7.0 / 100.0 px |
| dev 32 | 5 of 5 | yes (session I) | 27.0 min | 40 of 42 | 583 | 31 | n/a (not kept by session I) |
| dev 80 | 5 of 5 | yes | 37.2 min | 54 of 54 | 620 | 43 | 9.2 / 145.9 px |
| dev 30 | 7 of 7 | yes | 15.3 min | 32 of 32 | 341 | 17 | 6.4 / 154.1 px |

Read as: on every clip the physics checks pass almost everywhere (as on dev 32 in session I), and the fit
inserts many knots of its own (17 to 48 per clip). **Not checked against the video:** no crop sheet, no
comparison with the checked flights, no RMS bound chosen. Eval 67's median per-flight RMS (19.1 px) is about
twice the others' and would need a look before the page shows it. The worst flights (100 to 400 px) are flights
that do not explain their pixels at all; a display bound (the plan's 12 px start) would hide them.

## 2. The side view draws the whole rally: not done

Nothing built. No default chosen, no RMS bound chosen, no stills. The page still draws the checked flights only.

## 3. The serve's details: not done

Read only, nothing written. What I learned, for the next session:

- The log already has what the serve block needs. Eval 20's serve row (clip frame 432) carries `who`
  (`team_A_right`, the far side) and five calls: `below_waist` (p 0.37, abstains), `bounce_behind_line` (the
  server's own bounce behind the line, p 1.00 but the event's p 0.43), `server_behind_line` (p 1.00, same),
  `lands_in_box` ("no call: serve bounce not seen") and the verdict `serve` ("no call: not seen: lands in box").
- The server's bounce frame itself is in the serve's evidence (`padel.events.serve_calls.serve_calls` passes
  `bounce["frame"]` to `bounce_behind_line_call`); whether the page data keeps that evidence frame was not
  checked.
- No "before the first tag" sheets were made.

## 4. Rebuild: not done

The page is unchanged since session J, so session J's `dist/site/` (37 files, 90.9 MB) stands.

## Tests, fingerprint, what changed on the page

- **Tests:** the whole suite once at the end: **533 passed** in 27 s (189 warnings, as before). No new test: `scripts/v2_demo_fit.py` only calls session I's tested solver.
- **Fingerprint** (after item 1 and at the end): 865 files checked, 0 changed or missing, 0 new.
- **The page:** unchanged. Nothing under results/, labels/, configs/, data/derived/events/ or docs/results/ was
  written; nothing was scored. Ports: none used (no server started).
- **Committed:** `scripts/v2_demo_fit.py`, this report, and the session K section of `docs/decisions.md`. The
  fits' results (`data/demo_v2/`) and logs (`data/scratch_k/`) are gitignored.

## Left for me, in order

1. **Everything from session J's list still stands** (make the repository public and push `main`, never
   `backup-before-rewrite`; fill LIVE_PAGE_URL and DECK_URL; upload session J's `dist/site/`; the deck).
2. **Decide whether the whole-rally fit goes on the page at all.** The fits are ready in `data/demo_v2/` for all
   eight clips (two unfinished). Before any page work: one crop sheet of dev 80 or dev 30 with the fitted path on
   the video, and an RMS bound chosen on dev 32, 80 and 30. Eval 67's high RMS needs a look.
3. **To finish eval 18 and Kuwait 15:** re-run `scripts/v2_demo_fit.py shot_018` (or `kuwait_shot_015`) with no
   time limit; each needs more than 75 minutes on one core.
4. **Items 2 and 3 of the session K plan** (the switch, the "ball now" dot and label, the serve block, the
   "before the first tag" sheets) are not started.
5. **Local copies to delete once you are happy:** `data/scratch_k/` (launcher and logs), plus session J's list.
