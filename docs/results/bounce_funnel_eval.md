# Where each labelled bounce was lost (eval)

Labelled bounces (floor, glass, mesh, net) of finished eval rallies (0 unfinished rallies left out). A peak or track point counts within 30 px of the labelled ball, within ±1 frame. Each cell: yes / asked (a stage is not asked when the label has no pixel). Columns near, far, net and all are the first labels' bounces (proposals the reviewer confirmed); the "added" columns are the bounces added on the second look, which the review never proposed. The last stage is the contact model's P(real) of the nearest candidate (E's in/out stage was dropped: the in/out answers mean in front of or behind the service line).

A bounce's half comes from its labelled pixel through the shot's homography, not from the label's side (the pipeline's own guess, which the review page could not correct). The two disagree on 1 of 185 near or far bounces. A wall contact is above the floor, so a near one high up can map to the far half.

| Stage | near | far | net | all | added near | added far | added net | added all |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| WASB raw peak | 55 / 56 | 36 / 38 | 3 / 3 | 94 / 97 | 32 / 41 | 32 / 50 | 1 / 3 | 65 / 94 |
| TrackNetV3 raw peak | 55 / 56 | 37 / 38 | 3 / 3 | 95 / 97 | 41 / 41 | 50 / 50 | 2 / 3 | 93 / 94 |
| in the final track | 56 / 56 | 38 / 38 | 3 / 3 | 97 / 97 | 18 / 41 | 23 / 50 | 1 / 3 | 42 / 94 |
| contact candidate (±3 frames) | 56 / 56 | 38 / 38 | 3 / 3 | 97 / 97 | 12 / 41 | 17 / 50 | 0 / 3 | 29 / 94 |
| type right | 30 / 56 | 20 / 38 | 1 / 3 | 51 / 97 | 4 / 41 | 5 / 50 | 0 / 3 | 9 / 94 |
| asserted (P(real) >= 0.5) | 15 / 56 | 5 / 38 | 0 / 3 | 20 / 97 | 4 / 41 | 0 / 50 | 0 / 3 | 4 / 94 |

**Lost at** (the first stage of the chain WASB peak, track, candidate, type, asserted that said no):

| Lost at | near | far | net | all | added near | added far | added net | added all |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| WASB raw peak | 1 | 2 | 0 | 3 | 9 | 18 | 2 | 29 |
| in the final track | 0 | 0 | 0 | 0 | 14 | 9 | 0 | 23 |
| contact candidate (±3 frames) | 0 | 0 | 0 | 0 | 10 | 8 | 1 | 19 |
| type right | 25 | 17 | 2 | 44 | 5 | 10 | 0 | 15 |
| asserted (P(real) >= 0.5) | 20 | 17 | 1 | 38 | 2 | 5 | 0 | 7 |
| kept to the end | 10 | 2 | 0 | 12 | 1 | 0 | 0 | 1 |
| bounces | 56 | 38 | 3 | 97 | 41 | 50 | 3 | 94 |
