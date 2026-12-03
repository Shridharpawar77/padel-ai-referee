# Ball models compared on the reviewed eval frames

100 random frames of eval live shots (Part 3 of the review: drawn by the plan's seed, before any output was looked at). The reviewer saw a ring at the pipeline's tracked ball and answered: on the ball 47, ball elsewhere (clicked) 31, no ball visible 21, ring not on the ball and no click 1.

**Bias:** the ring was the pipeline's own ball, which comes from WASB, so the test favours WASB within the tolerance: on the frames answered "on the ball" the truth is WASB's track point itself. The "not on the ball" frames have no known position: they are left out of the position rows, and a source sitting on that rejected ring is counted in the last row.

Tolerance: 15 px at 1080p (`src/padel/ball/scoring.py`); half and double shown too.

| Source | WASB rank 1 | TrackNetV3 rank 1 | final track |
| --- | --- | --- | --- |
| Within 7.5 px, of ball frames | 47 / 78 (60%) | 52 / 78 (67%) | 47 / 78 (60%) |
| Within 15 px | 51 / 78 (65%) | 63 / 78 (81%) | 47 / 78 (60%) |
| Within 30 px | 52 / 78 (67%) | 66 / 78 (85%) | 47 / 78 (60%) |
| No point on a ball frame | 7 / 78 (9%) | 0 / 78 (0%) | 28 / 78 (36%) |
| Median error on ball frames with a point (px) | 0.1 | 5.3 | 0.0 |
| False detections on no-ball frames | 21 / 21 (100%) | 19 / 21 (90%) | 2 / 21 (10%) |
| On a ring the reviewer rejected | 0 | 0 | 1 |
| FPS on this Mac (run.json) | 34.52 | 5.57 | WASB plus the track and flight stages |

Raw rank-1 peaks have no score threshold here: any peak counts as a detection, which is why both raw models "detect" on no-ball frames; the final track's Viterbi has a no-ball state.

Within 15 px, split by the answer (the bias lives in the first row):

| Answer | Frames | WASB rank 1 | TrackNetV3 rank 1 | final track |
| --- | --- | --- | --- | --- |
| on_ball | 47 | 40 | 44 | 47 |
| elsewhere | 31 | 11 | 19 | 0 |

## What it says

TrackNetV3's raw rank 1 is on the ball more often than WASB's, even on the frames whose truth is the WASB-based ring, and far more often where the ring was wrong. WASB was chosen without a labelled bake-off (about 6 times faster on this Mac, and cleaner in session A's QA); this is the first labelled check, made after the freeze, so nothing changed. The final track's misses on frames with a visible ball are the only measure of true detection recall in the labelled set (the rally review added no missed contacts). Frames from shots without a rally log (47, 69, 89) are included: the frames were drawn from the pre-label rule's live eval shots before the review.
