# Point calls, version 1.3 (session S): padel's rules on the contacts that are real

Version 1.3 (`padel.events.calls_v1_3`) changes only the point call; every other field of every log is version
1.1's (`scripts/calls_versions.py --check`). It reads padel's rules as FIP's Regulations (revision 1 January 2017,
the LTA's PDF) number them, after the rally's last real racket hit, and sets aside the logged contacts the
measurements say are not real (the ball's path does not change there; the top of a lob at the picture's edge). Its
confidence is the product of P(real) (the contact finder's p calibrated on dev) and P(side or team) over the
contacts the rule reads; the most it can reach on this pipeline's contacts is 0.64, so it never calls at 0.90.
Why each piece, with its dev table: `docs/decisions.md`, session S, item 3; the diagnosis behind it:
`docs/point_diagnosis_s.md`.

## The default: version 1.1 stays, 1.3 stays beside it

The rule (copied into decisions.md before eval was scored): version 1.3 becomes the page's and the app's point call
if (1) on each of the four clear clips whose deciding contacts the pipeline saw, it calls or leans to the owner's
verdict; (2) on the 5 labelled dev rallies it has at least as many right and no more wrong than version 1.1; (3) on
eval it has no more wrong than version 1.1.

| Your clip | Version 1.1 | Version 1.3 | Your verdict | Deciding contacts seen? | Counts for (1)? |
| --- | --- | --- | --- | --- | --- |
| Rotterdam 2026 · 0:28 (dev 32) | leans far, 0.13 ("fell on the hitter's own side", from a hit that is the ball passing a player): wrong | Can't tell: one bounce on the near side; the near team's return or a second bounce wasn't seen | near | no: the return and both far bounces are in track gaps | no: reported, not forced (1.3 drops 1.1's wrong leaning) |
| Rotterdam 2026 · 0:22 (dev 80) | leans near, 0.13 | leans near, 0.09 ("Fell on the hitter's side", from a phantom far hit at 24941 the path test keeps) | near | yes: the two far bounces | **yes: right** |
| Rotterdam 2026 · 0:21 (dev 30) | leans near, 0.12 ("wall before the floor"): wrong | leans near, 0.09 ("Hit their fence before bouncing"): wrong | far | no: the first near bounce and the last one are in track gaps, the near hit typed "other" | no: reported |
| Kuwait 2026 · 0:27 | Can't tell: nothing logged after the last hit | Can't tell: nothing seen after the near team's last hit | far | yes: the near left player's volley (typed net and other) and the bounce after it | **yes: not reached** |
| Kuwait 2026 · 0:33 | Can't tell | Can't tell (not called, no leaning) | not sure | | (fine) |

**(1) fails on Kuwait 0:27.** Its deciding hit is in the log as "net" and "other", and the near right player's two
logged "hits" after the point (a touch at 4024, and at 4042 the ball's bounce at the net beside him) are the last
hits the rules see. No measurement on the dev labels separates either from a real hit (decisions.md), so fixing it
would be a rule for this clip, which the brief rules out. (2) holds: on the 5 labelled dev rallies both versions
lean on 3, right on 1 (dev 80) and wrong on 2 (dev 30, dev 50), with 2 no calls. (3) holds: on eval both lean right
on 6 and wrong on 1. **So version 1.1 stays the default** (the page, the app's runs, the sample match), and version
1.3 is beside it: `results_v1_3/rallies/`, `scripts/calls_versions.py --write 1.3`, and `DEFAULT_CALLS_VERSION` in
`padel.events.calls_v1_3` is the one line to change if you want it on the page (then `scripts/refresh_display.py`:
only events.json's point fields change on the 8 clips; every overlay.json and scouting.json stays byte-identical,
checked with `data/scratch_s/page_rebuild_check.py --version 1.3`).

## Eval, scored once (12 points with a labelled winner)

The unchanged `scripts/score_eval.py --rallies results_v1_3/rallies` (`docs/results/eval_v1_3.json`, `dev_v1_3.json`:
every figure equals version 1.1's, `eval_v1_1.json` and `dev_v1_1.json`, apart from meta) and
`scripts/leaning_scores.py --split eval` for the leanings:

| On the 12 eval points | Version 1.0 | Version 1.1 | Version 1.3 |
| --- | ---: | ---: | ---: |
| Called (0.90 or above), right | 0 | 0 | 0 |
| Called, wrong | 0 | 0 | 0 |
| Leans, right | 4 | 6 | 6 |
| Leans, wrong | 8 | 1 | 1 |
| No call | 0 | 5 | 5 |

Version 1.0's 12 leanings include 11 at the 0.00 default (an early verdict that play going on had overruled).
Version 1.3 leans right on the same 6 as 1.1 (18, 20, 41, 43, 67, 86) and wrong on the same 1 (62); on 20 and 41 its
reason differs (20: "fell on the hitter's side"; 41: "hit a player", at 0.47). **Not a clean held-out test:** session
P looked at the 12 eval endings by eye (`docs/final_report_P.md`, item 3b), and version 1.3's rules were written
after that; none of your five clips is an eval rally. Nothing was tuned on eval: every number is from dev.

On the 5 labelled dev rallies: version 1.0 leans on 4 (3 right, all four the 0.00 default), versions 1.1 and 1.3
lean on 3 (1 right, 2 wrong); none called.

## Every rally

Version 1.1's call and reason and version 1.3's, the label (dev and eval rallies with a labelled winner) and your
verdict. "Can't tell" is the page's word for a no call. The sample match is session Q's app run of 4:08 to 7:11 of
the Rotterdam video (its shots 6, 8 and 17 are dev 30's, dev 32's and eval 41's rallies, with the same calls). Read with `data/scratch_s/point_calls_v1_3.py`.

| Match | Shot | Split | Demo clip | Version 1.1 | Version 1.3 | Label | Your verdict |
| --- | ---: | --- | --- | --- | --- | --- | --- |
| Rotterdam | 2 | dev |  | Can't tell: nothing logged after the last hit | Can't tell: nothing seen after the far team's last hit |  |  |
| Rotterdam | 7 | dev |  | Can't tell: no racket hit seen | Can't tell: no racket hit seen | far |  |
| Rotterdam | 9 | dev |  | leans near 0.00 (hitter's own side or two hits, far side) | Can't tell: one bounce on the near side; the near team's return or a second bounce wasn't seen |  |  |
| Rotterdam | 11 | dev |  | Can't tell: nothing logged after the last hit | Can't tell: nothing seen after the far team's last hit |  |  |
| Rotterdam | 12 | dev |  | leans far 0.05 (double bounce, near side) | leans far 0.05 (Double bounce, near side) |  |  |
| Rotterdam | 14 | dev |  | Can't tell: no bounce after the last hit | Can't tell: the ball's first bounce after the far team's last hit wasn't seen |  |  |
| Rotterdam | 16 | eval |  | Can't tell: one bounce after the last hit (near side) | Can't tell: one bounce on the near side; the near team's return or a second bounce wasn't seen |  |  |
| Rotterdam | 18 | eval | Rotterdam 2026 · 0:35 | leans far 0.01 (double bounce, near side) | leans far 0.02 (Double bounce, near side) | far |  |
| Rotterdam | 19 | eval |  | Can't tell: nothing logged after the last hit | Can't tell: nothing seen after the near team's last hit |  |  |
| Rotterdam | 20 | eval | Rotterdam 2026 · 0:37 | leans far 0.17 (double bounce, near side) | leans far 0.25 (Fell on the hitter's side) | far |  |
| Rotterdam | 21 | eval |  | Can't tell: no racket hit seen | Can't tell: no racket hit seen |  |  |
| Rotterdam | 23 | straddle |  | leans far 0.13 (double bounce, near side) | leans far 0.10 (Double bounce, near side) |  |  |
| Rotterdam | 25 | dev |  | leans far 0.20 (double bounce, near side) | leans far 0.27 (Double bounce, near side) |  |  |
| Rotterdam | 27 | dev |  | Can't tell: nothing logged after the last hit | Can't tell: nothing seen after the near team's last hit |  |  |
| Rotterdam | 30 | dev | Rotterdam 2026 · 0:21 | leans near 0.12 (wall before the floor, near side) | leans near 0.09 (Hit their fence before bouncing) | far | far |
| Rotterdam | 32 | dev | Rotterdam 2026 · 0:28 | leans far 0.13 (hitter's own side or two hits, near side) | Can't tell: one bounce on the near side; the near team's return or a second bounce wasn't seen |  | near |
| Rotterdam | 34 | dev |  | Can't tell: nothing logged after the last hit | Can't tell: nothing seen after the far team's last hit | near |  |
| Rotterdam | 37 | dev |  | leans far 0.16 (hitter's own side or two hits, near side) | leans far 0.25 (Hit their own fence) |  |  |
| Rotterdam | 39 | eval |  | Can't tell: no two bounces in a row on one side within 75 frames after the last hit (near, far) | Can't tell: one bounce on the far side; the far team's return or a second bounce wasn't seen | far |  |
| Rotterdam | 41 | eval |  | leans far 0.00 (ball hit a player, near side) | leans far 0.47 (Hit a player) | far |  |
| Rotterdam | 43 | eval |  | leans near 0.06 (hitter's own side or two hits, far side) | leans near 0.02 (Hit their own fence) | near |  |
| Rotterdam | 45 | eval |  | Can't tell: nothing logged after the last hit | Can't tell: nothing seen after the far team's last hit | far |  |
| Rotterdam | 47 | eval |  | leans near 0.07 (wall before the floor, near side) | leans near 0.03 (Hit their fence before bouncing) |  |  |
| Rotterdam | 48 | straddle |  | Can't tell: nothing logged after the last hit | Can't tell: nothing seen after the near team's last hit |  |  |
| Rotterdam | 50 | dev |  | leans near 0.04 (hitter's own side or two hits, far side) | leans near 0.15 (Fell on the hitter's side) | far |  |
| Rotterdam | 52 | dev |  | leans far 0.17 (hitter's own side or two hits, near side) | leans far 0.15 (Fell on the hitter's side) |  |  |
| Rotterdam | 53 | dev |  | Can't tell: nothing logged after the last hit | Can't tell: nothing seen after the far team's last hit |  |  |
| Rotterdam | 55 | dev |  | Can't tell: nothing logged after the last hit | Can't tell: nothing seen after the near team's last hit |  |  |
| Rotterdam | 57 | dev |  | leans near 0.04 (hitter's own side or two hits, far side) | Can't tell: nothing seen after the far team's last hit |  |  |
| Rotterdam | 58 | dev |  | Can't tell: no bounce after the last hit | Can't tell: the ball's first bounce after the far team's last hit wasn't seen |  |  |
| Rotterdam | 59 | dev |  | leans near 0.09 (hitter's own side or two hits, far side) | leans near 0.06 (Fell on the hitter's side) |  |  |
| Rotterdam | 60 | eval |  | leans near 0.16 (hitter's own side or two hits, far side) | leans near 0.23 (Fell on the hitter's side) |  |  |
| Rotterdam | 62 | eval |  | leans near 0.14 (hitter's own side or two hits, far side) | leans near 0.16 (Fell on the hitter's side) | far |  |
| Rotterdam | 63 | eval |  | Can't tell: no racket hit seen | Can't tell: no racket hit seen | near |  |
| Rotterdam | 65 | eval |  | Can't tell: one bounce after the last hit (near side) | Can't tell: one bounce on the near side; the near team's return or a second bounce wasn't seen | far |  |
| Rotterdam | 67 | eval | Rotterdam 2026 · 0:25 | leans far 0.30 (double bounce, near side) | leans far 0.40 (Double bounce, near side) | far |  |
| Rotterdam | 70 | straddle |  | leans near 0.25 (hitter's own side or two hits, far side) | leans near 0.25 (Fell on the hitter's side) |  |  |
| Rotterdam | 72 | dev |  | Can't tell: nothing logged after the last hit | Can't tell: nothing seen after the far team's last hit |  |  |
| Rotterdam | 73 | dev |  | leans far 0.01 (mesh after a bounce, near side) | leans near 0.07 (Hit their fence before bouncing) |  |  |
| Rotterdam | 75 | dev |  | Can't tell: nothing logged after the last hit | Can't tell: nothing seen after the near team's last hit |  |  |
| Rotterdam | 77 | dev |  | leans far 0.16 (hitter's own side or two hits, near side) | leans far 0.23 (Fell on the hitter's side) |  |  |
| Rotterdam | 79 | dev |  | leans far 0.14 (double bounce, near side) | leans far 0.10 (Double bounce, near side) |  |  |
| Rotterdam | 80 | dev | Rotterdam 2026 · 0:22 | leans near 0.13 (hitter's own side or two hits, far side) | leans near 0.09 (Fell on the hitter's side) | near | near |
| Rotterdam | 82 | straddle |  | leans near 0.04 (hitter's own side or two hits, far side) | leans near 0.15 (Hit their own fence) |  |  |
| Rotterdam | 84 | eval |  | Can't tell: nothing logged after the last hit | Can't tell: nothing seen after the near team's last hit | near |  |
| Rotterdam | 86 | eval |  | leans near 0.10 (wall before the floor, near side) | leans near 0.11 (Hit their glass before bouncing) | near |  |
| Kuwait | 0 | dev |  | leans near 0.18 (double bounce, far side) | leans near 0.25 (Double bounce, far side) |  |  |
| Kuwait | 3 | dev | Kuwait 2026 · 0:33 | Can't tell: nothing logged after the last hit | Can't tell: nothing seen after the near team's last hit |  | not sure |
| Kuwait | 7 | dev |  | Can't tell: no racket hit seen | Can't tell: no racket hit seen |  |  |
| Kuwait | 9 | dev |  | Can't tell: nothing logged after the last hit | Can't tell: nothing seen after the far team's last hit |  |  |
| Kuwait | 15 | straddle | Kuwait 2026 · 0:27 | Can't tell: nothing logged after the last hit | Can't tell: nothing seen after the near team's last hit |  | far |
| Kuwait | 18 | eval |  | leans near 0.05 (wall before the floor, near side) | leans near 0.02 (Hit their fence before bouncing) |  |  |
| Kuwait | 26 | eval |  | leans near 0.02 (hitter's own side or two hits, far side) | leans far 0.16 (Fell on the hitter's side) |  |  |
| Sample match | 1 | dev |  | leans far 0.20 (double bounce, near side) | leans far 0.27 (Double bounce, near side) |  |  |
| Sample match | 3 | dev |  | Can't tell: nothing logged after the last hit | Can't tell: nothing seen after the near team's last hit |  |  |
| Sample match | 6 | dev |  | leans near 0.12 (wall before the floor, near side) | leans near 0.09 (Hit their fence before bouncing) |  |  |
| Sample match | 8 | dev |  | leans far 0.13 (hitter's own side or two hits, near side) | Can't tell: one bounce on the near side; the near team's return or a second bounce wasn't seen |  |  |
| Sample match | 10 | dev |  | Can't tell: nothing logged after the last hit | Can't tell: nothing seen after the far team's last hit |  |  |
| Sample match | 13 | dev |  | leans far 0.16 (hitter's own side or two hits, near side) | leans far 0.25 (Hit their own fence) |  |  |
| Sample match | 15 | straddle |  | Can't tell: no two bounces in a row on one side within 75 frames after the last hit (near, far) | Can't tell: one bounce on the far side; the far team's return or a second bounce wasn't seen |  |  |
| Sample match | 17 | eval |  | leans far 0.00 (ball hit a player, near side) | leans far 0.47 (Hit a player) |  |  |
| Sample match | 19 | eval |  | leans near 0.06 (hitter's own side or two hits, far side) | leans near 0.02 (Hit their own fence) |  |  |

The same answer (called, leaning or no call, and the side) in both versions on 56 rallies, a different one on 6.
