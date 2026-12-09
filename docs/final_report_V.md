# Session V: the hosted app's video does not play

9 Dec 2026, 10:32 to about 10:45 (time box 25 minutes). Fixed in code; **the fix is not live until you deploy it**.

## The cause

On Modal, a run's video answered **HTTP 500** before sending any bytes. Every other file of the same run loaded,
so the cards drew and the video panel stayed black.

- `scripts/app.py` checks a run's file with `inside()` (from the review server). It returns the **resolved** path.
- On Modal, a video under `media/` then goes to `deploy/modal_app.copy_to_container`. That function did
  `path.relative_to("/runs")` against the mount path **as written**. If `/runs` resolves somewhere else (a link to
  the Volume's real folder), this raises `ValueError`. The handler thread dies and Modal's proxy answers
  "Server disconnected". The test that existed passed an unresolved path, so it never saw this.
- The local app was not affected: there `local_copy` hands the path back unchanged.

I did not see Modal's own traceback (no `modal` command in this session). The cause is inferred from the evidence
below, and the same failure was reproduced locally with a runs folder reached through a link.

## Evidence (curl, GET only, 06:32 to 06:37 UTC)

Run `c91a51b7bb7fb346` (the upload; it had not expired):

| Request | Status | Headers | Time |
|---|---|---|---|
| `/run/c91a51b7bb7fb346/` | 200 | text/html, 26,183 B | 0.93 s |
| `/run/c91a51b7bb7fb346/data/clips.json` | 200 | video: `media/upload_shot_000.mp4` | – |
| `/run/c91a51b7bb7fb346/media/upload_shot_000.mp4`, `Range: bytes=0-1023` | **500** | content-length 91, body `modal-http: internal error: status Failure: ServerDisconnectedError('Server disconnected')`; no Accept-Ranges, no Content-Range | 0.70 s |

Sample `shot_020` (served from the image, not through the copy):

| Request | Status | Headers | Time |
|---|---|---|---|
| `/samples/shot_020/media/shot_020.mp4`, `Range: bytes=0-1023` | 206 | video/mp4, Content-Length 1024, Content-Range `bytes 0-1023/11512486`, Accept-Ranges bytes; first bytes `....ftypisom`, moov in the first KB | 0.76 s |
| same, no Range | 200 | video/mp4, Content-Length 11,512,486, Accept-Ranges bytes | 19.1 s |
| same, `Range: bytes=0-` (what Chrome sends) | 206 | Content-Range `bytes 0-11512485/11512486` | 21.0 s |
| same, `Range: bytes=4600000-5648575` | 206 | 1 MiB, first byte after 0.84 s | 2.5 s |

Local server on port 8010, hosted mode, with a copy of run `b8ac3238ec932411` in `/tmp/v_runs_real`, reached
through the link `/tmp/v_runs_link`:

- Plain hosted mode (`local_copy` unchanged): 206 with `Content-Range bytes 0-1023/7254046`, then 200 with
  7,254,046 B. The video is fine locally.
- With Modal's `copy_to_container` from HEAD wired in: `curl: (52) Empty reply from server`. The server log shows
  `ValueError: '/private/tmp/v_runs_real/b8ac…/demo/media/upload_shot_001.mp4' is not in the subpath of
  '/tmp/v_runs_link'`. This is the same failure as on Modal.
- With the fix: 206 with `Content-Range bytes 0-1023/7254046`, starting `ftyp`; then 200 with 7,254,046 B; the
  copy is in the cache folder.

## The fix

`deploy/modal_app.py`, `copy_to_container`: resolve both sides before comparing,
`path.resolve().relative_to(Path(RUNS).resolve())`, with a comment saying why. Nothing else changed, and
`scripts/app.py` is untouched. The overlay-video download links use the same route, so they are fixed too.

## Tests

- New: `tests/test_modal_app.py::test_a_video_reached_through_a_linked_mount_is_copied_too`. The runs folder is a
  link, and the path is passed resolved, as `inside()` returns it. It failed before the fix with the `ValueError`
  above and passes after.
- `tests/test_app.py`, `tests/test_app_rules.py`, `tests/test_modal_app.py`: 99 passed.
- `tests/test_go_live.py`: 10 passed (9 old, 1 new).
- Fingerprint: 865 files, 0 changed or missing, 0 new.

## Commits

- `c002036`: Hosted app: serve run videos on Modal (the fix and its test).
- `48db344`: go_live: wait through a status without a state. **I changed your edit by one word.** As written,
  `status.get("state", "waiting") not in ("queued", "running")` is true for "waiting", so a status with no state
  ended the follow at once instead of waiting. I added `"waiting"` to the tuple and added a test: a `{}` status,
  then "queued", then "done" returns "done".
- This report, in the next commit.

## The samples' go_live failure: a separate issue, not fixed

go_live's sample check said `['video']`. That means every panel drew, including a lit video frame, but the video's
`readyState` was still below 2 after the probe's seek to 40%. The sample's bytes are served correctly: 206, ranges,
`ftyp` and moov at the front. From this Mac, Modal delivered 3.3 to 4.8 Mbit/s, and shot_020 is 2.5 Mbit/s
(11.5 MB, 1,118 frames). So the likely cause is buffering after the seek, not a fault in how the video is served.
Next to try, if it matters: a longer wait in the probe after the seek, or serving the samples' media from the
Cloudflare copy.

## Your next steps

1. Deploy: `cd ~/Computer_vision_test && ~/.venvs/modal/bin/modal deploy deploy/modal_app.py`
2. Open https://shridharpawar77--padel-ai-referee-web.us-east.modal.run, open the sample shot_020 and press Play.
3. Open `/run/c91a51b7bb7fb346/` (it expires 24 h after it ran, so tomorrow morning) and press Play. The first
   request copies the video to the web container's disk, so it may take a few seconds.
4. If a run's video still answers 500, the traceback is in the web function's logs in Modal's dashboard.
