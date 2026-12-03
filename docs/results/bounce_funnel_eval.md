# Where each labelled bounce was lost (eval)

Labelled bounces (floor, glass, mesh, net) of finished eval rallies (0 unfinished rallies left out). A peak or track point counts within 30 px of the labelled ball, within ±1 frame. Each cell: yes / asked (a stage is not asked when the label has no pixel, or, for in/out, when it is not a floor bounce labelled in or out).

A bounce's half comes from its labelled pixel through the shot's homography, not from the label's side (the pipeline's own guess, which the review page could not correct). The two disagree on 1 of 94 near or far bounces. A wall contact is above the floor, so a near one high up can map to the far half.

| Stage | near | far | net | all |
| --- | --- | --- | --- | --- |
| WASB raw peak | 55 / 56 | 36 / 38 | 3 / 3 | 94 / 97 |
| TrackNetV3 raw peak | 55 / 56 | 37 / 38 | 3 / 3 | 95 / 97 |
| in the final track | 56 / 56 | 38 / 38 | 3 / 3 | 97 / 97 |
| contact candidate (±3 frames) | 56 / 56 | 38 / 38 | 3 / 3 | 97 / 97 |
| type right | 30 / 56 | 20 / 38 | 1 / 3 | 51 / 97 |
| in/out right | 13 / 34 | 4 / 15 | 0 / 0 | 17 / 49 |

**Lost at** (the first stage of the chain WASB peak, track, candidate, type, in/out that said no):

| Lost at | near | far | net | all |
| --- | --- | --- | --- | --- |
| WASB raw peak | 1 | 2 | 0 | 3 |
| in the final track | 0 | 0 | 0 | 0 |
| contact candidate (±3 frames) | 0 | 0 | 0 | 0 |
| type right | 25 | 17 | 2 | 44 |
| in/out right | 8 | 5 | 0 | 13 |
| kept to the end | 22 | 14 | 1 | 37 |
| bounces | 56 | 38 | 3 | 97 |
