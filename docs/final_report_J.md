# Final report, session J (Saturday 5 Dec 2026: tags on time, a point call that reads the bounces, missed bounces counted)

Brief: `~/padel-overnight/overnight-J.md`. Decisions with reasons: `docs/decisions.md`, section
"2026-12-05, session J".

Started **10:16 on Sat 5 Dec** (UTC+4, the Mac's clock; `date` read 10:16:21) on `main` in the right
folder; the tree was clean; fingerprint at the start: 865 checked, 0 changed or missing, 0 new.
Free space at the start (`df -h ~`): **16 GiB**. Time limits: nothing new after 13:01, everything stops
at 13:31, the report by 13:46.

## Status

| # | Item | Started | Status |
| --- | --- | --- | --- |
| 0 | Start checks | 10:16 | done: right folder, `main`, clean tree, fingerprint unchanged, 16 GiB free |
| 1 | Tags on time | 10:17 | done: no clock fault; the panel showed the newest line on top, so a tag reached the panel's fixed bottom line a median 55 frames late; now the newest line sits there from its own frame |
| 2 | Point call, version 1.1 | 10:50 | in progress |
| 3 | Bounces the page shows | | not started |
| 4 | Two wording fixes | | not started |
| 5 | Rebuild | | not started |
| 6 | Report and finish | | not started |

`demo/qa/` and `data/` are gitignored, so every sheet named below is on this Mac only.

## 1. Tags on time

**Cause.** Not a clock: the page's frame equals the video's own frame on every presented frame (2,955 frames
of the three eval clips, played in headless Chrome), every tag is drawn from its logged frame, and the logged
frames are a median 0 frames (range -4 to +2) from the contact as the video shows it, with no growth over
time (every file is 29.97 fps, starts at 0 and has the frame count the page assumes). **The panel's order
was the cause:** it put the newest line on top while its bottom edge is fixed, so the line on that edge was
the oldest, and a tag moved down onto it only as older lines expired 2.5 s after their own events: a median
55 frames (1.8 s) after the visible contact. The event list highlighted every row of the last 2.5 s alike.

**Fix.** The newest line now sits on the panel's fixed bottom edge from its own frame, older lines dimmed;
in the event list only the newest event's rows are "current", older rows still in the panel a lighter
"recent". The video renderer follows the same order (the reels are re-rendered in item 5).

**Timing table** (clip frames at 29.97 fps; "visible" read off the crop sheets
`demo/qa/j/lag_0{20,18,67}_{a,b}.jpg`; page frames from headless-Chrome play logs, before on session I's
site, after on the fixed export; in brackets, frames after the visible contact):

| Clip | Event | Visible | Logged | Before: drawn / bottom line / row read as now | After: drawn / bottom line / row read as now |
| --- | --- | --- | --- | --- | --- |
| eval 020 | serve hit, far | 436 | 432 (-4) | 432 (-4) / 432 (-4) / 432 (-4) | 432 (-4) / 432 (-4) / 432 (-4) |
| eval 020 | floor, near | 687 | 687 (+0) | 687 (+0) / 690 (+3) / 690 (+3) | 687 (+0) / 687 (+0) / 687 (+0) |
| eval 020 | floor, near | 792 | 792 (+0) | 792 (+0) / 850 (+58) / 850 (+58) | 792 (+0) / 792 (+0) / 792 (+0) |
| eval 020 | racket, near | 1003 | 1004 (+1) | 1004 (+1) / 1068 (+65) / 1068 (+65) | 1004 (+1) / 1004 (+1) / 1004 (+1) |
| eval 020 | floor, near | 1065 | 1065 (+0) | 1065 (+0) / 1083 (+18) / 1083 (+18) | 1065 (+0) / 1065 (+0) / 1065 (+0) |
| eval 020 | floor, near | 1105 | 1105 (+0) | 1105 (+0) / never / never | 1105 (+0) / 1105 (+0) / 1105 (+0) |
| eval 018 | floor, near | 175 | 177 (+2) | 177 (+2) / 244 (+69) / 244 (+69) | 177 (+2) / 177 (+2) / 177 (+2) |
| eval 018 | racket, near | 743 | 743 (+0) | 743 (+0) / 806 (+63) / 806 (+63) | 743 (+0) / 743 (+0) / 743 (+0) |
| eval 018 | floor, near | 835 | 835 (+0) | 835 (+0) / 890 (+55) / 895 (+60) | 835 (+0) / 835 (+0) / 835 (+0) |
| eval 018 | racket, near | 848 | 848 (+0) | 848 (+0) / 901 (+53) / 910 (+62) | 848 (+0) / 848 (+0) / 848 (+0) |
| eval 018 | floor, near | 1057 | 1057 (+0) | 1057 (+0) / never / never | 1057 (+0) / 1057 (+0) / 1057 (+0) |
| eval 067 | floor, near | 16 | 15 (-1) | 15 (-1) / 84 (+68) / 84 (+68) | 15 (-1) / 15 (-1) / 15 (-1) |
| eval 067 | floor, near | 366 | 366 (+0) | 366 (+0) / 408 (+42) / 408 (+42) | 366 (+0) / 366 (+0) / 366 (+0) |
| eval 067 | floor, near | 544 | 544 (+0) | 544 (+0) / 599 (+55) / 599 (+55) | 544 (+0) / 544 (+0) / 544 (+0) |
| eval 067 | floor, near | 706 | 708 (+2) | 708 (+2) / 760 (+54) / 762 (+56) | 708 (+2) / 708 (+2) / 708 (+2) |
| eval 067 | floor, near | 728 | 730 (+2) | 730 (+2) / never / never | 730 (+2) / 730 (+2) / 730 (+2) |
| eval 067 | floor, near | 752 | 752 (+0) | 752 (+0) / never / never | 752 (+0) / 752 (+0) / 752 (+0) |

Bottom line after the visible contact: **before a median 55 frames (max 69, 4 never); after a median 0 (max 2)**.
The serve on eval 20 is logged 4 frames before the racket meets the ball (a pipeline matter, not moved).
