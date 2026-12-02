# Speed per stage

Machine: Apple M4 (16 GB), macOS; MPS = Apple GPU through PyTorch. Frames are source frames at 29.97 fps; a stage at 29.97 fps or more keeps up with the video.

| Stage | Device | Frames | Seconds | FPS | What is timed |
| --- | --- | --- | --- | --- | --- |
| Players: RF-DETR Small + ByteTrack | mps | 25652 | 2201.7 | 11.65 | decode, detection, tracking |
| Players: court filter, slots, RTMPose-m | cpu (onnxruntime) | 25652 | 3189.2 | 8.04 | pose for up to 4 players per frame |
| Ball: WASB (tennis weights) | mps | 25652 | 743.1 | 34.52 | decode, resize, model, peak search |
| Ball track (Viterbi, gaps) | cpu | 24272 | 0.79 | 30571.5 | top-3 peaks to one track |
| Camera from homography | cpu | 24272 | 1.75 | 13868.5 | one fit per 10-frame court sample |
| Ball flight in 3D (session C3) | cpu (7 processes) | 24272 | 253.3 | 95.8 | two passes per shot: flights, joint contact fits, reflections, Viterbi again, gap filling; one process per shot on the CPU cores |
| Contacts: candidates, features, types | cpu | 24272 | 2.47 | 9829.1 | per shot, from the track |
| Rally logs and calls | cpu | 24272 | 2.38 | 10204.0 | rules engine, calls, validation, writing |
| Shots: TransNetV2 + cut rule, pre-labels | | | | not measured | not recorded by session A |
| Court homography fit | | | | not measured | not recorded per run; session A's report gives about 3 minutes for the 50 candidate shots (25,652 frames), roughly 140 fps |

**End to end over the timed stages: 4.0 fps** (250 ms per frame), dominated by pose and player detection. Shot detection and the court fit are not included (not timed).

How the speed changed session by session: docs/results/speed_history.md.
