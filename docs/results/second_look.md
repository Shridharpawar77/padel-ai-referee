# The second look: bounces the pipeline missed, added by hand (3 Dec)

After the first eval score the reviewer reopened every finished rally of the review at its misses step (about 16:45 to 17:35 on 3 Dec, on a copy of the review page) and added the floor, glass, mesh and net contacts the pipeline had not proposed; never racket or player hits. The pipeline did not change. Written by `scripts/second_look_report.py` from the label files.

Rallies reopened: 5 dev and 14 eval, all finished again on the second look. Added bounces inside the labelled rallies: 22 dev and 94 eval.

A bounce's half is its labelled pixel through the shot's nearest homography; "net" for a net contact; "unplaced" when the shot has no court fit within 30 frames.

| Split | Surface | near | far | net | unplaced | All |
| --- | --- | --- | --- | --- | --- | --- |
| dev | floor | 9 | 9 | 0 | 0 | 18 |
| dev | glass | 1 | 1 | 0 | 0 | 2 |
| dev | mesh | 0 | 0 | 0 | 0 | 0 |
| dev | net | 0 | 0 | 2 | 0 | 2 |
| dev | all | 10 | 10 | 2 | 0 | 22 |
| eval | floor | 24 | 35 | 0 | 0 | 59 |
| eval | glass | 16 | 14 | 0 | 0 | 30 |
| eval | mesh | 1 | 1 | 0 | 0 | 2 |
| eval | net | 0 | 0 | 3 | 0 | 3 |
| eval | all | 41 | 50 | 3 | 0 | 94 |

## Per rally

| Split | Shot | Added | Frames: type, half, in/out label |
| --- | --- | --- | --- |
| dev | 7 | 5 | 1257 floor, near, in; 1287 net, net; 1301 floor, far, in; 1330 floor, near, in; 1362 floor, near, in |
| dev | 30 | 4 | 8584 net, net; 8844 floor, far, in; 8951 floor, near, in; 9054 floor, near, in |
| dev | 34 | 2 | 10124 floor, near, in; 10283 floor, near, in |
| dev | 50 | 2 | 14970 floor, far, in; 15034 floor, far, out |
| dev | 80 | 9 | 24460 floor, far, in; 24463 glass, far; 24546 floor, far, in; 24625 floor, near, out; 24628 glass, near; 24716 floor, far, out; 24882 floor, near, out; 24929 floor, far, in; 25017 floor, far, in |
| eval | 18 | 13 | 4207 glass, near; 4249 floor, far, in; 4271 glass, far; 4347 floor, near, out; 4463 floor, far, out; 4468 glass, far; 4541 floor, far, in; 4587 floor, far, in; 4668 floor, near, out; 4675 glass, near; 4860 floor, near, in; 4950 floor, near, in; 4973 glass, near |
| eval | 19 | 10 | 5125 floor, far, out; 5205 floor, near, out; 5261 floor, far, in; 5340 net, net; 5382 floor, far, in; 5456 floor, far, in; 5473 glass, far; 5521 floor, near, in; 5643 floor, far, in; 5650 mesh, far |
| eval | 20 | 9 | 6176 floor, far, out; 6184 glass, far; 6186 glass, far; 6228 floor, far, in; 6232 glass, far; 6282 floor, far, in; 6411 floor, far, out; 6413 glass, far; 6770 floor, near, out |
| eval | 39 | 10 | 10857 floor, far, out; 10876 floor, far, out; 10894 floor, far, out; 10932 floor, far, out; 11103 floor, near, in; 11246 floor, near, in; 11351 floor, near, in; 11359 glass, near; 11374 mesh, near; 11400 floor, far, in |
| eval | 41 | 6 | 11536 floor, near, in; 11696 floor, near, in; 11717 glass, near; 11896 glass, near; 12086 floor, near, in; 12095 glass, near |
| eval | 43 | 7 | 12351 floor, near, in; 12417 floor, near, out; 12419 glass, near; 12480 floor, far, in; 12697 glass, far; 12803 floor, far, in; 12882 glass, near |
| eval | 45 | 1 | 13101 glass, near |
| eval | 60 | 5 | 18071 floor, far, in; 18156 floor, far, in; 18333 floor, far, unclear; 18342 glass, far; 18391 floor, near, in |
| eval | 62 | 4 | 18601 floor, far, in; 18864 glass, near; 18868 glass, near; 18974 floor, far, out |
| eval | 63 | 3 | 19115 glass, far; 19161 floor, far, in; 19175 glass, far |
| eval | 65 | 6 | 19647 floor, far, in; 19664 glass, far; 19708 net, net; 19716 floor, far, in; 19738 floor, near, in; 19745 floor, near, in |
| eval | 67 | 7 | 20028 floor, near, in; 20106 floor, far, in; 20132 floor, near, in; 20213 glass, near; 20297 floor, near, in; 20396 glass, near; 20435 floor, far, in |
| eval | 84 | 8 | 25469 floor, near, out; 25508 floor, far, in; 25510 glass, far; 25578 floor, near, out; 25586 glass, near; 25637 glass, far; 25648 floor, far, out; 25663 floor, far, in |
| eval | 86 | 5 | 25789 floor, far, in; 25976 floor, far, unclear; 26065 floor, near, in; 26077 glass, near; 26138 net, net |

## Added, but outside the labelled rally (not in the label files, not scored)

38 added bounces lie outside their rally's labelled span: 29 before the serve hit (rally start), 9 at or after the rally end. The label files keep contacts inside [start, end) only, by the rule in `src/padel/review/labels_from_answers.py`. Many of those before the start are floor bounces labelled "out" just before the serve hit: most likely the server's own bounce before serving, which in padel happens behind the service line.

| Shot | Frame | Type | In/out label | Where |
| --- | --- | --- | --- | --- |
| 7 | 1217 | floor | out | before the serve hit (rally start) |
| 18 | 3966 | floor | out | before the serve hit (rally start) |
| 18 | 3983 | floor | out | before the serve hit (rally start) |
| 19 | 5034 | floor | out | before the serve hit (rally start) |
| 19 | 5069 | floor | in | before the serve hit (rally start) |
| 19 | 5076 | glass |  | before the serve hit (rally start) |
| 20 | 5794 | floor | out | before the serve hit (rally start) |
| 20 | 5801 | glass |  | before the serve hit (rally start) |
| 20 | 6018 | floor | in | before the serve hit (rally start) |
| 20 | 6020 | mesh |  | before the serve hit (rally start) |
| 20 | 6096 | floor | out | before the serve hit (rally start) |
| 30 | 8496 | floor | out | before the serve hit (rally start) |
| 34 | 10051 | floor | out | before the serve hit (rally start) |
| 34 | 10342 | net |  | at or after the rally end |
| 34 | 10357 | floor | in | at or after the rally end |
| 34 | 10389 | floor | in | at or after the rally end |
| 43 | 12288 | floor | in | before the serve hit (rally start) |
| 45 | 12996 | floor | out | before the serve hit (rally start) |
| 45 | 13014 | floor | out | before the serve hit (rally start) |
| 45 | 13054 | floor | out | before the serve hit (rally start) |
| 45 | 13261 | net |  | at or after the rally end |
| 50 | 14837 | floor | out | before the serve hit (rally start) |
| 50 | 14879 | floor | in | before the serve hit (rally start) |
| 60 | 18034 | floor | out | before the serve hit (rally start) |
| 62 | 18559 | floor | out | before the serve hit (rally start) |
| 63 | 19013 | floor | out | before the serve hit (rally start) |
| 63 | 19052 | floor | in | before the serve hit (rally start) |
| 63 | 19057 | glass |  | before the serve hit (rally start) |
| 63 | 19108 | floor | out | before the serve hit (rally start) |
| 65 | 19329 | floor | out | before the serve hit (rally start) |
| 65 | 19347 | floor | in | before the serve hit (rally start) |
| 65 | 19400 | floor | out | before the serve hit (rally start) |
| 65 | 19759 | floor | in | at or after the rally end |
| 65 | 19778 | floor | in | at or after the rally end |
| 65 | 19796 | floor | in | at or after the rally end |
| 65 | 19806 | floor | in | at or after the rally end |
| 84 | 25704 | net |  | at or after the rally end |
| 86 | 25745 | floor | out | before the serve hit (rally start) |
