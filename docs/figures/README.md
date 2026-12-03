# Figures for the deck

Each is at most 1600 px wide and under 300 KB. Eval numbers are from the
frozen pipeline (commit `e89f7c5`), scored once (`docs/results/eval.md`).

| Figure | What it shows | The numbers behind it |
| --- | --- | --- |
| `demo_still_eval_shot_018.jpg` | A frame of eval shot 18 (never tuned on) with every overlay: court lines, ball, named player boxes, the event log with the rally-stats line, the minimap, the legend | Rally 1 at 0:10: hits A 6, B 2; bounces 2 near, 1 far; the bounce at source frame 4395 abstains at confidence 0.28, leaning IN (`demo/data/shot_018/events.json`) |
| `court_and_walls_shot_018.jpg` | The court fit and the camera's walls on eval shot 18: floor lines white, net top yellow, glass cyan, mesh magenta, from one homography per 10 frames and the pinhole camera recovered from it | f = 2698 px at frame 4496; the walls are FIP's stepped layout (`configs/court.yaml`) |
| `flights_from_above_and_side_shot_080.jpg` | One rally's fitted 3D flights (dev shot 80) from above and from the side, with each contact typed by the fit | C3's flight stage: gravity and drag between contacts; depth along the camera's line of sight known to about 0.8 m |
| `side_view_eval_shot_018.png` | The page's side view for a whole eval clip (shot 18): every fitted 3D flight as a band 0.8 m wide (the depth uncertainty along the camera's line of sight), contacts where the pipeline put them, gaps where no flight was fitted | C3's good flight fits of the clip (`demo/data/shot_018/overlay.json`, `points_m`); the page draws the same, synced to the video |
| `reliability_dev.png`, `reliability_eval.png` | Reliability diagrams per call group (in/out, the four serve checks pooled, legality): share of calls whose leaning was right against their confidence, with the logged confidence and with the confidence if the event is real | Eval in/out: 20 calls with logged confidence under 0.5 right on 60%; 25 at about 1.00 if the bounce is real, right on 64% (overconfident). Dev: 21 calls |
| `coverage_dev.png`, `coverage_eval.png` | Accuracy against the share of calls made as the threshold moves, both confidences, the frozen 0.90 marked | Eval: 0 of 35 calls made at 0.90; 63% right answering all; if the event is real, 30 of 35 made at 0.90, right on 63% |
| `per_surface_eval.png` | Bounce precision and recall per surface with 95% intervals over rallies, asserted contacts and every candidate | Floor asserted 58% / 13% (7/12, 7/52); every candidate floor 38% / 58%, glass 24% / 39%, mesh 13% / 50%, net 8% / 33% |
| `bounce_funnel_eval.png`, `bounce_funnel_dev.png` | Where each labelled bounce was lost, near and far halves apart: WASB peak, TrackNetV3 peak, track, candidate, type, in/out | Eval: 97 of 97 had a candidate (every label is a proposal); type right 51 of 97 (near 30/56, far 20/38); in/out right 17 of 49 |
| `errors_rules_could_not_place_it__other.jpg` | Crops (frames -2, 0, +2) of eval bounces the image rules left "other" | 19 of the 60 eval bounces lost |
| `errors_floor_and_wall_confused.jpg` | Eval bounces typed floor for glass or glass for floor, near the camera | 7 |
| `errors_lost_at_in_out_right.jpg` | Eval floor bounces whose in/out call leaned the other way from the label | 13 |
| `errors_out_inside_lines.jpg` | Eval floor bounces labelled "out" that lie inside the lines: on or beyond the service line | 18 of 20 "out" labels lie beyond a service line |
| `errors_reflection.jpg` | Proposals the reviewer rejected that sit on a mirrored copy of the ball's path (mirror test) | 11 of 291 eval rejections; 10 in the far back glass |
| `ball_models.png` | WASB rank 1, TrackNetV3 rank 1 and the final track on 100 random eval frames | Within 15 px of the ball on 78 ball frames: 65%, 81%, 60%; a point on 21 no-ball frames: 100%, 90%, 10%; 34.5 and 5.6 fps |
