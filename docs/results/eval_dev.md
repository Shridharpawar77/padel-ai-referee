# Event scores on the dev split

`scripts/score_eval.py` at 2026-12-03T12:03:08Z, scorer commit `444dc951436677cd6a78c005454fd86055be734f+dirty`; 46 rally logs from `results/rallies` (pipeline commit `e89f7c5c6872eb60ae87942ae4d1de8647685316`).

**Labels:** 5 finished labelled rallies (0 unfinished left out), with 10 floor, 8 glass, 2 mesh, 0 net contacts and 5 serves. 0 contacts labelled "other" (the reviewer could not tell) are left out of every score, with the 0 predictions matched to them. Intervals are 95% bootstrap intervals over the 5 rallies (2000 resamples, seed 0); counts are in brackets.

**How the labels limit the scores:** the labels are model-assisted (the pipeline proposed, a person confirmed or corrected each item). No missed contact was added by hand, so every labelled contact is a proposal and every recall is recall among the pipeline's own proposals. So detection covers the bounce surfaces only, and racket and player contacts get a precision that is a lower bound (a real hit nobody added counts as false), and no recall.

## Rally segmentation

Matched 5 of 5 labelled rallies. Start error (frames): median 0.0, mean 0.0 (n=5). End error: median None, mean None (n=0).

## Bounce detection: floor, glass, mesh, net (matched within ±3 frames)

Contacts the system asserts: P(real) at least 0.5 from the dev-fitted contact model.

Any bounce surface: precision 80.0% [66.7, 100.0] (4/5), recall 20.0% [0.0, 33.3] (4/20).

| Surface | Labelled | Predicted | Precision [95%] (TP/predicted) | Recall [95%] (TP/labelled) |
| --- | --- | --- | --- | --- |
| floor | 10 | 4 | 50.0% [50.0, 50.0] (2/4) | 20.0% [0.0, 50.0] (2/10) |
| glass | 8 | 0 | n/a (0/0) | 0.0% [0.0, 0.0] (0/8) |
| mesh | 2 | 1 | 100.0% [100.0, 100.0] (1/1) | 50.0% [0.0, 100.0] (1/2) |
| net | 0 | 0 | n/a (0/0) | n/a (0/0) |

Every logged candidate, whatever its P(real) (the candidate stage's recall ceiling):

Any bounce surface: precision 31.1% [18.5, 43.8] (14/45), recall 70.0% [59.3, 87.5] (14/20).

| Surface | Labelled | Predicted | Precision [95%] (TP/predicted) | Recall [95%] (TP/labelled) |
| --- | --- | --- | --- | --- |
| floor | 10 | 18 | 33.3% [16.6, 47.1] (6/18) | 60.0% [50.0, 100.0] (6/10) |
| glass | 8 | 17 | 17.6% [0.0, 38.5] (3/17) | 37.5% [0.0, 58.3] (3/8) |
| mesh | 2 | 8 | 25.0% [0.0, 50.0] (2/8) | 100.0% [100.0, 100.0] (2/2) |
| net | 0 | 2 | 0.0% [0.0, 0.0] (0/2) | n/a (0/0) |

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

## Calls: accuracy on calls made, with the abstain rate beside it

| Call | n | Rallies | Accuracy on calls made [95%] | Abstain rate [95%] | Accuracy if forced [95%] | ECE | Brier |
| --- | --- | --- | --- | --- | --- | --- | --- |
| in/out | 6 | 3 | n/a (0/0) | 100.0% [100.0, 100.0] (6/6) | 83.3% [50.0, 100.0] (5/6) | 0.322 | 0.239 |
| serve: below_waist | 3 | 3 | n/a (0/0) | 100.0% [100.0, 100.0] (3/3) | 33.3% [0.0, 100.0] (1/3) | 0.517 | 0.274 |
| serve: bounce_behind_line | 3 | 3 | n/a (0/0) | 100.0% [100.0, 100.0] (3/3) | 100.0% [100.0, 100.0] (3/3) | 0.105 | 0.019 |
| serve: server_behind_line | 3 | 3 | n/a (0/0) | 100.0% [100.0, 100.0] (3/3) | 33.3% [0.0, 100.0] (1/3) | 0.532 | 0.427 |
| serve: lands_in_box | 3 | 3 | n/a (0/0) | 100.0% [100.0, 100.0] (3/3) | 100.0% [100.0, 100.0] (3/3) | 0.334 | 0.167 |
| serve: legality | 3 | 3 | n/a (0/0) | 100.0% [100.0, 100.0] (3/3) | 0.0% [0.0, 0.0] (0/3) | 0.778 | 0.640 |

Rally outcome (who won the point): 5 rallies with a labelled winner, 0 calls made, accuracy on calls made n/a, abstain rate 100.0%.

## Coverage: accuracy against the share of calls made

Each row moves the confidence threshold; the frozen threshold stays at 0.90. Calls pooled: in/out, the four serve checks and legality. A call's stored confidence is its own confidence times P(real) of the bounce or serve it is about; every scored call is about a labelled (real) event, so the last two columns also show the confidence given that the event is real (as if a person had confirmed it).

| Threshold | All calls: share made | All calls: accuracy | In/out: share made | In/out: accuracy | If event real, all calls: share made | If event real: accuracy |
| --- | --- | --- | --- | --- | --- | --- |
| 0.00 | 100.0% | 61.9% | 100.0% | 83.3% | 100.0% | 61.9% |
| 0.50 | 19.0% | 25.0% | 16.7% | 0.0% | 85.7% | 72.2% |
| 0.55 | 9.5% | 50.0% | 16.7% | 0.0% | 66.7% | 71.4% |
| 0.60 | 4.8% | 100.0% | 0.0% | n/a | 57.1% | 66.7% |
| 0.65 | 0.0% | n/a | 0.0% | n/a | 52.4% | 72.7% |
| 0.70 | 0.0% | n/a | 0.0% | n/a | 52.4% | 72.7% |
| 0.75 | 0.0% | n/a | 0.0% | n/a | 47.6% | 80.0% |
| 0.80 | 0.0% | n/a | 0.0% | n/a | 42.9% | 77.8% |
| 0.85 | 0.0% | n/a | 0.0% | n/a | 42.9% | 77.8% |
| 0.90 | 0.0% | n/a | 0.0% | n/a | 38.1% | 87.5% |
| 0.95 | 0.0% | n/a | 0.0% | n/a | 33.3% | 85.7% |
| 1.00 | 0.0% | n/a | 0.0% | n/a | 19.0% | 75.0% |

At the frozen threshold the system makes 0.0% of its calls and is right on n/a of them; answering every call it would be right on 61.9%.
Given that the event is real, it would make 38.1% of its calls at the same threshold, right on 87.5%.

## Reliability per call type

Per bin of the confidence in the leading answer: calls, mean confidence, share whose leading answer was right. Stored: the logged confidence; if real: given that the event is real.

| Call | Confidence | Bin | Calls | Mean confidence | Share right |
| --- | --- | --- | --- | --- | --- |
| in_out | stored | 0.0-0.5 | 5 | 0.34 | 100.0% |
| in_out | stored | 0.5-0.6 | 1 | 0.55 | 0.0% |
| in_out | if_event_real | 0.5-0.6 | 2 | 0.53 | 100.0% |
| in_out | if_event_real | 0.9-1.0 | 4 | 1.00 | 75.0% |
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
| floor | 6 | 0 | 0 | 1 | 0 | 0 | 3 |
| glass | 1 | 3 | 1 | 0 | 0 | 0 | 3 |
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
| physical rule | 12 | 6 (50%) | 0 (0%) |
| rally structure | 1 | 0 | n/a |
| rules | 72 | 22 (31%) | 17 (77%) |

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
