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
| Shots: TransNetV2 + cut rule (session E) | mps | 27835 | 243.7 | 114.2 | the whole video: decode, TransNetV2, frame-difference spikes, cuts |
| Shots: features for the live-play classifier (session E) | cpu | 27835 | 38.9 | 715.6 | colour and line features per shot |
| Shots: pre-labels (session E) | cpu | 27835 | 4.8 | 5799.0 | the pre-label rule; the dev-trained classifier itself takes about a second in after_review.py |
| Court homography fit (session E) | cpu | 25652 | 216.9 | 118.3 | one fit per 10-frame sample over the 50 candidate live shots; timed without the clicked references (the frozen run used them; same fitting code) |
| Court-jump check (session E) | cpu | 25652 | 38.6 | 664.6 | optical flow on corners per sample pair, mostly decoding |

**End to end over the timed stages: 4.0 fps** (250 ms per frame), dominated by pose and player detection. Shot detection and the court fit are not included (not timed).

How the speed changed session by session: docs/results/speed_history.md.

## The whole Rotterdam video, end to end (session E, 3 Dec)

The front stages (shots, features, pre-labels, court fit, court-jump check)
were timed on Thursday afternoon by `scripts/run_video.py --to check_court_jumps`
into a scratch folder (`data/runs/rotterdam_front/`; it reproduced the frozen
run's 91 shot cuts exactly); the rest are the rows above.

- **Video:** 15.5 minutes (27,835 frames at 29.97 fps). **Live:** 25,652
  frames (92%) in the 50 candidate live shots go through the heavy stages;
  the events stages run on the 24,272 frames of the 46 shots with a court fit.
- **Total:** 6,938 s = **115.6 minutes**, so **7.5 minutes per minute of
  video**, or **4.0 fps** over the whole video's frames.
- **Shares:** pose (court filter, slots, RTMPose-m) 46.0%, player detection
  (RF-DETR + ByteTrack) 31.7%, WASB 10.7%, flights 3.7%, shot cuts 3.5%,
  court fit 3.1%, shot features 0.6%, court-jump check 0.6%, everything else
  (pre-labels, ball track, cameras, contacts, rallies) 0.2%. Not included:
  identities and scouting (seconds to a minute; the Kuwait run times them)
  and the demo build.

**The three changes that would speed it up most** (not made; estimates):
1. **Pose on the GPU, and only every second frame.** RTMPose-m runs on the CPU
   through ONNX Runtime at 8 fps and is 46% of the time. On MPS (or the
   CoreML execution provider) a 256x192 top-down model should run 3 to 5
   times faster; posing every other frame and interpolating the wrist and
   ankle points halves it again. Estimate: 3,189 s down to 300 to 500 s,
   saving about 45 minutes (total about 70 minutes, 6.5 fps).
2. **Batch the detector and drop to 2 detections a second for the slots.**
   RF-DETR Small runs at batch 1 (11.7 fps). Batching 8 frames on MPS
   typically doubles throughput; the 4-slot constraint makes a detection on
   every frame unnecessary between ByteTrack updates. Estimate: 2,202 s down
   to about 1,000 s, saving about 20 minutes.
3. **Skip frames that are not live play inside live shots** (the ball out of
   play between points, a still camera after the point) and run WASB on the
   rally spans only. The rally logs cover 18,919 of the 25,652 heavy frames
   (74%). Estimate: a quarter off every heavy stage, about 20 minutes, if the
   rally span can be found before the heavy stages (from the shot classifier
   and the ball alone).
Together these would bring the 15.5-minute video to roughly 30 minutes of
processing, about 2 minutes per minute of video.

**The measured check (session E, another match):** `scripts/run_video.py`
ran every stage on the Kuwait 2026 window (5,395 frames, 3.0 minutes; 3,767
live frames, 70%) in 1,513 s: 3.6 fps, 8.4 minutes per minute of video,
within 12% of the figure above. It ran while the Mac also rendered the demo,
so its detector (8.1 fps), pose (7.6) and WASB (25.9) were slower than on
Rotterdam (`data/runs/kuwait_2026/run_video.json`).
