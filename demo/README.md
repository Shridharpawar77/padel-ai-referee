# Demo page

A static page: pick a clip, watch it with the overlay (ball trail, player
boxes with slots, a court minimap), click any call in the event table to jump
to its evidence frame, and read the scouting panel with its trust flags.
Plain HTML, CSS and JavaScript: no build step, no CDN, no framework.

## Run it locally

```
python demo/tools/make_sample.py        # writes demo/data/sample/*.json (synthetic)
ffmpeg -f lavfi -i "testsrc=size=1920x1080:rate=30000/1001" -t 5 -pix_fmt yuv420p demo/media/sample.mp4
python -m http.server 8000 --directory demo
```

Then open http://localhost:8000. Opening `index.html` as a file does not
work: browsers block `fetch` from `file://`.

## Data

`data/clips.json` lists the clips:

| Field | Meaning |
| --- | --- |
| `id` | folder under `data/` with this clip's three JSON files |
| `video` | path under `demo/` (`media/` is gitignored: video is never committed) |
| `fps` | the clip's frame rate (29.97 for the Rotterdam source) |
| `width`, `height` | pixel size the overlay coordinates are in (1920 x 1080) |
| `first_source_frame` | source frame of the clip's first frame |
| `synthetic` | true shows a banner: nothing on this clip is model output |

Per clip, in `data/<id>/`. All frame numbers are **source** frames of the
original video; the page converts with `first_source_frame`.

- `events.json`: `{rallies: [RallyLog...]}` in the event-log format of
  `src/padel/io/event_log.py` (example: `docs/examples/event_log_example.json`).
- `overlay.json`: `{fps, frames: [{frame, ball: [x, y] or null,
  players: [{slot, box: [x1, y1, x2, y2], court_m: [x, y]}]}]}`, pixels at 1920 x 1080.
- `scouting.json`: the output of `padel.scouting.report.scouting_report`.

## Frame sync

The overlay is redrawn on every presented video frame with
`requestVideoFrameCallback`; the frame is `round(mediaTime * fps)` because
`mediaTime` is the frame's own timestamp. The fallback (and the `seeked`
event) uses `floor(currentTime * fps)`, because `currentTime` can be anywhere
inside a frame. Seeks aim at the middle of the frame.

## Status

- The sample clip is synthetic: a test pattern, with a made-up rally run
  through the real rules engine and scouting code.
- Not yet checked in a browser (written overnight without one). Check in
  Chrome and Safari: the overlay lines up with the video, row clicks seek,
  and the frame readout matches the frame shown.
- `demo/tools/export_clip.py` cuts a real clip (H.264, yuv420p, faststart,
  1280 px wide: a minute is about 9 MB, under Cloudflare Pages' 25 MiB file
  limit) and writes its overlay from session A's ball candidates and player
  tracks. Checked: the clip's first and last frames are the requested source
  frames. Run from the main folder, for example:
  `python demo/tools/export_clip.py --id shot012 --shot-id 12 --start 2365 --end 2485 --threshold 0.5`
  (use the threshold the bake-off picks).
- Still to do: fill each clip's `events.json` and `scouting.json` from the
  pipeline's rally logs once they exist (the exporter writes empty ones).
