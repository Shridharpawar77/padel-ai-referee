# PadelTracker100 data audit

Audit of PadelTracker100 v2 (Zenodo record 17020011) before using it to
fine-tune the ball tracker. Started 2026-12-01.

Evidence comes from four places:

- the record's label files, `scripts.zip` and explore notebook, in
  `data/external/padeltracker100/` (fetched by `scripts/download_data.py`);
- `scripts/audit_padeltracker_frames.py`, which reproduces every number
  below from the label files alone, in about 6 s on a laptop CPU;
- the paper: Bada-Nerín et al., "PadelTracker100: A dataset for intelligent
  player and ball tracking in padel sports", Data in Brief 65 (2026) 112546,
  https://doi.org/10.1016/j.dib.2026.112546;
- YouTube and the Wayback Machine, checked on 2026-12-01.

## 1. How frame indices map to video

### Answer

**The mapping to the public YouTube videos cannot be established exactly.**
`frame_000000.PNG` is the first frame of an edited video that the authors made
and did not publish. That video was spliced together from 77 (women's) and 95
(men's) segments of a roughly 3-hour broadcast, and converted from 25 fps to
30 fps. The start time of each segment in the broadcast is not published
anywhere, and both broadcasts are now private on YouTube.

Part A stops here until we decide where the frames come from (see "Options"
below).

### What is established

**Frame k is the k-th decoded frame (0-based) of the authors' edited export**,
not of the YouTube video. The explore notebook opens local files
`2022_BCN_FinalF_1.mp4` and `2022_BCN_FinalM_1.mp4`, decodes them from the
start and looks up labels by decode count (`annotate_video`, `frame_id`
starting at 0). Its saved output shows both are 1920x1080 at 30.0 fps,
45,934 frames (25:31.13) and 53,953 frames (29:58.43). The paper says the
files were split into frames by CVAT (Section 4.2) and calls them "two
full-length clipped videos" (Section 3.1).

**The exports are edits of much longer broadcasts.** The paper says the raw
videos run "approximately three hours" (Section 4.1). It says the authors
used Clipchamp to remove "non-relevant segments, such as audience shots or
alternate angles", keeping only the main camera (Section 4.2).

**Which YouTube video is which:**

| Match | YouTube ID | How we know | Status on 2026-12-01 |
|---|---|---|---|
| Women's final (`FinalF_1`) | `tCuZ6i-aVbY` | Wayback snapshot of 2024-02-04: title "Final 🚺 Estrella Damm Barcelona Master Final 2022 \| World Padel Tour", channel World Padel Tour, uploaded 2023-12-07, 10,843 s (3:00:43), formats up to 1080p at **25 fps** | Private |
| Men's final (`FinalM_1`) | `Mdq42o4jdg0` | By elimination: it is the only other URL in the record. Its only Wayback snapshot (2025-10-08) is already the "Private video" page, so its title is not confirmed. | Private |

yt-dlp reports "Private video" for both IDs, and YouTube's oEmbed endpoint
returns 403. The same yt-dlp setup still downloads our Rotterdam clip, so the
tooling works.

**Inside each export, indices are contiguous with one gap.** The women's image
list has every index from 0 to 45,933. The men's image list has 53,888 entries
for indices 0 to 53,952: indices 325 to 389 (65 frames, about 2 s) are absent
from both the ball and the pose files. The paper's Table 3 counts 53,953
frames, so those 65 frames exist in the video but carry no labels. The men's
homography file also lacks frame 0 and has extra copies of frame 53,952 (four
entries where every other frame has two). Its H is constant, so this does not
matter.

**The exports are spliced from segments.** Two independent signals, both from
the labels alone:

1. *Player jumps.* Players' foot points (box bottom-centre) move a median of
   about 2.6 px per frame (99th percentile about 8 px). At 76 frames in the
   women's export and 94 in the men's, the median player jumps over 40 px in
   one frame. That is not possible in 33 ms of play, so these are cuts. That
   gives 77 and 95 segments, with a median of 16 s (women's) and 15 s (men's).
   The 10th to 90th percentile is about 7 to 33 s, so roughly one rally per
   segment.
2. *Repeated frames.* In 15.4% (women's) and 13.2% (men's) of consecutive
   labelled pairs, the ball box does not move (under 0.1 px). These repeats are
   spaced exactly 6 frames apart (women's: 4,302 gaps of 6, then 621 of 12, 113
   of 18). That is the signature of 25 fps footage converted to 30 fps by
   showing one source frame in every five twice. The source being 25 fps
   matches the YouTube listing above.

The two signals agree. Within each segment found from player jumps, 96.2%
(women's) and 99.0% (men's) of the periodic repeats fall at the same position
in the 6-frame cycle. Across a whole export, only 21.6% and 28.9% do. So the
repeat pattern restarts at each splice, which is what happens when separately
cut clips are joined and the result is exported at 30 fps.

**One fixed camera.** Each match's homography file has a single distinct H
matrix for every frame, so all kept segments come from the same fixed main
camera.

### What is not established, and why it blocks item 4

- The start time of each of the 172 segments in its broadcast. Neither the
  record, the notebook, `scripts.zip` nor the paper gives them.
- Where the repeated frame falls in each segment's 6-frame cycle, before
  labels are matched. This is needed to reproduce frame k exactly from a
  25 fps source.

Even if the broadcasts were public again, downloading them would not give us
frame k. We would first have to find 172 offsets by image matching. There is
no single offset to apply.

`scripts.zip/extract_frames.py` refers to a `2022_BCN_FinalF_2.mp4` and skips
the first 10,199 frames "since we already had the first 10199 frames in the
previous container". No `_2` labels are in the record, and the published
indices start at 0, so this looks like a leftover example. It is not used as
evidence here.

### Options

1. **Ask the authors for the two edited exports**
   (`2022_BCN_FinalF_1.mp4`, `2022_BCN_FinalM_1.mp4`). The mapping is then
   exact by construction (frame k = decode index k). We would still check it by
   drawing the labelled player boxes on a few frames per segment. The record
   gives `PadelTracker100@gmail.com` as the contact. `prepare_ball_data.py`'s
   video-path fallback would take these files from Google Drive.
2. **Find another copy of the 3-hour broadcasts** and recover each segment's
   start by image matching, then verify it against the labels. That is a lot
   of work, the result is a reconstruction rather than a given, and a
   third-party re-upload needs its own licence entry in SOURCES.md.
3. **Train on other ball labels**, for example our own frames labelled into
   `labels/dev/`, and use PadelTracker100 only where its frames can be rebuilt.

### Caveats that apply whichever option we pick

- **One frame in six is a repeat.** A model that reads several consecutive
  frames sees a frozen ball every sixth frame in training. Our Rotterdam clip
  is native 29.97 fps with no repeats, so the motion pattern differs between
  training and use. The prepare step should either drop the repeats or keep
  them and say so.
- **Most ball labels are model output.** The paper says 3,000 frames were
  annotated by hand, a YOLOv8 detector was trained on them in iterations, and
  "the final model was subsequently applied to annotate the remaining frames"
  (Section 4.3.1). It does not say whether those frames were then reviewed.
  Validation scores against these labels therefore measure agreement with
  another detector, not with ground truth. Only our hand-labelled Rotterdam
  rallies give a true score. (We use the labels only, not the YOLO model, so
  the project's no-YOLO rule is not affected.)
