# Event scores on the eval split

`scripts/score_eval.py` at 2026-12-03T11:31:26Z, scorer commit `d87fc530f3f742fc6f43bd1d110ce7a9b21c8669`; 46 rally logs from `results/rallies` (pipeline commit `e89f7c5c6872eb60ae87942ae4d1de8647685316`).

**Labels:** 14 finished labelled rallies (0 unfinished left out), with 52 floor, 36 glass, 6 mesh, 3 net contacts and 14 serves. 4 contacts labelled "other" (the reviewer could not tell) are left out of every score, with the 4 predictions matched to them. Intervals are 95% bootstrap intervals over the 14 rallies (2000 resamples, seed 0); counts are in brackets.

**How the labels limit the scores:** the labels are model-assisted (the pipeline proposed, a person confirmed or corrected each item). Missed bounces were added by hand, missed racket and body hits mostly not. So detection covers the bounce surfaces only, and racket and player contacts get a precision that is a lower bound (a real hit nobody added counts as false), and no recall.

## Rally segmentation

Matched 14 of 14 labelled rallies. Start error (frames): median 0.0, mean 8.642857142857142 (n=14). End error: median 163.0, mean 163.0 (n=1).

## Bounce detection: floor, glass, mesh, net (matched within ±3 frames)

Contacts the system asserts: P(real) at least 0.5 from the dev-fitted contact model.

Any bounce surface: precision 72.2% [52.4, 91.7] (13/18), recall 13.4% [6.2, 20.6] (13/97).

| Surface | Labelled | Predicted | Precision [95%] (TP/predicted) | Recall [95%] (TP/labelled) |
| --- | --- | --- | --- | --- |
| floor | 52 | 12 | 58.3% [33.3, 77.0] (7/12) | 13.5% [2.6, 24.1] (7/52) |
| glass | 36 | 6 | 50.0% [0.0, 100.0] (3/6) | 8.3% [0.0, 17.6] (3/36) |
| mesh | 6 | 0 | n/a (0/0) | 0.0% [0.0, 0.0] (0/6) |
| net | 3 | 0 | n/a (0/0) | 0.0% [0.0, 0.0] (0/3) |

Every logged candidate, whatever its P(real) (the candidate stage's recall ceiling):

Any bounce surface: precision 32.2% [25.5, 39.8] (56/174), recall 57.7% [45.5, 71.0] (56/97).

| Surface | Labelled | Predicted | Precision [95%] (TP/predicted) | Recall [95%] (TP/labelled) |
| --- | --- | --- | --- | --- |
| floor | 52 | 80 | 37.5% [29.5, 44.9] (30/80) | 57.7% [44.1, 70.2] (30/52) |
| glass | 36 | 58 | 24.1% [11.1, 44.8] (14/58) | 38.9% [19.1, 60.0] (14/36) |
| mesh | 6 | 24 | 12.5% [0.0, 36.4] (3/24) | 50.0% [0.0, 100.0] (3/6) |
| net | 3 | 12 | 8.3% [0.0, 25.0] (1/12) | 33.3% [0.0, 50.0] (1/3) |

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

## Calls: accuracy on calls made, with the abstain rate beside it

| Call | n | Rallies | Accuracy on calls made [95%] | Abstain rate [95%] | Accuracy if forced [95%] | ECE | Brier |
| --- | --- | --- | --- | --- | --- | --- | --- |
| in/out | 27 | 11 | n/a (0/0) | 100.0% [100.0, 100.0] (27/27) | 63.0% [42.3, 83.4] (17/27) | 0.381 | 0.368 |
| serve: below_waist | 2 | 2 | n/a (0/0) | 100.0% [100.0, 100.0] (2/2) | 50.0% [0.0, 100.0] (1/2) | 0.458 | 0.239 |
| serve: bounce_behind_line | 2 | 2 | n/a (0/0) | 100.0% [100.0, 100.0] (2/2) | 50.0% [0.0, 100.0] (1/2) | 0.497 | 0.495 |
| serve: server_behind_line | 2 | 2 | n/a (0/0) | 100.0% [100.0, 100.0] (2/2) | 100.0% [100.0, 100.0] (2/2) | 0.000 | 0.000 |
| serve: lands_in_box | 1 | 1 | n/a (0/0) | 100.0% [100.0, 100.0] (1/1) | 100.0% [100.0, 100.0] (1/1) | 0.500 | 0.250 |
| serve: legality | 1 | 1 | n/a (0/0) | 100.0% [100.0, 100.0] (1/1) | 0.0% [0.0, 0.0] (0/1) | 0.996 | 0.993 |

Rally outcome (who won the point): 12 rallies with a labelled winner, 0 calls made, accuracy on calls made n/a, abstain rate 100.0%.

## Coverage: accuracy against the share of calls made

Each row moves the confidence threshold; the frozen threshold stays at 0.90. Calls pooled: in/out, the four serve checks and legality. A call's stored confidence is its own confidence times P(real) of the bounce or serve it is about; every scored call is about a labelled (real) event, so the last two columns also show the confidence given that the event is real (as if a person had confirmed it).

| Threshold | All calls: share made | All calls: accuracy | In/out: share made | In/out: accuracy | If event real, all calls: share made | If event real: accuracy |
| --- | --- | --- | --- | --- | --- | --- |
| 0.00 | 100.0% | 62.9% | 100.0% | 63.0% | 100.0% | 62.9% |
| 0.50 | 20.0% | 71.4% | 25.9% | 71.4% | 100.0% | 62.9% |
| 0.55 | 5.7% | 100.0% | 7.4% | 100.0% | 97.1% | 61.8% |
| 0.60 | 2.9% | 100.0% | 3.7% | 100.0% | 97.1% | 61.8% |
| 0.65 | 2.9% | 100.0% | 3.7% | 100.0% | 91.4% | 62.5% |
| 0.70 | 0.0% | n/a | 0.0% | n/a | 91.4% | 62.5% |
| 0.75 | 0.0% | n/a | 0.0% | n/a | 88.6% | 61.3% |
| 0.80 | 0.0% | n/a | 0.0% | n/a | 88.6% | 61.3% |
| 0.85 | 0.0% | n/a | 0.0% | n/a | 88.6% | 61.3% |
| 0.90 | 0.0% | n/a | 0.0% | n/a | 85.7% | 63.3% |
| 0.95 | 0.0% | n/a | 0.0% | n/a | 85.7% | 63.3% |
| 1.00 | 0.0% | n/a | 0.0% | n/a | 74.3% | 69.2% |

At the frozen threshold the system makes 0.0% of its calls and is right on n/a of them; answering every call it would be right on 62.9%.
Given that the event is real, it would make 85.7% of its calls at the same threshold, right on 63.3%.

## Reliability per call type

Per bin of the confidence in the leading answer: calls, mean confidence, share whose leading answer was right. Stored: the logged confidence; if real: given that the event is real.

| Call | Confidence | Bin | Calls | Mean confidence | Share right |
| --- | --- | --- | --- | --- | --- |
| in_out | stored | 0.0-0.5 | 20 | 0.33 | 60.0% |
| in_out | stored | 0.5-0.6 | 6 | 0.53 | 66.7% |
| in_out | stored | 0.6-0.7 | 1 | 0.66 | 100.0% |
| in_out | if_event_real | 0.6-0.7 | 1 | 0.61 | 100.0% |
| in_out | if_event_real | 0.8-0.9 | 1 | 0.89 | 0.0% |
| in_out | if_event_real | 0.9-1.0 | 25 | 1.00 | 64.0% |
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
| floor | 30 | 1 | 1 | 1 | 1 | 0 | 15 |
| glass | 5 | 14 | 0 | 0 | 3 | 0 | 12 |
| mesh | 0 | 0 | 3 | 0 | 0 | 0 | 3 |
| net | 0 | 0 | 0 | 1 | 1 | 0 | 1 |
| racket | 2 | 0 | 0 | 2 | 53 | 1 | 32 |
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
