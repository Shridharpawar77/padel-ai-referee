# Padel CV: model picks for ball and player tracking

1 Dec 2026 · Shridhar

## Updates since the first version

- **1 Dec: no YOLO or Ultralytics.** The player detector is RF-DETR, and the tracker is ByteTrack from `supervision` (MIT) instead of BoT-SORT.
- **1 Dec: PadelTracker100 can't be used for training for now.** Its frames come from edited videos the authors never published, and the YouTube sources are now private. Most of its ball labels came from a detector, so they aren't ground truth either. See `docs/data_audit_padeltracker100.md`.
- **1 Dec: the ball model is now picked by a zero-shot bake-off** on our own dev labels: WASB with tennis weights against TrackNetV3. We fine-tune only if neither is good enough, and then on our own labelled dev frames.

## Recommendation at a glance

For the ball, use a TrackNet-family heatmap tracker, picked by the bake-off. For player movement, use RF-DETR with ByteTrack, a 4-player court constraint and RTMPose. Every pick has public weights and an open licence.

| Component | Pick | Backup | Licence | Why |
| --- | --- | --- | --- | --- |
| Ball tracking | Winner of the bake-off: WASB (tennis weights) or TrackNetV3 + InpaintNet | Fine-tune the winner on our own dev frames | MIT (both) | Temporal heatmap models beat single-frame detectors on small, blurred balls |
| Player detection | RF-DETR Small | RF-DETR Medium | Apache-2.0 | 53.0 COCO AP at 3.5 ms on a T4; players are large objects |
| Player tracking | ByteTrack (`supervision`) plus a 4-player court constraint | Deep-EIoU | MIT | Padel has exactly 4 players on known sides, which fixes most ID switches cheaply |
| Pose | RTMPose-m, run on the 4 player boxes | — | Apache-2.0 (code) | Ankles give the foot point for the homography; hips give the waist-height proxy for serves |
| Shot boundaries | TransNetV2 | PySceneDetect; PERSIST if graphics cause false cuts | MIT | Must run before any tracker, because cuts break every tracker |

## Ball tracking

The papers below test on tennis, badminton and table tennis, not padel, so their numbers are a guide and not a promise. Our smoke test showed TrackNetV3's badminton weights do not transfer to padel as they are.

| Model | Code and weights | Best evidence | Verdict |
| --- | --- | --- | --- |
| [TrackNetV3](https://github.com/qaz812345/TrackNetV3) | Training code and badminton weights | In the [RacketVision](https://arxiv.org/pdf/2511.17045) broadcast benchmark, TrackNetV3 with a background median and 4 frames was best: about 2 px mean error on 1080p tennis | Bake-off candidate |
| [WASB](https://github.com/nttcom/WASB-SBDT) | Eval code plus weights for tennis, badminton, volleyball, soccer and basketball; training script still "TBA" | Tennis F1 94.0 vs 89.4 for TrackNetV2 and 92.1 for MonoTrack ([paper](https://arxiv.org/pdf/2311.05237)) | Bake-off candidate (tennis weights) |
| [TOTNet](https://github.com/AugustRushG/TOTNet) | Training code (MIT); pretrained weights unclear | On partly occluded tennis, 63.4 px error vs 105.7 px for WASB ([paper](https://arxiv.org/html/2508.09650v1)) | Stretch, if occlusion is the main failure |
| [TrackNetV5](https://arxiv.org/html/2512.02789v2) | No code found | Tennis F1 0.986 vs 0.958 for V4 | Skip for now |
| [TrackNetV4](https://arxiv.org/abs/2409.14543v1) | Code "coming soon" | No metric table on the project page | Skip |
| [BlurBall](https://arxiv.org/html/2509.18387v2) | No code found | Table tennis F1 96.5 vs 96.0 for WASB | Borrow one idea: label the centre of the blur streak |

**Why not a single-frame detector (YOLO or RF-DETR) for the ball:** one frame holds too little signal for a ball a few pixels wide and blurred. RF-DETR Small resizes to 512×512, so an 8 px ball in a 1080p frame becomes about 2 px, a fraction of one backbone patch. Heatmap trackers see 3 or more frames at once, so the moving ball stands out. In RacketVision's broadcast tennis results, single-frame YOLO11 scored roughly 58 mAP against roughly 82 for TrackNetV3.

### Padel data

- [PadelTracker100](https://zenodo.org/records/17020011) (CC BY 4.0): about 100,000 frames from two 2022 World Padel Tour finals. It is not usable for now; see the updates above.
- The [Decorte et al. dataset](https://openaccess.thecvf.com/content/CVPR2024W/CVsports/papers/Decorte_Multi-Modal_Hit_Detection_and_Positional_Analysis_in_Padel_Competitions_CVPRW_2024_paper.pdf) has 5 h 28 min of padel with 2,377 labelled hits. Their audio-only hit detector reached 92% F1, so audio is worth adding later as a second signal for hits.
- A [University of Bologna thesis](https://amslaurea.unibo.it/id/eprint/29968/1/thesis.pdf) trained TrackNetV2 on 9,947 padel frames and reached a 93.0% detection rate, so this model family does transfer to padel when trained on padel.

### Recipe

1. Run the tracker only inside live-play shots. For TrackNetV3, compute the background median per shot, never across a cut.
2. Fill short gaps with InpaintNet or a Kalman filter, and drop isolated detections that break the trajectory.
3. Find bounce candidates where the ball's vertical image velocity flips sign, then confirm them with a small classifier on trajectory windows. Add audio onsets later as a second signal.
4. Keep the eval rallies out of training and tuning. The brief scores bounce detection on "frames you did not tune against".

## Player movement tracking

**Detection.** [RF-DETR](https://arxiv.org/html/2511.09554v2) Small, person class, pretrained on COCO. If tracking breaks, fine-tune the detector on padel boxes first: in a [2025 American-football tracking study](https://arxiv.org/pdf/2511.09455v1), detector fine-tuning gave most of the gain.

**Tracking.** On SportsMOT, Deep-EIoU scores 77.2 HOTA against 64.1 for ByteTrack, and adding SAM 3 mask propagation reaches 87.2 ([source](https://arxiv.org/pdf/2606.13033)). Those scores come from crowded team sports. With four players, the court constraint matters more:

1. Map each player's foot point to court metres with the homography. Use the midpoint of the ankle keypoints, or the box's bottom centre if pose fails.
2. Keep only people inside the court plus about 1 m. This drops umpires, ball kids, crowd and camera crew.
3. Give each player a fixed slot: near or far side of the net, then left or right.
4. Let the tracker keep IDs within a shot. After a cut, re-link to the four slots by side and position, not appearance, because partners often wear the same kit.

**Pose.** RTMPose-m, run on the four player boxes, gives 17 body keypoints. Ankles give a steadier foot point than the box bottom, hips give the waist-height proxy for serves, and wrists help with shot types later. The rtmlib package runs it through ONNX.

**Movement metrics.** Smooth the court-plane tracks before computing distance or sprints. Far-side players cover far fewer pixels per metre, so mark their speed and sprint counts as lower confidence.

**Measuring it.** Score player tracking with HOTA and IDF1 (TrackEval) on a few labelled rallies, and ball tracking with F1 at a pixel threshold. State FPS with the hardware named.

## Padel prior work worth reading

| Project | What's useful | Caveat |
| --- | --- | --- |
| [lmrt0572/padel-analysis](https://github.com/lmrt0572/padel-analysis/releases/tag/v1.0.0) | Broadcast pipeline: rally cutting at splices, contact detection with surface (floor or glass), scoreboard reading. Reports 82 to 83% correct surface on unseen minutes | Closest to the brief; only release notes read; licence unchecked |
| [HASHU7/padel](https://github.com/HASHU7/padel) | Broadcast WPT footage: fine-tuned ball detector, top-5 ball candidates linked over time, court preset with 1.2 cm stated error | No code licence, so ideas only. Numbers unverified |
| [Joao-M-Silva/padel_analytics](https://github.com/Joao-M-Silva/padel_analytics) | A 12-point court-click tool for the homography, and pose-based shot classification | Fixed camera, no accuracy numbers |
| [Decorte et al., CVPRW 2024](https://openaccess.thecvf.com/content/CVPR2024W/CVsports/papers/Decorte_Multi-Modal_Hit_Detection_and_Positional_Analysis_in_Padel_Competitions_CVPRW_2024_paper.pdf) | Audio hit detection at 92% F1; hits matched to the right player 83.7% of the time | No code link |

## Not using now, and why

- **YOLO and Ultralytics:** ruled out for this project; single-frame detectors are also the wrong tool for the ball.
- **TrackNetV4 and V5:** strong tennis numbers, but no public code yet.
- **TOTNet as the main ball tracker:** slower, and its weights are unclear.
- **[SAM 3](https://ai.meta.com/blog/segment-anything-model-3) in the main loop:** it detects and tracks from a text prompt, but is near real time for only about five objects at once. It is better used to speed up labelling, or to segment glass from mesh for the surface stretch goal.
- **Appearance-based re-identification for players:** weak for partners in matching kit, so court position does that job.
- **[PERSIST](https://arxiv.org/pdf/2608.29287) for shot cuts:** about as accurate as TransNetV2, with fewer false cuts on flashes and overlays. Switch only if score graphics trigger false cuts.

## Sources

- **Ball tracking:** [TrackNetV3](https://github.com/qaz812345/TrackNetV3) · [WASB repo](https://github.com/nttcom/WASB-SBDT) and [paper](https://arxiv.org/pdf/2311.05237) · [TOTNet](https://github.com/AugustRushG/TOTNet) and [paper](https://arxiv.org/html/2508.09650v1) · [RacketVision](https://arxiv.org/pdf/2511.17045) · [TrackNetV4](https://arxiv.org/abs/2409.14543v1) · [TrackNetV5](https://arxiv.org/html/2512.02789v2) · [BlurBall](https://arxiv.org/html/2509.18387v2)
- **Padel data and prior work:** [PadelTracker100](https://zenodo.org/records/17020011) · [Decorte et al., CVPRW 2024](https://openaccess.thecvf.com/content/CVPR2024W/CVsports/papers/Decorte_Multi-Modal_Hit_Detection_and_Positional_Analysis_in_Padel_Competitions_CVPRW_2024_paper.pdf) · [Bologna thesis](https://amslaurea.unibo.it/id/eprint/29968/1/thesis.pdf) · [lmrt0572/padel-analysis](https://github.com/lmrt0572/padel-analysis/releases/tag/v1.0.0) · [HASHU7/padel](https://github.com/HASHU7/padel) · [Joao-M-Silva/padel_analytics](https://github.com/Joao-M-Silva/padel_analytics)
- **Players and shots:** [RF-DETR](https://arxiv.org/html/2511.09554v2) · [SportsMOT results](https://arxiv.org/pdf/2606.13033) · [American-football tracking study](https://arxiv.org/pdf/2511.09455v1) · [SAM 3](https://ai.meta.com/blog/segment-anything-model-3) · [PERSIST](https://arxiv.org/pdf/2608.29287)
