# Speed per stage

Machine: Apple M4 (16 GB), macOS; MPS = Apple GPU through PyTorch. Frames are source frames at 29.97 fps; a stage at 29.97 fps or more keeps up with the video.

| Stage | Device | Frames | Seconds | FPS | What is timed |
| --- | --- | --- | --- | --- | --- |
| Players: RF-DETR Small + ByteTrack | mps | 25652 | 2201.7 | 11.65 | decode, detection, tracking |
| Players: court filter, slots, RTMPose-m | cpu (onnxruntime) | 25652 | 3206.9 | 8.0 | pose for up to 4 players per frame |
| Ball: WASB (tennis weights) | mps | 25652 | 743.1 | 34.52 | decode, resize, model, peak search |
| Ball track (Viterbi, gaps) | cpu | 24272 | 0.29 | 83183.8 | top-3 peaks to one track |
| Camera from homography | cpu | 24272 | 1.71 | 14232.3 | one fit per 10-frame court sample |
| Contacts: candidates, features, types | cpu | 24272 | 2.37 | 10256.7 | per shot, from the track |
| Rally logs and calls | cpu | 24272 | 2.86 | 8496.6 | rules engine, calls, validation, writing |
| Shots: TransNetV2 + cut rule, pre-labels | | | | not measured | not recorded by session A |
| Court homography fit | | | | not measured | not recorded per run; session A's report gives about 3 minutes for the 50 candidate shots (25,652 frames), roughly 140 fps |

**End to end over the timed stages: 4.2 fps** (240 ms per frame), dominated by pose and player detection. Shot detection and the court fit are not included (not timed).
