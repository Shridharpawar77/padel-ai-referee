# Event scores on the eval split

<!-- headline: scripts/headline.py -->

**Frozen pipeline: commit `e89f7c5c6872eb60ae87942ae4d1de8647685316`.** The eval rallies were scored on the rally logs in `results/rallies/` written at that commit. Nothing was tuned on eval. Dev is shown beside eval; the contact model and the shot classifier were fitted on the dev labels, so dev numbers are in-sample.

**Labels corrected after the freeze: 94 missed bounces added on a second look (3 Dec), pipeline unchanged.** The reviewer reopened every finished rally and added the floor, glass, mesh and net contacts the pipeline had not proposed (never racket or player hits); eval was scored once more, with the same frozen logs and the same scorer. The first score, from labels with no missed bounce: [`eval_first_labels.md`](eval_first_labels.md). In/out is now scored on serves only: the reviewer's in/out answers mean in front of or behind the service line.

## Headline: eval beside dev

Intervals are 95% bootstraps over rallies (Wilson for shots); counts in brackets.

| Measure | Eval | Dev |
| --- | --- | --- |
| Finished labelled rallies (unfinished left out) | 14 (0) | 5 (0) |
| Labelled bounces: floor, glass, mesh, net | 111, 66, 8, 6 | 28, 10, 2, 2 |
| Labelled serves; "other" (can't tell) contacts left out | 14; 4 | 5; 0 |
| Bounce precision, asserted (P(real) >= 0.5) | 72.2% [52.4, 91.7] (13/18) | 80.0% [66.7, 100.0] (4/5) |
| Bounce recall, asserted | 6.8% [2.9, 10.9] (13/191) | 9.5% [0.0, 20.5] (4/42) |
| Bounce precision, every candidate | 36.8% [29.5, 45.6] (64/174) | 37.8% [25.0, 50.0] (17/45) |
| Bounce recall, every candidate | 33.5% [27.2, 39.1] (64/191) | 40.5% [29.4, 52.0] (17/42) |
| floor: precision / recall, asserted | 58.3% [33.3, 77.0] (7/12) / 6.3% [1.1, 11.8] (7/111) | 50.0% [50.0, 50.0] (2/4) / 7.1% [0.0, 16.7] (2/28) |
| floor: precision / recall, every candidate | 43.8% [36.6, 50.8] (35/80) / 31.5% [23.3, 38.3] (35/111) | 50.0% [28.6, 64.3] (9/18) / 32.1% [21.1, 40.0] (9/28) |
| glass: precision / recall, asserted | 50.0% [0.0, 100.0] (3/6) / 4.5% [0.0, 9.3] (3/66) | n/a (0/0) / 0.0% [0.0, 0.0] (0/10) |
| glass: precision / recall, every candidate | 25.9% [12.6, 47.6] (15/58) / 22.7% [13.0, 32.8] (15/66) | 17.6% [0.0, 38.5] (3/17) / 30.0% [0.0, 57.1] (3/10) |
| mesh: precision / recall, asserted | n/a (0/0) / 0.0% [0.0, 0.0] (0/8) | 100.0% [100.0, 100.0] (1/1) / 50.0% [0.0, 100.0] (1/2) |
| mesh: precision / recall, every candidate | 12.5% [0.0, 36.4] (3/24) / 37.5% [0.0, 100.0] (3/8) | 25.0% [0.0, 50.0] (2/8) / 100.0% [100.0, 100.0] (2/2) |
| net: precision / recall, asserted | n/a (0/0) / 0.0% [0.0, 0.0] (0/6) | n/a (0/0) / 0.0% [0.0, 0.0] (0/2) |
| net: precision / recall, every candidate | 8.3% [0.0, 25.0] (1/12) / 16.7% [0.0, 33.3] (1/6) | 0.0% [0.0, 0.0] (0/2) / 0.0% [0.0, 0.0] (0/2) |
| Racket precision, a lower bound (asserted) | 75.0% [57.1, 89.5] (18/24) | 77.8% [0.0, 100.0] (7/9) |
| In/out, serves only (the serve's lands-in-box check): accuracy on calls made | n/a (0/0) | n/a (0/0) |
| In/out, serves only (the serve's lands-in-box check): abstain rate | 100.0% [100.0, 100.0] (1/1) | 100.0% [100.0, 100.0] (3/3) |
| In/out, serves only (the serve's lands-in-box check): accuracy if every call answered | 100.0% [100.0, 100.0] (1/1) | 100.0% [100.0, 100.0] (3/3) |
| Serve legality: accuracy on calls made | n/a (0/0) | n/a (0/0) |
| Serve legality: abstain rate | 100.0% [100.0, 100.0] (1/1) | 100.0% [100.0, 100.0] (3/3) |
| Serve legality: accuracy if every call answered | 0.0% [0.0, 0.0] (0/1) | 0.0% [0.0, 0.0] (0/3) |
| All calls at the frozen threshold 0.90 | 0.0% made, right on n/a (0 calls) | 0.0% made, right on n/a (0 calls) |
| All calls answered by their leaning | 100.0% made, right on 62.5% (8 calls) | 100.0% made, right on 53.3% (15 calls) |
| All calls at 0.90 if the event is real | 62.5% made, right on 60.0% (5 calls) | 26.7% made, right on 100.0% (4 calls) |
| Rally start error, median frames (n) | 0.0 (n=14) | 0.0 (n=5) |
| Rally end error, median frames (n) | 163.0 (n=1) | None (n=0) |
| Live-play shot classification accuracy | 97.1% [85.1, 99.5] (34 shots) | 100.0% [92.9, 100.0] (50 shots) in-sample |

## The first labels beside today's

Same frozen logs, same scorer, same matching; the first labels are today's without the bounces added on the second look. Each cell: precision / recall, 95% interval, counts.

| Contacts | Group | Eval, first labels | Eval, today | Dev, first labels | Dev, today |
| --- | --- | --- | --- | --- | --- |
| asserted | any | 72.2% [52.4, 91.7] (13/18) / 13.4% [6.2, 20.6] (13/97) | 72.2% [52.4, 91.7] (13/18) / 6.8% [2.9, 10.9] (13/191) | 80.0% [66.7, 100.0] (4/5) / 20.0% [0.0, 33.3] (4/20) | 80.0% [66.7, 100.0] (4/5) / 9.5% [0.0, 20.5] (4/42) |
| asserted | floor | 58.3% [33.3, 77.0] (7/12) / 13.5% [2.6, 24.1] (7/52) | 58.3% [33.3, 77.0] (7/12) / 6.3% [1.1, 11.8] (7/111) | 50.0% [50.0, 50.0] (2/4) / 20.0% [0.0, 50.0] (2/10) | 50.0% [50.0, 50.0] (2/4) / 7.1% [0.0, 16.7] (2/28) |
| asserted | glass | 50.0% [0.0, 100.0] (3/6) / 8.3% [0.0, 17.6] (3/36) | 50.0% [0.0, 100.0] (3/6) / 4.5% [0.0, 9.3] (3/66) | n/a (0/0) / 0.0% [0.0, 0.0] (0/8) | n/a (0/0) / 0.0% [0.0, 0.0] (0/10) |
| asserted | mesh | n/a (0/0) / 0.0% [0.0, 0.0] (0/6) | n/a (0/0) / 0.0% [0.0, 0.0] (0/8) | 100.0% [100.0, 100.0] (1/1) / 50.0% [0.0, 100.0] (1/2) | 100.0% [100.0, 100.0] (1/1) / 50.0% [0.0, 100.0] (1/2) |
| asserted | net | n/a (0/0) / 0.0% [0.0, 0.0] (0/3) | n/a (0/0) / 0.0% [0.0, 0.0] (0/6) | n/a (0/0) / n/a (0/0) | n/a (0/0) / 0.0% [0.0, 0.0] (0/2) |
| asserted | near half | 84.6% [66.7, 100.0] (11/13) / 19.3% [8.1, 28.0] (11/57) | 84.6% [66.7, 100.0] (11/13) / 11.2% [3.8, 17.1] (11/98) | 80.0% [66.7, 100.0] (4/5) / 36.4% [0.0, 80.0] (4/11) | 80.0% [66.7, 100.0] (4/5) / 19.0% [0.0, 47.1] (4/21) |
| asserted | far half | 40.0% [0.0, 80.0] (2/5) / 5.4% [0.0, 12.8] (2/37) | 40.0% [0.0, 80.0] (2/5) / 2.3% [0.0, 5.4] (2/87) | n/a (0/0) / 0.0% [0.0, 0.0] (0/9) | n/a (0/0) / 0.0% [0.0, 0.0] (0/19) |
| every candidate | any | 32.2% [25.5, 39.8] (56/174) / 57.7% [45.5, 71.0] (56/97) | 36.8% [29.5, 45.6] (64/174) / 33.5% [27.2, 39.1] (64/191) | 31.1% [18.5, 43.8] (14/45) / 70.0% [59.3, 87.5] (14/20) | 37.8% [25.0, 50.0] (17/45) / 40.5% [29.4, 52.0] (17/42) |
| every candidate | floor | 37.5% [29.5, 44.9] (30/80) / 57.7% [44.1, 70.2] (30/52) | 43.8% [36.6, 50.8] (35/80) / 31.5% [23.3, 38.3] (35/111) | 33.3% [16.6, 47.1] (6/18) / 60.0% [50.0, 100.0] (6/10) | 50.0% [28.6, 64.3] (9/18) / 32.1% [21.1, 40.0] (9/28) |
| every candidate | glass | 24.1% [11.1, 44.8] (14/58) / 38.9% [19.1, 60.0] (14/36) | 25.9% [12.6, 47.6] (15/58) / 22.7% [13.0, 32.8] (15/66) | 17.6% [0.0, 38.5] (3/17) / 37.5% [0.0, 58.3] (3/8) | 17.6% [0.0, 38.5] (3/17) / 30.0% [0.0, 57.1] (3/10) |
| every candidate | mesh | 12.5% [0.0, 36.4] (3/24) / 50.0% [0.0, 100.0] (3/6) | 12.5% [0.0, 36.4] (3/24) / 37.5% [0.0, 100.0] (3/8) | 25.0% [0.0, 50.0] (2/8) / 100.0% [100.0, 100.0] (2/2) | 25.0% [0.0, 50.0] (2/8) / 100.0% [100.0, 100.0] (2/2) |
| every candidate | net | 8.3% [0.0, 25.0] (1/12) / 33.3% [0.0, 50.0] (1/3) | 8.3% [0.0, 25.0] (1/12) / 16.7% [0.0, 33.3] (1/6) | 0.0% [0.0, 0.0] (0/2) / n/a (0/0) | 0.0% [0.0, 0.0] (0/2) / 0.0% [0.0, 0.0] (0/2) |
| every candidate | near half | 62.1% [52.3, 68.8] (36/58) / 63.2% [45.2, 80.0] (36/57) | 69.0% [60.0, 76.9] (40/58) / 40.8% [30.0, 48.7] (40/98) | 42.1% [22.2, 57.7] (8/19) / 72.7% [58.3, 100.0] (8/11) | 52.6% [40.0, 66.7] (10/19) / 47.6% [35.3, 64.7] (10/21) |
| every candidate | far half | 17.3% [7.0, 32.4] (18/104) / 51.4% [37.9, 64.3] (19/37) | 20.2% [10.0, 35.1] (21/104) / 26.4% [19.3, 33.0] (23/87) | 20.8% [0.0, 44.0] (5/24) / 66.7% [60.0, 75.0] (6/9) | 25.0% [0.0, 45.0] (6/24) / 36.8% [0.0, 46.2] (7/19) |

## Which product this is

The brief contrasts a system right 95% of the time on the 40% of calls it makes with one that answers everything at 80%. The calls the labels can score are the serve's four checks and its legality (8 eval calls; in/out on rally bounces is not scored against the labels). At the frozen threshold (0.90) the system makes 0% of them; answering everything by its leaning it would be right on 62%. Given that the serve is real, 5 calls clear 0.90, right on 60%. The bounces it asserts are right 72% of the time but are 7% of the labelled bounces, and every candidate together finds 34%. So we built a contact proposer with an honest abstain, not a referee.

Throughput: **End to end over the timed stages: 4.0 fps** (250 ms per frame), dominated by pose and player detection. Shot detection and the court fit are not included (not timed).

<!-- end of headline -->

`scripts/score_eval.py` at 2026-12-03T17:39:51Z, scorer commit `3c84627e8523442a704081b2acd4b713138de7c8`; 46 rally logs from `results/rallies` (pipeline commit `e89f7c5c6872eb60ae87942ae4d1de8647685316`).

**Labels:** 14 finished labelled rallies (0 unfinished left out), with 111 floor, 66 glass, 8 mesh, 6 net contacts and 14 serves. 4 contacts labelled "other" (the reviewer could not tell) are left out of every score, with the 4 predictions matched to them. Intervals are 95% bootstrap intervals over the 14 rallies (2000 resamples, seed 0); counts are in brackets.

**How the labels limit the scores:** the labels are model-assisted (the pipeline proposed, a person confirmed or corrected each item). 94 missed bounces were added by hand on a second look at every rally (3 Dec, after the first eval score; the pipeline unchanged); missed racket and body hits never were. So detection covers the bounce surfaces only, and racket and player contacts get a precision that is a lower bound (a real hit nobody added counts as false), and no recall.

## Rally segmentation

Matched 14 of 14 labelled rallies. Start error (frames): median 0.0, mean 8.642857142857142 (n=14). End error: median 163.0, mean 163.0 (n=1).

## Bounce detection: floor, glass, mesh, net (matched within ±3 frames)

Contacts the system asserts: P(real) at least 0.5 from the dev-fitted contact model.

Any bounce surface: precision 72.2% [52.4, 91.7] (13/18), recall 6.8% [2.9, 10.9] (13/191).

| Surface or half | Labelled | Predicted | Precision [95%] (TP/predicted) | Recall [95%] (TP/labelled) |
| --- | --- | --- | --- | --- |
| floor | 111 | 12 | 58.3% [33.3, 77.0] (7/12) | 6.3% [1.1, 11.8] (7/111) |
| glass | 66 | 6 | 50.0% [0.0, 100.0] (3/6) | 4.5% [0.0, 9.3] (3/66) |
| mesh | 8 | 0 | n/a (0/0) | 0.0% [0.0, 0.0] (0/8) |
| net | 6 | 0 | n/a (0/0) | 0.0% [0.0, 0.0] (0/6) |
| near half | 98 | 13 | 84.6% [66.7, 100.0] (11/13) | 11.2% [3.8, 17.1] (11/98) |
| far half | 87 | 5 | 40.0% [0.0, 80.0] (2/5) | 2.3% [0.0, 5.4] (2/87) |

Every logged candidate, whatever its P(real) (the candidate stage's recall ceiling):

Any bounce surface: precision 36.8% [29.5, 45.6] (64/174), recall 33.5% [27.2, 39.1] (64/191).

| Surface or half | Labelled | Predicted | Precision [95%] (TP/predicted) | Recall [95%] (TP/labelled) |
| --- | --- | --- | --- | --- |
| floor | 111 | 80 | 43.8% [36.6, 50.8] (35/80) | 31.5% [23.3, 38.3] (35/111) |
| glass | 66 | 58 | 25.9% [12.6, 47.6] (15/58) | 22.7% [13.0, 32.8] (15/66) |
| mesh | 8 | 24 | 12.5% [0.0, 36.4] (3/24) | 37.5% [0.0, 100.0] (3/8) |
| net | 6 | 12 | 8.3% [0.0, 25.0] (1/12) | 16.7% [0.0, 33.3] (1/6) |
| near half | 98 | 58 | 69.0% [60.0, 76.9] (40/58) | 40.8% [30.0, 48.7] (40/98) |
| far half | 87 | 104 | 20.2% [10.0, 35.1] (21/104) | 26.4% [19.3, 33.0] (23/87) |

## Racket and player contacts: precision only, a lower bound

Asserted (P(real) at least 0.5):

| Type | Predicted | Precision, lower bound [95%] |
| --- | --- | --- |
| racket | 24 | 75.0% [57.1, 89.5] (18/24) |
| player | 2 | 50.0% [0.0, 100.0] (1/2) |

Every logged candidate:

| Type | Predicted | Precision, lower bound [95%] |
| --- | --- | --- |
| racket | 87 | 60.9% [56.2, 64.5] (53/87) |
| player | 5 | 40.0% [0.0, 100.0] (2/5) |

## Bounces: the first labels beside today's

The first labels are today's without the bounces added on the second look; same rallies, logs and matching. Each cell: precision / recall.

| Contacts | Surface or half | First labels | Today's labels |
| --- | --- | --- | --- |
| asserted | any | 72.2% [52.4, 91.7] (13/18) / 13.4% [6.2, 20.6] (13/97) | 72.2% [52.4, 91.7] (13/18) / 6.8% [2.9, 10.9] (13/191) |
| asserted | floor | 58.3% [33.3, 77.0] (7/12) / 13.5% [2.6, 24.1] (7/52) | 58.3% [33.3, 77.0] (7/12) / 6.3% [1.1, 11.8] (7/111) |
| asserted | glass | 50.0% [0.0, 100.0] (3/6) / 8.3% [0.0, 17.6] (3/36) | 50.0% [0.0, 100.0] (3/6) / 4.5% [0.0, 9.3] (3/66) |
| asserted | mesh | n/a (0/0) / 0.0% [0.0, 0.0] (0/6) | n/a (0/0) / 0.0% [0.0, 0.0] (0/8) |
| asserted | net | n/a (0/0) / 0.0% [0.0, 0.0] (0/3) | n/a (0/0) / 0.0% [0.0, 0.0] (0/6) |
| asserted | near half | 84.6% [66.7, 100.0] (11/13) / 19.3% [8.1, 28.0] (11/57) | 84.6% [66.7, 100.0] (11/13) / 11.2% [3.8, 17.1] (11/98) |
| asserted | far half | 40.0% [0.0, 80.0] (2/5) / 5.4% [0.0, 12.8] (2/37) | 40.0% [0.0, 80.0] (2/5) / 2.3% [0.0, 5.4] (2/87) |
| every candidate | any | 32.2% [25.5, 39.8] (56/174) / 57.7% [45.5, 71.0] (56/97) | 36.8% [29.5, 45.6] (64/174) / 33.5% [27.2, 39.1] (64/191) |
| every candidate | floor | 37.5% [29.5, 44.9] (30/80) / 57.7% [44.1, 70.2] (30/52) | 43.8% [36.6, 50.8] (35/80) / 31.5% [23.3, 38.3] (35/111) |
| every candidate | glass | 24.1% [11.1, 44.8] (14/58) / 38.9% [19.1, 60.0] (14/36) | 25.9% [12.6, 47.6] (15/58) / 22.7% [13.0, 32.8] (15/66) |
| every candidate | mesh | 12.5% [0.0, 36.4] (3/24) / 50.0% [0.0, 100.0] (3/6) | 12.5% [0.0, 36.4] (3/24) / 37.5% [0.0, 100.0] (3/8) |
| every candidate | net | 8.3% [0.0, 25.0] (1/12) / 33.3% [0.0, 50.0] (1/3) | 8.3% [0.0, 25.0] (1/12) / 16.7% [0.0, 33.3] (1/6) |
| every candidate | near half | 62.1% [52.3, 68.8] (36/58) / 63.2% [45.2, 80.0] (36/57) | 69.0% [60.0, 76.9] (40/58) / 40.8% [30.0, 48.7] (40/98) |
| every candidate | far half | 17.3% [7.0, 32.4] (18/104) / 51.4% [37.9, 64.3] (19/37) | 20.2% [10.0, 35.1] (21/104) / 26.4% [19.3, 33.0] (23/87) |

**Double labels:** 10 added bounces lie within ±3 frames of a labelled contact of the same type, most likely one event labelled twice (one prediction can match only one of them). Leaving them out, the bounce recall is 7.2% [3.1, 11.4] (13/181) asserted and 35.4% [28.9, 41.0] (64/181) every candidate, and the precision 72.2% [52.4, 91.7] (13/18) asserted. A sensitivity check with a rule fixed before this run; the labels are not changed.

## Calls: accuracy on calls made, with the abstain rate beside it

In/out is scored on serves only, as the serve's lands-in-box check: the in/out answers on floor bounces mean in front of or behind the service line, which is the padel rule for a serve's bounce only (next section).

| Call | n | Rallies | Accuracy on calls made [95%] | Abstain rate [95%] | Accuracy if forced [95%] | ECE | Brier |
| --- | --- | --- | --- | --- | --- | --- | --- |
| serve: below_waist | 2 | 2 | n/a (0/0) | 100.0% [100.0, 100.0] (2/2) | 50.0% [0.0, 100.0] (1/2) | 0.458 | 0.239 |
| serve: bounce_behind_line | 2 | 2 | n/a (0/0) | 100.0% [100.0, 100.0] (2/2) | 50.0% [0.0, 100.0] (1/2) | 0.497 | 0.495 |
| serve: server_behind_line | 2 | 2 | n/a (0/0) | 100.0% [100.0, 100.0] (2/2) | 100.0% [100.0, 100.0] (2/2) | 0.000 | 0.000 |
| serve: lands_in_box (the serve's in/out) | 1 | 1 | n/a (0/0) | 100.0% [100.0, 100.0] (1/1) | 100.0% [100.0, 100.0] (1/1) | 0.500 | 0.250 |
| serve: legality | 1 | 1 | n/a (0/0) | 100.0% [100.0, 100.0] (1/1) | 0.0% [0.0, 0.0] (0/1) | 0.996 | 0.993 |

Rally outcome (who won the point): 12 rallies with a labelled winner, 0 calls made, accuracy on calls made n/a, abstain rate 100.0%.

## In/out: what these labels can check

The reviewer's in/out answer on a floor bounce means in front of the service line (in) or behind it (out). That is the padel rule for a serve's bounce; inside the court's lines a rally bounce is always in. So the pipeline's in/out (inside the 10 × 20 m lines) is never scored against those answers.

- **Serves:** in/out is the serve's lands-in-box check in the table above. Where the serve's bounce (the first labelled contact after the hit, net aside) is a floor bounce with an in/out answer, that answer agrees with the lands-in-box answer on 7 of 10 serves (14 labelled). The in/out answer cannot show a serve that lands in the wrong box across the centre line (rare).
- **Rally bounces the rally shows were in:** a labelled floor bounce followed by another labelled contact was in (a bounce outside the lines ends the point). On those, the pipeline's in/out call leans in on 96.8% [88.2, 100.0] (30/31); abstain rate 100.0% [100.0, 100.0] (31/31); accuracy on calls made n/a (0/0). The truth is always "in" here, so this measures false "out" calls only.
- **Whether each labelled position lies on the side of the service line its answer says** (a check of the court fit and of the clicks): `docs/results/in_out_labels.md` (it needs the homographies).
- **No labels needed:** of the 93 in/out calls on logged floor candidates in this split's rally logs, 6 lean out, and 2 of those are followed by a contact the system asserts in the same log, which a ball out would have ended; 0 were called out at the threshold. On the asserted floor contacts alone: 13 calls, 0 lean out, 0 followed by play.

## Coverage: accuracy against the share of calls made

Each row moves the confidence threshold; the frozen threshold stays at 0.90. Calls pooled: the four serve checks and legality (in/out on rally bounces is not scored against the labels, above). A call's stored confidence is its own confidence times P(real) of the serve it is about; every scored call is about a labelled (real) serve, so the last two columns also show the confidence given that the event is real (as if a person had confirmed it).

| Threshold | All calls: share made | All calls: accuracy | If event real: share made | If event real: accuracy |
| --- | --- | --- | --- | --- |
| 0.00 | 100.0% | 62.5% | 100.0% | 62.5% |
| 0.50 | 0.0% | n/a | 100.0% | 62.5% |
| 0.55 | 0.0% | n/a | 87.5% | 57.1% |
| 0.60 | 0.0% | n/a | 87.5% | 57.1% |
| 0.65 | 0.0% | n/a | 75.0% | 66.7% |
| 0.70 | 0.0% | n/a | 75.0% | 66.7% |
| 0.75 | 0.0% | n/a | 62.5% | 60.0% |
| 0.80 | 0.0% | n/a | 62.5% | 60.0% |
| 0.85 | 0.0% | n/a | 62.5% | 60.0% |
| 0.90 | 0.0% | n/a | 62.5% | 60.0% |
| 0.95 | 0.0% | n/a | 62.5% | 60.0% |
| 1.00 | 0.0% | n/a | 25.0% | 100.0% |

At the frozen threshold the system makes 0.0% of its calls and is right on n/a of them; answering every call it would be right on 62.5%.
Given that the event is real, it would make 62.5% of its calls at the same threshold, right on 60.0%.

## Reliability per call type

Per bin of the confidence in the leading answer: calls, mean confidence, share whose leading answer was right. Stored: the logged confidence; if real: given that the event is real.

| Call | Confidence | Bin | Calls | Mean confidence | Share right |
| --- | --- | --- | --- | --- | --- |
| below_waist | stored | 0.0-0.5 | 2 | 0.23 | 50.0% |
| below_waist | if_event_real | 0.6-0.7 | 1 | 0.63 | 0.0% |
| below_waist | if_event_real | 0.7-0.8 | 1 | 0.71 | 100.0% |
| bounce_behind_line | stored | 0.0-0.5 | 2 | 0.34 | 50.0% |
| bounce_behind_line | if_event_real | 0.9-1.0 | 2 | 1.00 | 50.0% |
| server_behind_line | stored | 0.0-0.5 | 2 | 0.35 | 100.0% |
| server_behind_line | if_event_real | 0.9-1.0 | 2 | 1.00 | 100.0% |
| lands_in_box | stored | 0.0-0.5 | 1 | 0.13 | 100.0% |
| lands_in_box | if_event_real | 0.5-0.6 | 1 | 0.50 | 100.0% |
| legality | stored | 0.0-0.5 | 1 | 0.26 | 0.0% |
| legality | if_event_real | 0.9-1.0 | 1 | 0.99 | 0.0% |

## Type confusion of matched contacts (every labelled type)

| Labelled / predicted | floor | glass | mesh | net | racket | player | other |
| --- | --- | --- | --- | --- | --- | --- | --- |
| floor | 34 | 2 | 1 | 2 | 1 | 0 | 23 |
| glass | 5 | 15 | 0 | 0 | 5 | 0 | 14 |
| mesh | 0 | 0 | 3 | 0 | 0 | 0 | 3 |
| net | 0 | 0 | 0 | 1 | 1 | 0 | 1 |
| racket | 2 | 0 | 0 | 2 | 53 | 1 | 31 |
| player | 0 | 0 | 0 | 0 | 1 | 2 | 2 |
| other | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

## Live-play shot classification

34 labelled shots (17 live; held out: never trained on): accuracy 97.1% [85.1, 99.5], live precision 100.0% [80.6, 100.0], live recall 94.1% [73.0, 99.0] (95% Wilson intervals).

## Throughput

**End to end over the timed stages: 4.0 fps** (250 ms per frame), dominated by pose and player detection. Shot detection and the court fit are not included (not timed).

## Players

There are no player labels: these are proxies only.

Over the 7580 frames of the 17 eval rally logs' spans, 97.9% have exactly two players on each half (2.1% have fewer than four). A frame with two players per half is needed for a right answer, not proof of one.

ID switches seen in QA: session A's QA on 6-frame sheets of 4 clips (docs/overnight_report.md): shot 2, none; shot 20, one (far left #3 becomes #5) and a 1-frame spurious id; shot 37, one (a player re-enters from outside the court with a new id); shot 50, every track restarts at a missed dissolve (frame 15171) and one far player briefly takes the wrong slot.
