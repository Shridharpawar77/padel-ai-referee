# Final report, session K3 (Sunday 6 Dec 2026: finish session K2: the side view draws the whole rally)

Started **06:58:21 (+04)**, Sun 6 Dec 2026. Start nothing new but item 3 and the report after 11:28; stop
everything at 12:28; K3.done by 12:58. Folder /Users/shridharpawar/Computer_vision_test, branch main, at 7a69370.
Free space at the start: 15 GiB. Fingerprint at the start: 865 files checked, 0 changed or missing, 0 new.

## Status

| Item | Started | State |
| --- | --- | --- |
| 0. Start checks | 06:58 | done: K2's runner stopped (it was sleeping between retries; no Claude process); K2's uncommitted side-view start kept and built on (patch in data/scratch_k3/k2_uncommitted.patch) |
| 1. The two unfinished fits | 07:00 | done: both had finished on Saturday (eval 18 6 of 6 chains, Kuwait 15 4 of 4); both now on the page |
| 2. Side view draws the whole rally | 07:01 | **done** 07:12: switch, fit drawn by default, turns, ball now, caption; page swapped in (dist/site_before_k3 kept) |
| 3. Rebuild | | not started |
| 4. Report and finish | | not started |

## Item 2: QA, the checked flights against the whole-rally fit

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
