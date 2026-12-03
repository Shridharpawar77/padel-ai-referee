# Where each labelled bounce was lost (dev)

Labelled bounces (floor, glass, mesh, net) of finished dev rallies (0 unfinished rallies left out). A peak or track point counts within 30 px of the labelled ball, within ±1 frame. Each cell: yes / asked (a stage is not asked when the label has no pixel, or, for in/out, when it is not a floor bounce labelled in or out).

A bounce's half comes from its labelled pixel through the shot's homography, not from the label's side (the pipeline's own guess, which the review page could not correct). The two disagree on 1 of 20 near or far bounces. A wall contact is above the floor, so a near one high up can map to the far half.

| Stage | near | far | net | all |
| --- | --- | --- | --- | --- |
| WASB raw peak | 12 / 12 | 8 / 8 | 0 / 0 | 20 / 20 |
| TrackNetV3 raw peak | 12 / 12 | 8 / 8 | 0 / 0 | 20 / 20 |
| in the final track | 12 / 12 | 8 / 8 | 0 / 0 | 20 / 20 |
| contact candidate (±3 frames) | 12 / 12 | 8 / 8 | 0 / 0 | 20 / 20 |
| type right | 6 / 12 | 5 / 8 | 0 / 0 | 11 / 20 |
| in/out right | 3 / 7 | 2 / 3 | 0 / 0 | 5 / 10 |

**Lost at** (the first stage of the chain WASB peak, track, candidate, type, in/out that said no):

| Lost at | near | far | net | all |
| --- | --- | --- | --- | --- |
| WASB raw peak | 0 | 0 | 0 | 0 |
| in the final track | 0 | 0 | 0 | 0 |
| contact candidate (±3 frames) | 0 | 0 | 0 | 0 |
| type right | 6 | 3 | 0 | 9 |
| in/out right | 1 | 0 | 0 | 1 |
| kept to the end | 5 | 5 | 0 | 10 |
| bounces | 12 | 8 | 0 | 20 |
