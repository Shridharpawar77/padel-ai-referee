# Overnight report, session B (labelling tools, rules, scoring, demo)

Branch `overnight-b`, worktree `~/Computer_vision_test-B`. Started 2026-12-02 00:12 (UTC+4).
Main (session A) merged in twice tonight, last at `11c7a4d`; all tests pass together.

## Status

| # | Item | Status | Main outputs |
| --- | --- | --- | --- |
| 1 | Label formats and guide | done | `labels/SCHEMA.md`, `labels/GUIDE.md`, `src/padel/io/labels.py` |
| 2 | Ball scoring and bake-off report | done; run end to end on A's real candidate CSVs with throwaway labels | `scripts/eval_ball.py`, `scripts/bakeoff_report.py`, `src/padel/evaluation/ball.py` |
| 3 | `label_ball.py` | done; window loop not run (no screen tonight), drawing checked on real frames | `scripts/label_ball.py`, `src/padel/labelling/ball.py` |
| 4 | Shot labelling, boundary scoring, shot classifier | done; tool checked on A's real shots; classifier on synthetic features only | `scripts/label_shots.py`, `scripts/score_shots.py`, `scripts/train_shot_classifier.py` |
| 5 | `label_rally.py` | done; window loop not run, drawing checked on real frames with A's real court and ball overlays | `scripts/label_rally.py`, `src/padel/labelling/rally.py` |
| 6 | `label_court.py` | done; window loop not run, RANSAC fit and drawing checked on a real frame | `scripts/label_court.py`, `src/padel/labelling/court.py` |
| 7 | Rules engine | done | `src/padel/events/`, `configs/events.yaml` |
| 8 | Event log and eval scorer | done (synthetic data) | `src/padel/io/event_log.py`, `scripts/score_eval.py`, `docs/examples/event_log_example.json` |
| 9 | Scouting metrics | done (synthetic tracks) | `src/padel/scouting/`, `configs/scouting.yaml` |
| 10 | Demo page scaffold | done; files served and checked with `http.server`, JS not run in a browser | `demo/` |
| 11 | Report and finish | done | this file |

## Morning: what I do first

Run everything from the main folder after the merge. Every tool saves after
each change and resumes where it stopped, so it is safe to quit (`q`) at any time.

1. **Merge and check.**
   ```
   cd ~/Computer_vision_test
   git merge --no-edit overnight-b
   ~/.venvs/padel-cv/bin/python -m pytest -q
   ```
2. **Label the shots** (about 20 min for A's 91 shots). `l r c g o` set the
   class, `enter` accepts the pre-label, `x` adds a missed cut, `m` marks a
   false cut. Then score the cuts and train the live-play classifier:
   ```
   ~/.venvs/padel-cv/bin/python scripts/label_shots.py
   ~/.venvs/padel-cv/bin/python scripts/score_shots.py
   ~/.venvs/padel-cv/bin/python scripts/train_shot_classifier.py
   ```
3. **Click the 120 bake-off ball frames** (blind: no model output is shown).
   Click the ball, `n` not visible, `u` unsure, `r` rejects a stretch that is
   not live play.
   ```
   ~/.venvs/padel-cv/bin/python scripts/label_ball.py
   ```
4. **Run the bake-off report** and read the verdict at the bottom of
   `docs/results/ball_bakeoff.md`; the worst-frame crops are in `data/bakeoff/`.
   This overwrites the old, untracked `docs/results/ball_bakeoff.md` that an
   earlier session left in the main folder (A's decisions log describes it);
   move it aside first if you want to keep it.
   ```
   ~/.venvs/padel-cv/bin/python scripts/bakeoff_report.py --threshold 0.5
   ```
5. **Click court landmarks.** Reference clicks on A's 6 dev frames (A's
   fallback if its automatic fit failed somewhere), and eval clicks on A's 6
   eval frames (only to measure homography error). Both folders' file names
   were checked tonight: every frame parses and sits in the right split.
   ```
   ~/.venvs/padel-cv/bin/python scripts/label_court.py --purpose ref --ref-dir data/qa/court_ref_frames
   ~/.venvs/padel-cv/bin/python scripts/label_court.py --purpose eval --ref-dir data/qa/court_eval_frames
   ```
6. **Label rallies:** 20 eval and 10 dev.
   ```
   ~/.venvs/padel-cv/bin/python scripts/label_rally.py
   ```

Optional, to see real ball candidates on the demo page (not needed for labelling):
```
~/.venvs/padel-cv/bin/python demo/tools/export_clip.py --id shot012 --shot-id 12 --start 2365 --end 2485 --threshold 0.5
~/.venvs/padel-cv/bin/python -m http.server 8000 --directory demo     # then open http://localhost:8000
```
Tonight's export of that stretch had a WASB ball (score ≥ 0.5) on 61 of 120
frames; whether those are on the ball is what the bake-off labels will say.

If a window looks wrong on the Retina screen (too big, or clicks landing in
the wrong place), add `--display-width 960` (ball, rally and court tools). The
window code could not be run tonight; see "Untested" below.

## The tools and their keys

All three click tools share one window layout: the frame scaled to fit, a 4x
magnifier on the right that follows the mouse over the frame (move into it and
it stays put, so you can click inside it for sub-pixel precision), and status
lines at the bottom. Clicks are mapped back to 1080p exactly (tested against
`cv2.resize`). Every action also has a letter key, because arrow-key codes
differ between macOS and Linux.

**`label_shots.py`** shows the last frame of the previous shot beside the first
frame of this one (to judge the cut), then six frames spread over the shot,
with the pre-label, `p_live` and the class scores. Thumbnails are decoded on
demand (0.1 to 0.5 s per shot) and the next two shots are prefetched in the
background.
`l` live, `r` replay, `c` close-up or other camera, `g` graphic, `o` crowd or
other, `enter` accept the pre-label, `x` one more missed cut, `m` false cut
(toggle), `a`/`d` or arrows previous/next shot, `backspace` undo, `q` quit.
Flags pressed before the class wait and are saved with it.

**`label_ball.py`** labels the label frames of A's three main stretches.
Click = visible at that point, `n` not visible, `u` unsure, `a`/`d` or arrows
previous/next label frame, `,`/`.` one source frame back/forward for context
(labelling is off there), `r` reject the stretch (the next backup replaces
it), `backspace` undo, `q` quit. Your own previous label shows as a cyan ring.

**`label_rally.py`** steps through the live shots (your shot labels first,
pre-labels where you have not labelled), frame-accurately, through a ring
buffer of 90 decoded frames.
- Navigation: `a`/`d` ±1 frame, `s`/`w` ±10, `space` play/pause at half speed, `[`/`]` previous/next live shot.
- Rally: `b` start at the serve hit, `B` start of a rally already under way, `e` end at the point-ending contact, `E` end because the shot cuts away; then the winner (`n`, `f`, `u`) and the reason (`1` double bounce, `2` wall first, `3` net, `4` mesh dead, `5` out of court, `6` player hit, `7` double fault, `8` other, `u` unclear).
- Contacts: click the ball, then `1` floor (then `i`, `o`, `u`), `2` glass, `3` mesh, `4` net, `5` racket, `6` player (then the slot `q`, `w`, `e`, `r`, `u`, or `enter` for the nearest tracked player), `7` other. A contact key with no click stores a hidden contact with no position.
- Serve: click the ball, `v`, then the server's slot, then `y`/`n`/`u` for the four checks in GUIDE order.
- Editing: `x` deletes the contact nearest the current frame, `X` the rally here, `t` flips near/far on the nearest contact (not on racket or player contacts with a known slot: their side is the slot's), `backspace` undoes, `esc` cancels a half-entered action. Playback stops as soon as an action is half entered.
- An open rally only takes contacts (and its end) inside its own shot and before the next rally starts, so a rally can never cross a cut.
- View: `z` 2x zoom, `tab` cycles overlays (ball candidates, players, court lines), `h` help, `q` quit.
- Key clashes (`w`, `e`, `q`, `u`, `n`) are resolved by mode; the mode and its prompt are on screen.

**`label_court.py`** asks for each landmark of `configs/court.yaml` in turn,
with a court diagram highlighting the current one. Click to set, `s` skip (not
visible), `a`/`d` back to a skipped landmark, `[`/`]` previous/next frame,
`backspace` undo, `q` quit. From 4 points it fits H with RANSAC, draws the
projected lines and each click's reprojection error; outliers turn red. With
exactly 4 inliers it says the fit is exact (errors are 0 by construction).

**Scripts without a window:** `eval_ball.py LABELS PRED [--threshold] [--out]`,
`bakeoff_report.py`, `score_shots.py`, `train_shot_classifier.py`,
`score_eval.py --split eval [--write-md]`, and `demo/tools/make_sample.py`.

## Tests

174 tests in session B's 12 test files, all passing; 213 with session A's
(`--ignore=tests/test_wasb_windows.py` in this worktree only, because the WASB
submodule is not checked out here; it runs in the main folder).

| File | Tests | Covers |
| --- | --- | --- |
| `test_labels.py` | 22 | every label file: validation, split checks, side vs slot, atomic save |
| `test_eval_ball.py` | 15 | candidate CSVs, thresholds, sweep, best-threshold rule, Wilson CI, crops, both scripts |
| `test_labelling_common.py` | 30 | key codes (macOS/Linux/Windows), click mapping incl. a `cv2.resize` check, edge clamping, magnifier, zoom, frame cache |
| `test_label_ball_tool.py` | 11 | ball tool state: resume, undo, reject + backup, context frames, drawing |
| `test_shot_tools.py` | 13 | shot tool state, cut precision/recall, classifier on synthetic features |
| `test_label_rally_tool.py` | 20 | a whole rally by key presses, mode clashes, esc, straddle warning, resume, eval-overlay rule, the review's regressions |
| `test_overlays.py` | 2 | A-format files (padded names), nearest player, court lines from H |
| `test_label_court_tool.py` | 6 | H recovery, outlier flagging, session, frame names, drawing |
| `test_events.py` | 32 | in/out maths, calibration fits with known answers, rally rules incl. the brief's edge cases, serve, score |
| `test_event_log_and_eval.py` | 9 | log round trip and validation, Hungarian matching, F1 at zero, calls, ECE, end-to-end scorer |
| `test_scouting.py` | 11 | tracks, heatmap, zones, partner distance, movement, outcomes, trust |
| `test_demo_tools.py` | 3 | demo clip export (overlay, clip list) and the sample log's validity |

### Independent review

After the items were done, a separate reviewer read the code cold and
reproduced six bugs with throwaway tests. All six are fixed, each with a
regression test (commit `5a32539`):
1. **Rally tool, playback during a half-entered action:** playing on while
   the tool waited for in/out or a slot moved the frame, so the contact could
   land in another rally or crash the save. Playback now stops, and the
   contact goes to the rally of its own frame.
2. **Rally tool, open rally reaching too far:** an open rally took contacts
   from a later shot (across a cut) or past a later rally, and could be ended
   across a cut. It is now limited to its own shot and to before the next rally.
3. **Edge clicks:** a click on the magnifier's first pixel at the frame edge
   mapped to −0.4 px, which the validator refuses, so the save crashed. Clicks
   are clamped into the frame.
4. **Eval F1:** a surface with zero precision and recall showed F1 "n/a"
   instead of 0, hiding a total failure.
5. **`t` could contradict a player slot;** now refused, and the validator
   cross-checks side against slot.
6. **Split files:** a refused save could rewrite one split file and not the
   next. All three are now validated before any is written.

The reviewer found nothing wrong in the rules engine (Jacobian, service-box
diagonal, rally rules, serve directions, star point), the calibration maths,
the scorer's matching and ECE, or the scouting metrics, and no syntax or
runtime errors in `demo/app.js`.

The brief's edge cases each have a test: net-cord serve (let), ball off the
glass after the bounce (live, returned), ball into the mesh (dead under the
brief, live under FIP), double bounce at the back wall (glass between bounces
does not reset it).

## Untested (needs a window, a browser or real labels)

- **The three OpenCV window loops** (`run()` in `label_ball.py`,
  `label_rally.py`, `label_court.py`, and the loop in `label_shots.py`):
  mouse callbacks, `waitKeyEx` codes on this Mac, window size on Retina. All
  logic they call is tested, and each canvas was rendered to a PNG and looked
  at. First thing to check: does a click land where the cross is? If not,
  OpenCV is scaling the window and `--display-width` should be lowered.
- **The demo page in a browser.** Files are served correctly by
  `python -m http.server` (checked), but the JavaScript has not run: there is
  no node or browser tonight. Check overlay alignment, row-click seeking and
  the frame readout in Chrome and Safari.
- **Everything that needs your labels:** the bake-off verdict, cut
  precision/recall, the shot classifier and its threshold, calibration fits,
  and `score_eval.py` on real logs (the pipeline does not write rally logs yet).
- **Scouting on A's real tracks:** A's player files were still in progress
  (`players/raw/`), so the readers are tested on synthetic files in the
  contract format only.

## Decisions

Labels and tools:
- **Rally `end_frame` is exclusive,** like every other `end_frame` in the
  contract: `e` on the frame of the point-ending contact stores that frame + 1.
- **`missed_cuts` is a count, not a flag.** One shot can hide more than one
  missed cut; a boolean would overstate boundary recall.
- **Unfinished rallies are saved** with null end, winner and reason, so
  autosave never loses contacts. The scorer skips them and says how many.
- **A contact may have no pixel position** when it certainly happened but the
  ball is hidden. Dropping it would flatter bounce recall.
- **Contacts are labelled only inside `[start_frame, end_frame)`.** The
  pre-serve bounce comes before the serve hit; the `bounce_behind_line` check
  judges it.
- **`in_out` means inside the 10 × 20 m court;** the service box is its own
  check (`lands_in_box`). Note that in padel the walls enclose the court, so
  floor contacts are nearly always in; the interesting position call is the
  serve's box.
- **End reasons** are specific enough to credit winners and errors to the last
  hitter (`double_bounce`, `mesh_dead`, `out_of_court` = winner; `wall_first`,
  `net` = error; `double_fault` = the server's error).
- **Model overlays are off on eval frames** in `label_rally.py` (ball
  candidates, players, court lines, and the nearest-player shortcut). The eval
  labels score those models, so they must not lean on them. One constant to
  change if you disagree (`is_eval_frame` in `padel/labelling/rally.py`).
- **Contact sides come from the rally, not a model:** a racket or player contact
  takes its slot's side; anything else takes the side opposite the last hitter.
  `t` flips it. Model-free, so it is safe on eval frames.
- **The shot tool decodes its own thumbnails** instead of A's contact sheets,
  so it can show the frames either side of the cut, which is what the
  false-cut flag needs.
- **The ball tool reads frames straight from the source video** (A's
  frame-exact reader), not from cut clips, and keeps the old tool's labelling
  rules (blur streak, interlacing comb stripes).
- **Removed `src/padel/io/ball_labels.py`:** its format is replaced by
  `padel.io.labels`; no labels had been saved in it.
- **Straddling shots** (crossing a dev/eval block edge) are in neither split
  for the classifier, like straddling rallies.

Scoring:
- **Bake-off best threshold:** among sweep thresholds with under 10% false
  detections, the one with the most visible frames within 15 px (ties to the
  higher threshold); if none qualifies, the largest (within-15 share − false
  share). The report says the best-threshold rows are tuned on the same dev
  frames and therefore optimistic, and prints 95% Wilson intervals: with about
  100 visible frames, a share of 0.80 is uncertain by about ±8 points, so the
  report says when the interval straddles the bar.
- **A model folder missing a labelled shot is refused** in the bake-off rather
  than scored as blind on frames it never saw.
- **Contacts are scored only inside labelled rally spans** (±3 frames).
  Nobody labelled what happens between rallies, so predictions there are
  neither right nor wrong.
- **A predicted serve "let" counts as legal** against the labels, which have
  no let: a let is a serve that met all four checks.
- **Shot classifier threshold:** the lowest top-class probability at which
  out-of-fold dev live precision reaches 97%. A non-live shot let through
  produces confident false calls downstream; a live shot held back only loses
  a rally. Logistic regression C fixed at 1.0 (sklearn default): the dev set
  (50 shots) is too small to tune C as well.

Rules engine:
- **Abstain threshold 0.9,** from C_wrong = 1 and C_abstain = 0.1 (call only
  when confidence ≥ 1 − C_abstain / C_wrong). A wrong broadcast call costs far
  more trust than sending one to a human. The dev risk-coverage curve
  (`calibration.risk_coverage`) is there to revisit this.
- **Brief vs FIP, mesh:** the brief says a ball off the metal mesh is dead.
  Under FIP rules, a rally ball that bounces legally and then hits the mesh
  stays in play. We follow the brief (`rules.mesh_after_bounce_ends_point:
  true` in `configs/events.yaml`; the point goes to the hitter). For serves,
  the brief says nothing specific, so FIP applies: bounce in the box, then
  the mesh, is a fault (`serve_mesh_after_bounce_is_fault`).
- **Own glass is live, own mesh is dead (brief)** before the ball crosses; a
  same-side double hit loses the point.
- **Rally outcome confidence** is the product of the detection probabilities
  of the contacts the decision rests on (from the last hit to the deciding
  contact). A broken chain says nothing about the other side winning, so a low
  product abstains rather than flipping the winner.
- **Serve legality:** legal if all four checks say yes, a fault if any says a
  confident no (even if another check abstained), otherwise abstain. p(legal)
  is the product of the four p(yes).
- **Position uncertainty:** pixel σ (4 px, half a ball width, before
  calibration) is carried to metres through the Jacobian of H at the bounce,
  so far-side calls are about 3 to 4 times less certain than near-side ones on
  a broadcast view. One σ multiplier is fitted on dev by log loss.
- **Score:** default deuce rule `star_point` (Premier Padel from 2026: advantage
  at the first two deuces, a deciding point at the third). Check against the
  broadcast scorebug. The score machine is pure and fully tested, but a
  highlights package skips points, so the page shows each rally's outcome,
  never a running match score.

Scouting:
- **Three of the five groups:** positioning, movement, outcomes. Shot mix
  needs a shot-type classifier we have no labels for; pressure needs the
  running score, which highlights do not contain.
- **Identity is by slot.** A slot is one person within a shot, but teams change
  ends, so `near_left` in two shots can be two people. The report takes a
  `player_of(shot, slot)` function; until someone writes one (for example from
  which team is at the near end per shot, labelled by hand), every metric is
  flagged at best indicative with that reason.
- **Smoothing** is a 9-frame centred mean with odd-reflection padding at the
  ends. A shrinking window under-counted a steady 3 s run by 5.5% (caught by a
  test). Rates divide by elapsed time between first and last frame.
- **Forced vs unforced** is not computed and is always flagged unreliable.

Demo:
- **Hosting: Cloudflare Pages, direct upload.** Free, no build step, and it
  does not care that the repo is private (upload the `demo/` folder with
  `npx wrangler pages deploy demo` or drag and drop). Limits: 25 MiB per file
  and 20,000 files on the free plan
  ([limits](https://developers.cloudflare.com/pages/platform/limits)), so
  each clip must be cut under 25 MiB (60 s at 720p fits). Bandwidth on the free
  plan was not confirmed on Cloudflare's own pages tonight; check before
  sharing widely.
  - *Netlify* is now credit-based: the free plan has a hard 300 credits a month
    and bandwidth costs 20 credits per GB, so about 15 GB, after which the site
    stops ([docs](https://docs.netlify.com/manage/accounts-and-billing/billing/billing-for-credit-based-plans/how-credits-work/)).
    A video page shared with graders could hit that.
  - *Hugging Face static Space:* free and public, but forum reports put Space
    repos at about 1 GB, with videos in Git LFS, and the page sits inside HF's
    frame ([storage limits](https://huggingface.co/docs/hub/storage-limits)).
    A good backup.
  - *GitHub Pages* from a private repo needs a paid plan.
- **`demo/data/` is tracked** (small JSON) through a `!data/` line in
  `demo/.gitignore`, because the root `.gitignore` ignores every folder named
  `data/`. `demo/media/` (video) is ignored.

## Suggested additions to SOURCES.md (A owns it)

- **FIP Rules of Padel** (https://www.padelfip.com/wp-content/uploads/2025/12/FIP_Rules-of-Padel.pdf): the
  reference for the serve rules, the let and the mesh rule where the brief is
  silent. Read only; not redistributed.
- **scikit-learn** (BSD-3-Clause) and **SciPy** (BSD-3-Clause): already pinned
  by A; used by B for the shot classifier (logistic regression, stratified
  CV) and the Hungarian matching (`linear_sum_assignment`).
- **FFmpeg `testsrc`**: the demo's placeholder video is generated locally
  with FFmpeg (LGPL/GPL tool, used, not shipped); the clip is not committed.

## Suggested additions to LIMITATIONS.md (A owns it), dated 2026-12-02

Assumptions:
- **Serve waist check:** compares the ball's image height with the hip
  keypoints, assuming the ball and the hips are at a similar depth (struck
  beside the body) and the camera is not rolled. A ball struck well in front
  of the body would be misjudged. Stated in `src/padel/events/serve.py`.
- **Server's front foot:** the foot point is the ankle midpoint, so the front
  foot is taken as 0.15 m closer to the net (`foot_forward_margin_m`).
- **Independence:** P(inside) multiplies the x and y probabilities (ignores
  the perspective's correlation); rally-outcome confidence multiplies contact
  probabilities; p(legal) multiplies the four check probabilities. All three
  overstate certainty when errors are correlated. Calibration on dev is meant
  to catch this.
- **Scouting identity by slot** (see Decisions).
- **Brief vs FIP mesh rule** (see Decisions).

Data and measurement caveats:
- **Small shot set:** A found 91 shots: 50 dev, 34 eval and 7 that straddle a
  block edge (used for neither). The shot classifier trains on at most 50 shots
  and is scored on at most 34, so its threshold and per-class numbers will
  have wide intervals.
- **Pre-label anchoring:** `label_shots.py` shows the pre-label and accepts it
  on `enter`, which speeds labelling but can bias labels towards it. The
  `prelabel` field is saved with each label, so the acceptance rate can be
  reported.
- **Bake-off best-threshold numbers are tuned on the same dev labels** and are
  optimistic.
- **In/out is nearly always "in"** for rally bounces in padel (walls enclose
  the court), so in/out accuracy is driven by serves and by rare balls off the
  court; report the counts beside the accuracy.
- **Highlights skip points:** no running score; outcome and scouting counts
  cover the points shown, not the match.
- **Environment:** on this Mac, NumPy with Apple Accelerate raises spurious
  "divide by zero / overflow in matmul" warnings for finite inputs (a plain
  random 40 × 513 matmul does it). Results are finite and correct; the
  warnings appear when sklearn trains the shot classifier.

## Notes for session A

- Your per-shot files are zero-padded (`shot_002.csv`); the contract says
  `shot_<id>`. B's readers accept both now.
- `src/padel/ball/scoring.py`'s docstring still points at the removed
  `padel.io.ball_labels`; the label format is now in `padel.io.labels`.
- `src/padel/io/ball_predictions.py` (old `Frame,Visibility,X,Y` reader) is no
  longer used by B.
- Your homography for shot 12, drawn through B's overlay, lands on the painted
  lines: the image-to-court convention matches on both sides.
