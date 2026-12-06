# Racket hits checked by padel's logic: the dev measure (session L, item 2)

Logs: `results_v1_1/rallies`, dev split; labels: `labels/dev/rallies.json` (5 labelled rallies: shots [7, 30, 34, 50, 80]). Matched as the scorer matches.

## Logged racket hits inside the labelled rallies, by what the label says

| Label | Logged racket hits |
| --- | --- |
| racket | 13 |
| nothing | 6 |
| total | 19 |

## Consecutive racket hits by the same team (no contact on the other half between)

| Shot | First hit (frame, end) | Its label | Its evidence | Second hit | Its label | Its evidence |
| --- | --- | --- | --- | --- | --- | --- |
| 30 | 8819 (near, near_left) | racket | {"height_m": 0.722, "wrist_m": 0.401, "floor_minus_free": -3.6, "p": 0.6688} | 8894 (near, near_left) | racket | {"height_m": 0.925, "wrist_m": 0.516, "floor_minus_free": -2.1, "p": 0.5104} |
| 50 | 14947 (far, far_right) | nothing | {"height_m": null, "wrist_m": null, "floor_minus_free": null, "p": 0.6379} | 15098 (far, far_right) | nothing | {"height_m": null, "wrist_m": null, "floor_minus_free": null, "p": 0.1459} |
| 80 | 24683 (far, far_right) | racket | {"height_m": null, "wrist_m": null, "floor_minus_free": null, "p": 0.5531} | 24756 (far, far_right) | nothing | {"height_m": null, "wrist_m": null, "floor_minus_free": null, "p": 0.3777} |
| 80 | 24756 (far, far_right) | nothing | {"height_m": null, "wrist_m": null, "floor_minus_free": null, "p": 0.3777} | 24816 (far, far_right) | racket | {"height_m": 0.201, "wrist_m": 0.319, "floor_minus_free": null, "p": 0.5213} |
| 80 | 24816 (far, far_right) | racket | {"height_m": 0.201, "wrist_m": 0.319, "floor_minus_free": null, "p": 0.5213} | 24848 (far, far_right) | racket | {"height_m": null, "wrist_m": null, "floor_minus_free": null, "p": 0.5215} |
| 80 | 24848 (far, far_right) | racket | {"height_m": null, "wrist_m": null, "floor_minus_free": null, "p": 0.5215} | 24869 (far, far_left) | nothing | {"height_m": null, "wrist_m": null, "floor_minus_free": 20.8, "p": 0.1663} |
| 80 | 24869 (far, far_left) | nothing | {"height_m": null, "wrist_m": null, "floor_minus_free": 20.8, "p": 0.1663} | 24941 (far, far_right) | nothing | {"height_m": null, "wrist_m": null, "floor_minus_free": null, "p": 0.3041} |

## Version 1.2 on dev: every retype and its label

| Shot | Frame | Was | Now | Why | Label |
| --- | --- | --- | --- | --- | --- |
| 2 | 986 | racket | other | second racket hit in a row by the far team | outside the labelled rallies |
| 9 | 1650 | racket | other | second racket hit in a row by the far team | outside the labelled rallies |
| 11 | 2166 | racket | floor | at floor height, no wrist within reach | outside the labelled rallies |
| 12 | 2503 | racket | other | second racket hit in a row by the far team | outside the labelled rallies |
| 14 | 2865 | racket | other | second racket hit in a row by the near team | outside the labelled rallies |
| 25 | 7606 | racket | other | second racket hit in a row by the far team | outside the labelled rallies |
| 32 | 9497 | racket | other | second racket hit in a row by the far team | outside the labelled rallies |
| 32 | 9582 | racket | other | second racket hit in a row by the far team | outside the labelled rallies |
| 32 | 9694 | racket | other | second racket hit in a row by the far team | outside the labelled rallies |
| 52 | 15527 | racket | other | second racket hit in a row by the far team | outside the labelled rallies |
| 53 | 15768 | racket | other | second racket hit in a row by the far team | outside the labelled rallies |
| 55 | 16408 | racket | other | second racket hit in a row by the near team | outside the labelled rallies |
| 57 | 16720 | racket | other | second racket hit in a row by the far team | outside the labelled rallies |
| 59 | 17801 | racket | floor | at floor height, no wrist within reach | outside the labelled rallies |
| 72 | 21964 | racket | other | second racket hit in a row by the far team | outside the labelled rallies |
| 72 | 21993 | racket | other | second racket hit in a row by the far team | outside the labelled rallies |
| 73 | 22480 | racket | other | second racket hit in a row by the far team | outside the labelled rallies |
| 75 | 23071 | racket | other | second racket hit in a row by the far team | outside the labelled rallies |
| 75 | 23167 | racket | other | second racket hit in a row by the far team | outside the labelled rallies |
| 75 | 23253 | racket | other | second racket hit in a row by the far team | outside the labelled rallies |
| 75 | 23361 | racket | other | second racket hit in a row by the near team | outside the labelled rallies |
| 79 | 24198 | racket | other | second racket hit in a row by the far team | outside the labelled rallies |
| 80 | 24756 | racket | other | second racket hit in a row by the far team | nothing |
| 80 | 24869 | racket | other | second racket hit in a row by the far team | nothing |

## The three checks (labelled dev rallies only)

1. Retypes right 2, wrong 0 (right: the label is the new type, or no label and "other").
2. Labelled floor bounces matched by a logged floor contact: 8 under 1.1, 8 under 1.2 (of 28).
3. Racket precision 0.684 -> 0.765 (13/19 -> 13/17); labelled racket hits matched 13 -> 13 (of 19).

Passed: check 1 yes, check 2 NO, check 3 yes. Version 1.2 goes on to eval only if all three pass.
