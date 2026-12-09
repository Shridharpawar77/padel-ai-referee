# Version 1.4 on dev: TrackNetV3 fills WASB's gaps (session U), stopped on dev

Version 1.4 changes only the ball stage: TrackNetV3 fills the gaps in WASB's track (padel.ball.gap_fill; the rule is
in docs/decisions.md, "2026-12-09, session U"). It was decided on the 5 labelled dev rallies, after the freeze, and
**it stopped there: it failed one of the three dev checks on both tries, so it has no eval score.** Nothing was tuned
on eval. It is not on the demo page or in the app. Every number below is dev, in-sample: the split the rule was
decided on.

Reproduce: `scripts/ball_v1_4.py --build --shots 7 30 34 50 80` (data/v1_4/, results_v1_4/rallies/), then
`scripts/measure_v1_4.py --split dev --out data/v1_4/measure_dev.json` (track, funnel, J's count) and
`scripts/score_eval.py --split dev` on results_v1_1's 46 logs with the 5 dev shots' logs swapped for version 1.4's
(`docs/results/dev_v1_4.json`). The crop sheets: `docs/figures/filled_points_dev_v1_4.jpg` (try 2, the final rule)
and `..._try1.jpg`, each with its points and verdicts in the JSON beside it.

## The three checks

The rule allowed one change of one number after a failed check. Try 1 took every TrackNetV3 peak the candidate
files hold (0.05 and up), as the track stage does; try 2 took 0.30 and up, for the reasons in docs/decisions.md.

| Check (all three must hold to go on to eval) | Version 1.1 | Try 1 (0.05) | Try 2 (0.30) |
| --- | --- | --- | --- |
| 1. Labelled bounces in the final track (floor, glass, mesh, net; first labels and added) | 26 of 42 | 38 of 42 | **35 of 42: holds** |
| 2. Filled points on the ball, of 40 drawn at random ("can't tell" counts against) | | 30 of 40, 75% (8 off, 2 can't tell) | **35 of 40, 87.5% (1 off, 4 can't tell): holds** |
| 3. Bounce tags gain more labelled floor bounces than tags with none near them | | +8 against +14 | **+5 against +8: fails** |

## The ball track

Share of each labelled rally's frames (label start to end) with a point in the final track:

| Dev rally (shot) | Version 1.1 | Try 1 | Try 2 |
| --- | --- | --- | --- |
| 7 | 22.2% | 62.3% | 56.3% |
| 30 | 42.9% | 68.4% | 64.5% |
| 34 | 73.8% | 94.5% | 92.4% |
| 50 | 57.1% | 77.0% | 71.6% |
| 80 | 68.4% | 95.5% | 90.1% |
| all 5 (1,941 frames) | 55.8% (1,083) | 81.6% | 76.9% (1,493) |

Filled frames over the 5 dev shots (2,341 frames): 603 on try 1, 435 on try 2.

## Where the labelled bounces are lost (padel.evaluation.bounce_funnel), version 1.1 against try 2

First labels are the proposals the reviewer confirmed; added are the bounces the reviewer added on the second look
(the ones the pipeline had missed). Each cell: yes of asked.

| Stage | First, near (12) | First, far (8) | Added, near (10) | Added, far (10) | Added, net (2) |
| --- | --- | --- | --- | --- | --- |
| WASB raw peak | 12 / 12 | 8 / 8 | 9 / 10 | 6 / 10 | 2 / 2 |
| TrackNetV3 raw peak | 12 / 12 | 8 / 8 | 9 / 10 | 10 / 10 | 2 / 2 |
| In the final track | 12 → 12 | 8 → 8 | 4 → **7** | 2 → **6** | 0 → **2** |
| Contact candidate (±3 frames) | 12 → 12 | 8 → 8 | 4 → **9** | 2 → **4** | 0 → **2** |
| Type right | 6 → 6 | 5 → 5 | 2 → **5** | 2 → **3** | 0 → **1** |
| Asserted (P(real) ≥ 0.5) | 5 → **4** | 0 → 0 | 0 → 0 | 0 → 0 | 0 → 0 |

Try 1 had the added far bounces at 9 in the track, 9 with a candidate, 6 typed right. In both tries the contact
model asserts none of the added bounces, and one first-label near bounce it asserted under version 1.1 drops below
0.5.

## What the page would show: J's count (labelled floor bounces with a bounce tag within 5 frames)

| | Near, 1.1 | Near, try 2 | Far, 1.1 | Far, try 2 | All, 1.1 | All, try 1 | All, try 2 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Labelled floor bounces | 16 | 16 | 12 | 12 | 28 | 28 | 28 |
| shown as a bounce tag | 6 | 10 | 4 | 5 | 10 | 18 | **15** |
| Bounce tags shown | 10 | 16 | 8 | 15 | 18 | 40 | 31 |
| tags with no labelled floor bounce within 5 frames | 4 | 6 | 5 | 11 | 9 | 23 | **17** |

The count reproduces session J's page-based numbers on dev 30 and 80 for version 1.1. Of try 2's 17 unmatched tags,
8 were already there under version 1.1 and 9 are new: 6 on the far half, and 8 of the 9 with filled points within 3
frames. The crop sheet puts most filled points on the ball, so these come mostly from the stages after the ball: the
extra far-side track gives the contact finder more direction changes to fire on, near the far glass and fence.

## The scorer (docs/results/dev_v1_4.json against dev_v1_1.json)

| Measure (dev, 5 rallies, 42 labelled bounces) | Version 1.1 | Version 1.4 (try 2) |
| --- | --- | --- |
| Bounces, every candidate: recall | 40.5% (17/42) | 52.4% (22/42) |
| Bounces, every candidate: precision | 37.8% (17/45) | 34.9% (22/63) |
| Bounces, every candidate: recall, near / far half | 10/21 / 7/19 | 12/21 / 9/19 |
| Floor, every candidate: recall / precision | 9/28 / 9/18 | 13/28 / 13/31 |
| Bounces, asserted: recall | 9.5% (4/42) | 4.8% (2/42) |
| Bounces, asserted: precision | 80.0% (4/5) | 40.0% (2/5) |
| Racket hits, asserted: precision, a lower bound | 7 of 9 | 7 of 14 |
| Point: called (0.90) / leaning right | 0 of 5 / 1 of 3 | 0 of 5 / 0 of 2 |
| Serve verdict: called / leaning right | 0 of 3 / no leaning | 0 of 3 / 0 of 1 |

So on dev the fill puts more of the ball and more labelled bounces in the track and among the candidates, but the
stages after it, unchanged, turn the extra track into about as many false contacts as real ones. The asserted
bounces, the racket hits and the point leanings all get worse. The ball step is no longer where most dev bounces are
lost; the contact finder and the contact model are.
