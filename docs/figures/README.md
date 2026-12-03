# Figures for the deck

Each is at most 1600 px wide and under 300 KB. Eval numbers are from the
frozen pipeline (commit `e89f7c5`), scored on labels with the missed bounces
added on a second look (3 Dec), pipeline unchanged (`docs/results/eval.md`;
the first score is `docs/results/eval_first_labels.md`). Since session F,
in/out is scored on serves only (the reviewer's in/out answers mean in front
of or behind the service line).

| Figure | What it shows | The numbers behind it |
| --- | --- | --- |
| `demo_still_eval_shot_018.jpg` | A frame of eval shot 18 (never tuned on) with every overlay: court lines, ball, named player boxes, the event log with the rally-stats line, the minimap, the legend | Rally 1 at 0:10: hits A 6, B 2; bounces 2 near, 1 far; the bounce at source frame 4395 abstains at confidence 0.28, leaning IN (`demo/data/shot_018/events.json`) |
| `court_and_walls_shot_018.jpg` | The court fit and the camera's walls on eval shot 18: floor lines white, net top yellow, glass cyan, mesh magenta, from one homography per 10 frames and the pinhole camera recovered from it | f = 2698 px at frame 4496; the walls are FIP's stepped layout (`configs/court.yaml`) |
| `flights_from_above_and_side_shot_080.jpg` | One rally's fitted 3D flights (dev shot 80) from above and from the side, with each contact typed by the fit | C3's flight stage: gravity and drag between contacts; depth along the camera's line of sight known to about 0.8 m |
| `side_view_eval_shot_018.png` | The page's side view for a whole eval clip (shot 18): every fitted 3D flight as a band 0.8 m wide (the depth uncertainty along the camera's line of sight), contacts where the pipeline put them, gaps where no flight was fitted; each flight numbered at its highest point, with its speed just after the contact that started it and its height listed above ("uncertain" where the fit's own uncertainty is 15% or more) | 8 flights: speeds 69, 39, 42, 19 km/h where sure (3 uncertain, 1 with no contact before it), tops 1.1 to 4.5 m (`demo/data/shot_018/overlay.json`, `label`) |
| `reliability_dev.png`, `reliability_eval.png` | Reliability diagrams per call group (the serve's lands in box, which is its in/out; the other three serve checks pooled; legality): share of calls whose leaning was right against their confidence, with the logged confidence and with the confidence if the event is real | Eval: 8 serve calls in 2 serves (1 lands in box, 6 other checks, 1 legality). Dev: 15. Too few to read a calibration from |
| `coverage_dev.png`, `coverage_eval.png` | Accuracy against the share of serve calls made as the threshold moves, both confidences, the frozen 0.90 marked | Eval: 0 of 8 calls made at 0.90; 5 of 8 right answering all; if the serve is real, 5 made at 0.90, right on 3. No stored confidence reaches 0.50, so the stored curve is one point at "answer all", under the other curve's end |
| `per_surface_eval.png` | Bounce precision and recall per surface with 95% intervals over rallies, asserted contacts and every candidate | Floor asserted 58% / 6% (7/12, 7/111); every candidate floor 44% / 32%, glass 26% / 23%, mesh 13% / 38%, net 8% / 17% |
| `bounce_funnel_eval.png`, `bounce_funnel_dev.png` | Where each labelled bounce was lost, near and far halves apart, in two panels: the first labels (confirmed proposals) and the bounces added on the second look (missed): WASB peak, TrackNetV3 peak, track, candidate, type, asserted | Eval added: WASB peak 65 of 94, TrackNetV3 93 of 94, in the track 42, candidate 29, type right 9, asserted 4. First labels: candidate 97 of 97, type right 51 |
| `errors_added_lost_at_wasb_peak.jpg` | Crops (frames -2, 0, +2) at the labelled ball of eval bounces the pipeline missed with no WASB peak there: the ball is visible in each ring | 29 of the 94 missed eval bounces; TrackNetV3 had a peak at 28 |
| `errors_rules_could_not_place_it__other.jpg` | Crops (frames -2, 0, +2) of eval bounces the image rules left "other" (first labels) | 19 of the 60 first-label eval bounces lost at the type or detector stages |
| `errors_floor_and_wall_confused.jpg` | Eval bounces typed floor for glass or glass for floor, near the camera (first labels) | 7 |
| `errors_removed_by_the_one_bounce_rule.jpg` | Eval floor bounces E1's one-bounce rule retyped (first labels) | 7 |
| `errors_out_inside_lines.jpg` | Eval floor bounces labelled "out" that lie inside the lines: on or beyond the service line, which is what "out" meant | E: 18 of 20 "out" labels lie beyond a service line; with the second look's bounces the labelled positions agree with the service line on 100 of 106 (`in_out_labels.md`) |
| `errors_reflection.jpg` | Proposals the reviewer rejected that sit on a mirrored copy of the ball's path (mirror test) | 11 of 291 eval rejections; 10 in the far back glass |
| `ball_models.png` | WASB rank 1, TrackNetV3 rank 1 and the final track on 100 random eval frames | Within 15 px of the ball on 78 ball frames: 65%, 81%, 60%; a point on 21 no-ball frames: 100%, 90%, 10%; 34.5 and 5.6 fps |
