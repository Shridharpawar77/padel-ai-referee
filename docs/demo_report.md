# Demo report, session D (demo video and live page)

Wednesday 2 Dec 2026, from 12:05 (UTC+4). Branch `demo-d`, worktree
`~/Computer_vision_test-D`. Plan: `~/padel-overnight/overnight-D.md`.

The demo shows what the pipeline outputs. **It makes no accuracy claims.**
Every call is "abstained" until Thursday's calibration; the page and the
video show each call's leaning (its `p`), marked uncalibrated.

## Status

| # | Item | Status | Main outputs |
| --- | --- | --- | --- |
| 1 | Choose the demo clips | done | `demo/data/clips.json`, `src/padel/viz/clips.py` |
| 2 | Clips and overlay data | done (first version, from C2's outputs) | `scripts/build_demo.py`, `src/padel/viz/{media,overlay_data,events_data,inputs}.py`, `demo/data/shot_*/`, `demo/media/shot_*.mp4` (not committed) |
| 3 | The live page on real data | not started | |
| 4 | The demo video | not started | |
| 5 | Refresh when C3 finishes | not started | |
| 6 | Report and finish | not started | |

## 1. The demo clips

**Rule** (`src/padel/viz/clips.py`, also in `demo/data/clips.json` meta):
dev live shots (pre-label live, or `p_live` ≥ 0.3, session A's rule), with a
court fit whose visual verdict in `data/derived/court/summary.csv` starts
with "ok", at least 6 s long, not straddling a dev/eval block edge. The 3
longest are the clips; the next 3 are spares. The rule reads only the shot
list, the pre-labels and the court verdicts: never the ball track, the
contacts or the calls.

22 shots pass the rule.

| Role | Shot | Source frames (end exclusive) | Length |
| --- | --- | --- | --- |
| Rally 1 | 32 | 9159–10012 | 28.5 s |
| Rally 2 | 80 | 24402–25085 | 22.8 s |
| Rally 3 | 30 | 8491–9130 | 21.3 s |
| spare | 2 | 453–1037 | 19.5 s |
| spare | 75 | 22840–23417 | 19.3 s |
| spare | 72 | 21790–22312 | 17.4 s |

Note: shots 30, 32 and 80 are also the dev shots C2 looked at by eye while
building the contact rules (docs/day2_report.md). The rule picked them by
length alone, but the reader should know the contact rules were adjusted
while watching these very shots, so they may look better here than on an
unseen shot.

## 2. Clips and overlay data

`scripts/build_demo.py --data ~/Computer_vision_test/data` cuts each clip
and writes its three JSON files. It reads the data folder and never writes
there.

**Cut check** (in `demo/data/clips.json`, `media_check` per clip): ffprobe
gives `r_frame_rate` 30000/1001, start time 0.0, and the expected frame
count (853, 683 and 639). The mean absolute pixel difference between the
clip's first frame and the source frames around the shot's start, scaled
to 720p, is lowest at offset 0:

| Clip | −2 | −1 | **0** | +1 | +2 | Size |
| --- | --- | --- | --- | --- | --- | --- |
| shot 032 | 59.2 | 59.0 | **2.0** | 2.3 | 2.5 | 8.4 MB |
| shot 080 | 14.0 | 14.0 | **2.3** | 2.4 | 2.6 | 7.3 MB |
| shot 030 | 34.3 | 18.8 | **3.2** | 12.2 | 12.5 | 6.7 MB |

(−1 and −2 are across the cut, in the previous shot; 0 and +1 are close
because neighbouring frames of a slow scene look alike.)

**A bug found and fixed while cutting:** the first cut of shot 30 started on
the right frame but with a timestamp of 0.033 s. ffmpeg kept the seek's
leftover fraction of a frame. The page computes the frame as
round(mediaTime × fps), so every overlay on that clip would have been one
frame late. The cutter now rewrites timestamps to exactly k / fps
(`setpts=N/(30000/1001)/TB`, `-fps_mode passthrough`, so nothing is
duplicated or dropped), and the check refuses a clip whose start time is
not 0.

**Formats** (frames count from the clip's first frame; pixels are source
1920×1080 pixels):
- `overlay.json`: `source_start_frame`, `court` (the floor lines of
  configs/court.yaml through the inverse of every ok court sample, every
  10 frames), `walls` (net top and every glass and mesh panel outline
  through C2's camera at every trusted sample), `ball` (`[frame, x, y,
  kind]`, kind detected / interpolated / flight / raw), `players` (name,
  slot, box, foot point in metres; no keypoints), `flights` and `landings`
  (C3, with `--with-c3`).
- `events.json`: `status` (ready or pending), the rally logs as they are
  (source frames, validated with `padel.io.event_log`), and `rows`: one per
  event with the clip frame, the video badge text, each call's text and
  leaning, and the minimap class of floor contacts.
- `scouting.json`: C2's match-wide `scouting.json` with its trust flags,
  plus a `scope` line, or `status: pending`.

## Decisions

- **Clip rule as above.** Length is the only ranking key: it favours whole
  exchanges, and cannot be tuned to flatter the output. Ties go to the
  earlier shot.
