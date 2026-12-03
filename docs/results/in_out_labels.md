# In/out answers against the service line, through the homography

The reviewer's in/out answer on a floor bounce means in front of the service line (in) or behind it (out). Each finished rally's floor bounces answered in or out, with a labelled pixel and a court fit within 30 frames, are mapped through the shot's nearest homography: the answer agrees when "out" lands within 3.05 m of a back wall (behind a service line, 6.95 m from the net) and "in" does not. This checks the court fit and the clicks, not the pipeline. Written by `scripts/in_out_label_check.py`.

| Split | Bounces compared | Agree | Of them added on the second look: agree |
| --- | --- | --- | --- |
| dev | 28 | 27 (96%) | 18 of 18 |
| eval | 106 | 100 (94%) | 55 of 57 |

## The bounces that disagree

| Split | Shot | Frame | Answer | Court point (m) | Source |
| --- | --- | --- | --- | --- | --- |
| dev | 80 | 24930 | in | 5.75, 17.42 | proposal |
| eval | 18 | 4395 | in | 5.53, 17.28 | proposal |
| eval | 18 | 5017 | out | 6.65, 3.48 | proposal |
| eval | 62 | 18921 | in | 2.93, 17.56 | proposal |
| eval | 84 | 25467 | out | 5.72, 3.38 | proposal |
| eval | 84 | 25508 | in | 0.32, 17.18 | added |
| eval | 86 | 26065 | in | 8.62, 1.04 | added |
