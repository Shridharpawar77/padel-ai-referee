# Flight stage: sanity numbers on dev shots

23 dev shots. None of these is an accuracy number: no labels exist. Written by `scripts/flight_sanity.py`.

1. Detected track frames within 4 px of a flight that fits well: 2268 of 5303 (43%).
2. Height (m) of the free-point fit at contacts fitted as floor bounces (should be near 0): median 0.69 (10th to 90th percentile 0.28 to 1.11), n = 6. Not near 0: the free point's depth is set by the hitter prior (it sits at the nearest player's foot y), not by the pixels; LIMITATIONS.md.
3. Hit heights (m) at contacts fitted as racket hits: median 0.72 (10th to 90th percentile 0.25 to 1.72), n = 23. Ball speed just after the hit (m/s; the part along the camera's line of sight is poorly seen): median 18.32 (10th to 90th percentile 8.97 to 31.87), n = 23.
4. Fitted floor bounces landing inside the court: 28 of 31.
5. Reflections rejected per dev shot: shot 12: 2, shot 50: 1 (total 3; every other dev shot 0).
