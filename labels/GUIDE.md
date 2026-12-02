# Labelling guide

Short rules, so that every label means the same thing on every day. File
formats are in `SCHEMA.md`. When a rule does not settle a case, choose
`unclear` (or `unsure`) rather than guess, and move on.

## General

- **Contact frame.** The frame nearest the moment of contact. If the contact
  falls between two frames, take the earlier one.
- **Ball centre.** Click the centre of the ball. If motion blur smears it
  into a streak, click the centre of the streak. If it shows interlacing comb
  stripes with a faint copy nearby, click the centre of the brightest striped
  body and ignore the faint copy (LIMITATIONS.md, 2026-12-01).
- **Visible** means some part of the ball can be seen in this frame. Hidden
  behind a player, the net or a post, outside the frame, or impossible to
  tell from the background is **not visible**. If you cannot decide, it is
  **unsure** (ball tool) or **unclear** (rally tool).
- **Never look at a model's output while labelling.** The labels judge the
  models, so they must not lean on them.
- The split (dev or eval) comes from the frame number. You never choose it.

## Shots (`scripts/label_shots.py`)

| Key | Class | Use for |
| --- | --- | --- |
| `l` | `live` | the main wide broadcast camera during play, at normal speed |
| `r` | `replay` | any slow-motion or repeated footage, including wide replays |
| `c` | `closeup` | any other camera at normal speed: player close-ups, reverse angles, bench |
| `g` | `graphic` | full-screen graphics, score tables, sponsor cards, wipes |
| `o` | `other` | crowd, venue, anything else |

- A shot that mixes classes gets the class of most of its frames.
- `x` adds one missed cut: the shot contains a real camera change the
  detector did not find. Press it once per missed cut.
- `m` marks a false cut: the cut at the start of this shot is not a real
  camera change (the shot continues the previous one).

## Ball (`scripts/label_ball.py`)

- One status per label frame: click the ball (visible), `n` (not visible) or
  `u` (unsure).
- `r` rejects the whole stretch when it is not live play (a replay, a
  close-up); a backup stretch takes its place.

## Rallies (`scripts/label_rally.py`)

- **Rally start** is the serve hit (`b`, or `v` to mark the serve and start
  in one go). If the shot begins after the serve, press `B` on the first live
  frame instead: that sets `starts_mid_rally`.
- **Rally end** is the contact that ends the point (the second bounce, the
  ball into the net, the first wall contact that loses the point...): label
  that contact, then press `e` on its frame. If the shot cuts away first,
  press `E` on the last frame before the cut: that sets `cut_before_end`.
- **Model overlays** (`tab`: ball candidates, players, court lines) and the
  nearest-player shortcut work on dev frames only. On eval frames they are
  off, because the eval labels will score those same models.
- Label **every** contact between start and end, including ones you only
  hear or infer: if a contact certainly happened but the ball is hidden,
  add it without a click and its position stays empty.
- **Side** is the court half the contact is in, as seen on the court, not on
  the screen. Net contacts have no side.

### Surfaces

| Type | What the ball touched |
| --- | --- |
| `floor` | the court surface (artificial grass), inside or outside the lines |
| `glass` | a glass wall panel: the back walls and the glass parts of the side walls. The ball stays live. |
| `mesh` | the metal mesh (fence) of the side walls, or a post or frame of it. Under the brief, the ball is dead. |
| `net` | the net or its band, including a net cord |
| `racket` | a player's racket (a hit) |
| `player` | a player's body or clothing |
| `other` | anything else: the ceiling, a camera, the umpire's chair, outside the court |

- **In or out** (floor contacts only): `in` if the ball lands inside the
  10 m × 20 m court, `out` if outside, `unclear` if you cannot see the line.
  For the serve, whether it lands in the service box is the separate
  `lands_in_box` check.

### The serve (four checks)

Mark the serve on the serve hit, then answer each check with `y`, `n` or `u`:

1. **below_waist:** the ball is struck at or below the server's waist.
2. **bounce_behind_line:** the server lets the ball bounce once on the floor,
   behind the service line, before striking it.
3. **server_behind_line:** at the hit, the server's feet are behind the
   service line (neither foot on or over it).
4. **lands_in_box:** the serve's first bounce is inside the receiver's
   service box, diagonally across from the server (the lines count as in).

A serve that clips the net and lands in the box is a let: label what you see
(a `net` contact, then the `floor` bounce) and answer the checks as usual.

### How the point ended

Who won (`n` near, `f` far, `u` unclear), then why:

| Key | `end_reason` | What happened |
| --- | --- | --- |
| `1` | `double_bounce` | the ball bounced twice on one side |
| `2` | `wall_first` | after a hit, the first contact on the other side was not the floor |
| `3` | `net` | into the net, stayed on the hitter's side |
| `4` | `mesh_dead` | after a legal bounce, the ball touched the metal mesh |
| `5` | `out_of_court` | after a legal bounce, the ball left the court and was not returned |
| `6` | `player_hit` | the ball hit a player's body |
| `7` | `double_fault` | the server's second fault |
| `8` | `other` | anything else |
| `u` | `unclear` | cannot tell |

## Court points (`scripts/label_court.py`)

- Click where the line or wall edge meets the floor, at the landmark named
  on screen. For a painted line, click the middle of the line's width.
- Skip (`s`) a landmark you cannot see; never guess where an occluded
  landmark is.
