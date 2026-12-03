# Event scores on the dev split

`scripts/score_eval.py` at 2026-12-03T17:38:45Z, scorer commit `7569174bd563f6b7f918ef71d2f178e93012e2b2+dirty`; 46 rally logs from `results/rallies` (pipeline commit `e89f7c5c6872eb60ae87942ae4d1de8647685316`).

**Labels:** 5 finished labelled rallies (0 unfinished left out), with 28 floor, 10 glass, 2 mesh, 2 net contacts and 5 serves. 0 contacts labelled "other" (the reviewer could not tell) are left out of every score, with the 0 predictions matched to them. Intervals are 95% bootstrap intervals over the 5 rallies (2000 resamples, seed 0); counts are in brackets.

**How the labels limit the scores:** the labels are model-assisted (the pipeline proposed, a person confirmed or corrected each item). 22 missed bounces were added by hand on a second look at every rally (3 Dec, after the first eval score; the pipeline unchanged); missed racket and body hits never were. So detection covers the bounce surfaces only, and racket and player contacts get a precision that is a lower bound (a real hit nobody added counts as false), and no recall.

## Rally segmentation

Matched 5 of 5 labelled rallies. Start error (frames): median 0.0, mean 0.0 (n=5). End error: median None, mean None (n=0).

## Bounce detection: floor, glass, mesh, net (matched within ±3 frames)

Contacts the system asserts: P(real) at least 0.5 from the dev-fitted contact model.

Any bounce surface: precision 80.0% [66.7, 100.0] (4/5), recall 9.5% [0.0, 20.5] (4/42).

| Surface or half | Labelled | Predicted | Precision [95%] (TP/predicted) | Recall [95%] (TP/labelled) |
| --- | --- | --- | --- | --- |
| floor | 28 | 4 | 50.0% [50.0, 50.0] (2/4) | 7.1% [0.0, 16.7] (2/28) |
| glass | 10 | 0 | n/a (0/0) | 0.0% [0.0, 0.0] (0/10) |
| mesh | 2 | 1 | 100.0% [100.0, 100.0] (1/1) | 50.0% [0.0, 100.0] (1/2) |
| net | 2 | 0 | n/a (0/0) | 0.0% [0.0, 0.0] (0/2) |
| near half | 21 | 5 | 80.0% [66.7, 100.0] (4/5) | 19.0% [0.0, 47.1] (4/21) |
| far half | 19 | 0 | n/a (0/0) | 0.0% [0.0, 0.0] (0/19) |

Every logged candidate, whatever its P(real) (the candidate stage's recall ceiling):

Any bounce surface: precision 37.8% [25.0, 50.0] (17/45), recall 40.5% [29.4, 52.0] (17/42).

| Surface or half | Labelled | Predicted | Precision [95%] (TP/predicted) | Recall [95%] (TP/labelled) |
| --- | --- | --- | --- | --- |
| floor | 28 | 18 | 50.0% [28.6, 64.3] (9/18) | 32.1% [21.1, 40.0] (9/28) |
| glass | 10 | 17 | 17.6% [0.0, 38.5] (3/17) | 30.0% [0.0, 57.1] (3/10) |
| mesh | 2 | 8 | 25.0% [0.0, 50.0] (2/8) | 100.0% [100.0, 100.0] (2/2) |
| net | 2 | 2 | 0.0% [0.0, 0.0] (0/2) | 0.0% [0.0, 0.0] (0/2) |
| near half | 21 | 19 | 52.6% [40.0, 66.7] (10/19) | 47.6% [35.3, 64.7] (10/21) |
| far half | 19 | 24 | 25.0% [0.0, 45.0] (6/24) | 36.8% [0.0, 46.2] (7/19) |

## Racket and player contacts: precision only, a lower bound

Asserted (P(real) at least 0.5):

| Type | Predicted | Precision, lower bound [95%] |
| --- | --- | --- |
| racket | 9 | 77.8% [0.0, 100.0] (7/9) |
| player | 0 | n/a (0/0) |

Every logged candidate:

| Type | Predicted | Precision, lower bound [95%] |
| --- | --- | --- |
| racket | 19 | 68.4% [38.5, 100.0] (13/19) |
| player | 0 | n/a (0/0) |

## Bounces: the first labels beside today's

The first labels are today's without the bounces added on the second look; same rallies, logs and matching. Each cell: precision / recall.

| Contacts | Surface or half | First labels | Today's labels |
| --- | --- | --- | --- |
| asserted | any | 80.0% [66.7, 100.0] (4/5) / 20.0% [0.0, 33.3] (4/20) | 80.0% [66.7, 100.0] (4/5) / 9.5% [0.0, 20.5] (4/42) |
| asserted | floor | 50.0% [50.0, 50.0] (2/4) / 20.0% [0.0, 50.0] (2/10) | 50.0% [50.0, 50.0] (2/4) / 7.1% [0.0, 16.7] (2/28) |
| asserted | glass | n/a (0/0) / 0.0% [0.0, 0.0] (0/8) | n/a (0/0) / 0.0% [0.0, 0.0] (0/10) |
| asserted | mesh | 100.0% [100.0, 100.0] (1/1) / 50.0% [0.0, 100.0] (1/2) | 100.0% [100.0, 100.0] (1/1) / 50.0% [0.0, 100.0] (1/2) |
| asserted | net | n/a (0/0) / n/a (0/0) | n/a (0/0) / 0.0% [0.0, 0.0] (0/2) |
| asserted | near half | 80.0% [66.7, 100.0] (4/5) / 36.4% [0.0, 80.0] (4/11) | 80.0% [66.7, 100.0] (4/5) / 19.0% [0.0, 47.1] (4/21) |
| asserted | far half | n/a (0/0) / 0.0% [0.0, 0.0] (0/9) | n/a (0/0) / 0.0% [0.0, 0.0] (0/19) |
| every candidate | any | 31.1% [18.5, 43.8] (14/45) / 70.0% [59.3, 87.5] (14/20) | 37.8% [25.0, 50.0] (17/45) / 40.5% [29.4, 52.0] (17/42) |
| every candidate | floor | 33.3% [16.6, 47.1] (6/18) / 60.0% [50.0, 100.0] (6/10) | 50.0% [28.6, 64.3] (9/18) / 32.1% [21.1, 40.0] (9/28) |
| every candidate | glass | 17.6% [0.0, 38.5] (3/17) / 37.5% [0.0, 58.3] (3/8) | 17.6% [0.0, 38.5] (3/17) / 30.0% [0.0, 57.1] (3/10) |
| every candidate | mesh | 25.0% [0.0, 50.0] (2/8) / 100.0% [100.0, 100.0] (2/2) | 25.0% [0.0, 50.0] (2/8) / 100.0% [100.0, 100.0] (2/2) |
| every candidate | net | 0.0% [0.0, 0.0] (0/2) / n/a (0/0) | 0.0% [0.0, 0.0] (0/2) / 0.0% [0.0, 0.0] (0/2) |
| every candidate | near half | 42.1% [22.2, 57.7] (8/19) / 72.7% [58.3, 100.0] (8/11) | 52.6% [40.0, 66.7] (10/19) / 47.6% [35.3, 64.7] (10/21) |
| every candidate | far half | 20.8% [0.0, 44.0] (5/24) / 66.7% [60.0, 75.0] (6/9) | 25.0% [0.0, 45.0] (6/24) / 36.8% [0.0, 46.2] (7/19) |

**Double labels:** 1 added bounces lie within ±3 frames of a labelled contact of the same type, most likely one event labelled twice (one prediction can match only one of them). Leaving them out, the bounce recall is 9.8% [0.0, 20.5] (4/41) asserted and 41.5% [30.3, 52.4] (17/41) every candidate, and the precision 80.0% [66.7, 100.0] (4/5) asserted. A sensitivity check with a rule fixed before this run; the labels are not changed.

## Calls: accuracy on calls made, with the abstain rate beside it

In/out is scored on serves only, as the serve's lands-in-box check: the in/out answers on floor bounces mean in front of or behind the service line, which is the padel rule for a serve's bounce only (next section).

| Call | n | Rallies | Accuracy on calls made [95%] | Abstain rate [95%] | Accuracy if forced [95%] | ECE | Brier |
| --- | --- | --- | --- | --- | --- | --- | --- |
| serve: below_waist | 3 | 3 | n/a (0/0) | 100.0% [100.0, 100.0] (3/3) | 33.3% [0.0, 100.0] (1/3) | 0.517 | 0.274 |
| serve: bounce_behind_line | 3 | 3 | n/a (0/0) | 100.0% [100.0, 100.0] (3/3) | 100.0% [100.0, 100.0] (3/3) | 0.105 | 0.019 |
| serve: server_behind_line | 3 | 3 | n/a (0/0) | 100.0% [100.0, 100.0] (3/3) | 33.3% [0.0, 100.0] (1/3) | 0.532 | 0.427 |
| serve: lands_in_box (the serve's in/out) | 3 | 3 | n/a (0/0) | 100.0% [100.0, 100.0] (3/3) | 100.0% [100.0, 100.0] (3/3) | 0.334 | 0.167 |
| serve: legality | 3 | 3 | n/a (0/0) | 100.0% [100.0, 100.0] (3/3) | 0.0% [0.0, 0.0] (0/3) | 0.778 | 0.640 |

Rally outcome (who won the point): 5 rallies with a labelled winner, 0 calls made, accuracy on calls made n/a, abstain rate 100.0%.

## In/out: what these labels can check

The reviewer's in/out answer on a floor bounce means in front of the service line (in) or behind it (out). That is the padel rule for a serve's bounce; inside the court's lines a rally bounce is always in. So the pipeline's in/out (inside the 10 × 20 m lines) is never scored against those answers.

- **Serves:** in/out is the serve's lands-in-box check in the table above. Where the serve's bounce (the first labelled contact after the hit, net aside) is a floor bounce with an in/out answer, that answer agrees with the lands-in-box answer on 3 of 4 serves (5 labelled). The in/out answer cannot show a serve that lands in the wrong box across the centre line (rare).
- **Rally bounces the rally shows were in:** a labelled floor bounce followed by another labelled contact was in (a bounce outside the lines ends the point). On those, the pipeline's in/out call leans in on 87.5% [33.3, 100.0] (7/8); abstain rate 100.0% [100.0, 100.0] (8/8); accuracy on calls made n/a (0/0). The truth is always "in" here, so this measures false "out" calls only.
- **Whether each labelled position lies on the side of the service line its answer says** (a check of the court fit and of the clicks): `docs/results/in_out_labels.md` (it needs the homographies).
- **No labels needed:** of the 87 in/out calls on logged floor candidates in this split's rally logs, 7 lean out, and 4 of those are followed by a contact the system asserts in the same log, which a ball out would have ended; 0 were called out at the threshold. On the asserted floor contacts alone: 17 calls, 0 lean out, 0 followed by play.

## Coverage: accuracy against the share of calls made

Each row moves the confidence threshold; the frozen threshold stays at 0.90. Calls pooled: the four serve checks and legality (in/out on rally bounces is not scored against the labels, above). A call's stored confidence is its own confidence times P(real) of the serve it is about; every scored call is about a labelled (real) serve, so the last two columns also show the confidence given that the event is real (as if a person had confirmed it).

| Threshold | All calls: share made | All calls: accuracy | If event real: share made | If event real: accuracy |
| --- | --- | --- | --- | --- |
| 0.00 | 100.0% | 53.3% | 100.0% | 53.3% |
| 0.50 | 20.0% | 33.3% | 80.0% | 66.7% |
| 0.55 | 6.7% | 100.0% | 60.0% | 66.7% |
| 0.60 | 6.7% | 100.0% | 53.3% | 62.5% |
| 0.65 | 0.0% | n/a | 46.7% | 71.4% |
| 0.70 | 0.0% | n/a | 46.7% | 71.4% |
| 0.75 | 0.0% | n/a | 40.0% | 83.3% |
| 0.80 | 0.0% | n/a | 33.3% | 80.0% |
| 0.85 | 0.0% | n/a | 33.3% | 80.0% |
| 0.90 | 0.0% | n/a | 26.7% | 100.0% |
| 0.95 | 0.0% | n/a | 20.0% | 100.0% |
| 1.00 | 0.0% | n/a | 0.0% | n/a |

At the frozen threshold the system makes 0.0% of its calls and is right on n/a of them; answering every call it would be right on 53.3%.
Given that the event is real, it would make 26.7% of its calls at the same threshold, right on 100.0%.

## Reliability per call type

Per bin of the confidence in the leading answer: calls, mean confidence, share whose leading answer was right. Stored: the logged confidence; if real: given that the event is real.

| Call | Confidence | Bin | Calls | Mean confidence | Share right |
| --- | --- | --- | --- | --- | --- |
| below_waist | stored | 0.0-0.5 | 3 | 0.34 | 33.3% |
| below_waist | if_event_real | 0.5-0.6 | 2 | 0.55 | 50.0% |
| below_waist | if_event_real | 0.6-0.7 | 1 | 0.62 | 0.0% |
| bounce_behind_line | stored | 0.0-0.5 | 2 | 0.46 | 100.0% |
| bounce_behind_line | stored | 0.6-0.7 | 1 | 0.64 | 100.0% |
| bounce_behind_line | if_event_real | 0.7-0.8 | 1 | 0.78 | 100.0% |
| bounce_behind_line | if_event_real | 0.9-1.0 | 2 | 0.95 | 100.0% |
| server_behind_line | stored | 0.0-0.5 | 1 | 0.47 | 100.0% |
| server_behind_line | stored | 0.5-0.6 | 2 | 0.51 | 0.0% |
| server_behind_line | if_event_real | 0.7-0.8 | 1 | 0.72 | 0.0% |
| server_behind_line | if_event_real | 0.8-0.9 | 1 | 0.87 | 0.0% |
| server_behind_line | if_event_real | 0.9-1.0 | 1 | 1.00 | 100.0% |
| lands_in_box | stored | 0.0-0.5 | 3 | 0.37 | 100.0% |
| lands_in_box | if_event_real | 0.5-0.6 | 2 | 0.50 | 100.0% |
| lands_in_box | if_event_real | 0.9-1.0 | 1 | 1.00 | 100.0% |
| legality | stored | 0.0-0.5 | 3 | 0.00 | 0.0% |
| legality | if_event_real | 0.0-0.5 | 3 | 0.00 | 0.0% |

## Type confusion of matched contacts (every labelled type)

| Labelled / predicted | floor | glass | mesh | net | racket | player | other |
| --- | --- | --- | --- | --- | --- | --- | --- |
| floor | 8 | 0 | 0 | 1 | 0 | 0 | 4 |
| glass | 2 | 3 | 1 | 0 | 0 | 0 | 3 |
| mesh | 0 | 0 | 2 | 0 | 0 | 0 | 0 |
| net | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| racket | 0 | 0 | 0 | 0 | 13 | 0 | 4 |
| player | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| other | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

## Live-play shot classification

50 labelled shots (25 live; in-sample: the classifier was trained on these dev shots; its dev out-of-fold score is in the classifier's meta): accuracy 100.0% [92.9, 100.0], live precision 100.0% [86.7, 100.0], live recall 100.0% [86.7, 100.0] (95% Wilson intervals).

## Throughput

**End to end over the timed stages: 4.0 fps** (250 ms per frame), dominated by pose and player detection. Shot detection and the court fit are not included (not timed).

## Players

There are no player labels: these are proxies only.

Over the 9560 frames of the 25 dev rally logs' spans, 96.6% have exactly two players on each half (3.4% have fewer than four). A frame with two players per half is needed for a right answer, not proof of one.

ID switches seen in QA: session A's QA on 6-frame sheets of 4 clips (docs/overnight_report.md): shot 2, none; shot 20, one (far left #3 becomes #5) and a 1-frame spurious id; shot 37, one (a player re-enters from outside the court with a new id); shot 50, every track restarts at a missed dissolve (frame 15171) and one far player briefly takes the wrong slot.

## Dev-only checks (scripts/dev_checks.py)

From the 5 finished dev rallies and the reviewer's dev answers. Every number here is in-sample for the learned contact step (fitted on these rallies).

### Contact scores by how the type was chosen

Every logged contact in a labelled span, matched to a sure label of any type within 3 frames. "physical rule" contacts are the second frames E1's rules retyped as "other".

| Type chosen by | Logged contacts | Matched to a label | Type right (of matched) |
| --- | --- | --- | --- |
| flight | 17 | 9 (53%) | 7 (78%) |
| physical rule | 12 | 7 (58%) | 0 (0%) |
| rally structure | 1 | 0 | n/a |
| rules | 72 | 25 (35%) | 19 (76%) |

### Reviewed serves the pipeline did not propose

2 of 5 labelled dev serves had no proposed serve (C4's proposals); 2 have none in today's logs.

| Shot | Labelled serve | Proposed (C4) | In today's log |
| --- | --- | --- | --- |
| 7 | 1219 | None | None |
| 30 | 8570 | 8570 | 8570 |
| 34 | 10096 | 10096 | 10096 |
| 50 | 14894 | None | None |
| 80 | 24430 | 24430 | 24430 |

### C4's and E1's rules against the answers

Each candidate a rule made or retyped inside a reviewed dev rally, with the reviewer's answer to the proposal at that frame ("none": not a contact; the answers are to C4's proposals, before E1's rules). For E1's retypes, the rule was right when the answer is "none" or another type than the one removed, and its kept frame is the real one.

Counts (rule, answer): one bounce, floor: 1; one bounce, none: 5; one bounce, racket: 1; one swing, glass: 1; one swing, none: 1; one swing, racket: 3; rally structure, none: 1; side wall, none: 1

| Rule | Shot | Frame | Type now | Type before | Reviewer's answer | Kept frame | Its answer |
| --- | --- | --- | --- | --- | --- | --- | --- |
| side wall | 30 | 8676 | mesh | mesh | none |  |  |
| one bounce | 30 | 8882 | other | floor | none | 8886 | floor |
| one bounce | 30 | 9016 | other | floor | floor | 9024 | glass |
| one bounce | 30 | 9032 | other | floor | racket | 9024 | glass |
| one swing | 34 | 10126 | other | racket | racket | 10122 | racket |
| one bounce | 50 | 15107 | other | floor | none | 15103 | none |
| one bounce | 80 | 24617 | other | floor | none | 24626 | none |
| one bounce | 80 | 24622 | other | floor | none | 24626 | none |
| one swing | 80 | 24652 | other | racket | racket | 24646 | none |
| one swing | 80 | 24751 | other | racket | racket | 24756 | none |
| rally structure | 80 | 24798 | floor | floor | none |  |  |
| one swing | 80 | 24804 | other | racket | glass | 24816 | racket |
| one swing | 80 | 24808 | other | racket | none | 24816 | racket |
| one bounce | 80 | 24991 | other | floor | none | 24988 | none |
