# Where each labelled bounce was lost (dev)

Labelled bounces (floor, glass, mesh, net) of finished dev rallies (0 unfinished rallies left out). A peak or track point counts within 30 px of the labelled ball, within ±1 frame. Each cell: yes / asked (a stage is not asked when the label has no pixel). Columns near, far, net and all are the first labels' bounces (proposals the reviewer confirmed); the "added" columns are the bounces added on the second look, which the review never proposed. The last stage is the contact model's P(real) of the nearest candidate (E's in/out stage was dropped: the in/out answers mean in front of or behind the service line).

A bounce's half comes from its labelled pixel through the shot's homography, not from the label's side (the pipeline's own guess, which the review page could not correct). The two disagree on 1 of 40 near or far bounces. A wall contact is above the floor, so a near one high up can map to the far half.

| Stage | near | far | net | all | added near | added far | added net | added all |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| WASB raw peak | 12 / 12 | 8 / 8 | 0 / 0 | 20 / 20 | 9 / 10 | 6 / 10 | 2 / 2 | 17 / 22 |
| TrackNetV3 raw peak | 12 / 12 | 8 / 8 | 0 / 0 | 20 / 20 | 9 / 10 | 10 / 10 | 2 / 2 | 21 / 22 |
| in the final track | 12 / 12 | 8 / 8 | 0 / 0 | 20 / 20 | 4 / 10 | 2 / 10 | 0 / 2 | 6 / 22 |
| contact candidate (±3 frames) | 12 / 12 | 8 / 8 | 0 / 0 | 20 / 20 | 4 / 10 | 2 / 10 | 0 / 2 | 6 / 22 |
| type right | 6 / 12 | 5 / 8 | 0 / 0 | 11 / 20 | 2 / 10 | 2 / 10 | 0 / 2 | 4 / 22 |
| asserted (P(real) >= 0.5) | 5 / 12 | 0 / 8 | 0 / 0 | 5 / 20 | 0 / 10 | 0 / 10 | 0 / 2 | 0 / 22 |

**Lost at** (the first stage of the chain WASB peak, track, candidate, type, asserted that said no):

| Lost at | near | far | net | all | added near | added far | added net | added all |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| WASB raw peak | 0 | 0 | 0 | 0 | 1 | 4 | 0 | 5 |
| in the final track | 0 | 0 | 0 | 0 | 5 | 4 | 2 | 11 |
| contact candidate (±3 frames) | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 1 |
| type right | 6 | 3 | 0 | 9 | 1 | 0 | 0 | 1 |
| asserted (P(real) >= 0.5) | 3 | 5 | 0 | 8 | 2 | 2 | 0 | 4 |
| kept to the end | 3 | 0 | 0 | 3 | 0 | 0 | 0 | 0 |
| bounces | 12 | 8 | 0 | 20 | 10 | 10 | 2 | 22 |
