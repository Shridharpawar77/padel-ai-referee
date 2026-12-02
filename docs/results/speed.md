# Speed per stage

Machine: Apple M4 (16 GB), macOS; MPS = Apple GPU through PyTorch. Frames are source frames at 29.97 fps; a stage at 29.97 fps or more keeps up with the video.

| Stage | Device | Frames | Seconds | FPS | What is timed |
| --- | --- | --- | --- | --- | --- |
| Players: RF-DETR Small + ByteTrack | mps | 25652 | 2201.7 | 11.65 | decode, detection, tracking |
| Players: court filter, slots, RTMPose-m | cpu (onnxruntime) | 25652 | 3206.9 | 8.0 | pose for up to 4 players per frame |
| Ball: WASB (tennis weights) | mps | 25652 | 743.1 | 34.52 | decode, resize, model, peak search |
| Ball track (Viterbi, gaps) | cpu | 24272 | 0.32 | 76517.6 | top-3 peaks to one track |
| Camera from homography | cpu | 24272 | 1.76 | 13801.1 | one fit per 10-frame court sample |
| Ball flight in 3D (session C3) | cpu (7 processes) | 24272 | 333.74 | 72.7 | two passes per shot: flights, joint contact fits, reflections, Viterbi again, gap filling; one process per shot on the CPU cores |
| Contacts: candidates, features, types | cpu | 24272 | 2.76 | 8796.4 | per shot, from the track |
| Rally logs and calls | cpu | 24272 | 4.31 | 5636.5 | rules engine, calls, validation, writing |
| Shots: TransNetV2 + cut rule, pre-labels | | | | not measured | not recorded by session A |
| Court homography fit | | | | not measured | not recorded per run; session A's report gives about 3 minutes for the 50 candidate shots (25,652 frames), roughly 140 fps |

**End to end over the timed stages: 3.9 fps** (254 ms per frame), dominated by pose and player detection. Shot detection and the court fit are not included (not timed).
