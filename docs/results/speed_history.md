# How the processing speed changed, session by session

From the git history of `docs/results/speed.md` (commits 2102116 by C2,
76802ed by C3, 9f8445d by C4) and the session reports. Machine: Apple M4,
16 GB. "End to end" is speed.md's figure: the sum over the timed stages of
seconds per frame, so it covers the stages after the shot cuts and the court
fit, which nobody has timed yet (session E times them on an idle Mac).
Frames are source frames (29.97 fps); the heavy stages ran on the 25,652
frames of the 50 candidate live shots, the event stages on the 24,272 frames
of the 46 shots with a court fit.

| Session | End to end (timed stages) | What changed the speed | Source |
| --- | --- | --- | --- |
| A (overnight 1 to 2 Dec) | 4.2 fps (240 ms per frame) | Perception only: RF-DETR Small + ByteTrack 11.65 fps (MPS), court filter + RTMPose-m 8.0 fps (CPU, ONNX Runtime), WASB 34.5 fps (MPS). TrackNetV3 ran at 5.6 fps for the comparison; had it been the ball model, end to end would have been about 2.6 fps. | docs/overnight_report.md; `data/derived/*/run.json` |
| C2 (2 Dec, day) | 4.2 fps (240 ms) | Added the ball track (83,184 fps), camera (14,232 fps), contacts (10,257 fps) and rally logs (8,497 fps): together about 0.5 ms per frame, nothing against perception. First speed.md. | speed.md at 2102116; docs/day2_report.md |
| C3 (2 Dec) | 3.9 fps (254 ms) | Added the 3D flight stage: 72.7 fps on 7 CPU processes (334 s), about 14 ms per frame. The contact and rally stages read the flights and slowed to 8,796 and 5,637 fps. | speed.md at 76802ed; docs/day2_report_C3.md |
| C4 (2 Dec) | 4.0 fps (250 ms) | The flight stage's second run took 253 s (95.8 fps, again 7 processes; no code change to it, so the gap from C3's 334 s is run-to-run variation on a shared Mac). The still-point passes slowed the track stage to 30,572 fps; the far-bounce search and side-wall retype run inside the contact stage (9,829 fps). The pose row was re-summed after shots 25 and 30 were re-run (8.04 fps). The court-jump check (about 25 s over the 46 shots, mostly decoding) is not in the table. | speed.md at 9f8445d; docs/day2_report_C4.md |
| E1 (2 Dec, evening) | not re-timed | The physical rules and the learned type step run inside the contact stage, the serve change inside the rally stage: plain Python over a few hundred candidates per shot. The stages' own run.json from the re-run show 2.5 s (contacts) and 2.8 s (rallies) for 24,272 frames, as before, but they ran while the review was open, so they are not a timing run and speed.md was not regenerated. | docs/e1_report.md |
| E (3 Dec) | 4.0 fps over the whole video's 27,835 frames (115.6 minutes for 15.5 minutes of video, 7.5 minutes per minute) | Nothing in the pipeline got faster or slower: the front stages were timed for the first time (shot cuts 244 s, shot features 39 s, pre-labels 5 s, court fit 217 s, court-jump check 39 s; 9 minutes together, 7.8% of the total). They are cheaper per frame than the timed stages, so the whole-video figure equals the timed-stage one. The contact and rally stages re-ran at the freeze in 2.8 s each. | speed.md, "The whole Rotterdam video" |

**What dominates, every session:** at C4, pose (124 ms per frame) and
player detection (86 ms) are 84% of the timed time, the ball model (29 ms)
12%, the flight stage (10 ms) 4%, and every other stage together under 0.1%.
