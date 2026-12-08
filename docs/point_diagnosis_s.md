# Why the point calls fail: the five clips and the labelled dev rallies (session S, before any change)

Session S, item 2, written before version 1.3 changed anything. Read only: the frozen logs (`results/rallies/`, with
version 1.1's calls as `results_v1_1/rallies/` has them), the Kuwait run's logs (`data/runs/kuwait_2026/`), the
contact stage's candidates (`data/derived/events/contacts/`, every candidate with its features, in the log or not),
the ball tracks and the labels. Made by `data/scratch_s/diagnose.py`, `ending_crops.py`, `frames_strip.py`,
`path_check.py`, `hit_side_check.py` and `net_line.py`; every crop is in `demo/qa/s/diagnosis/` (full-resolution
close-ups at -4, 0 and +4 frames around each contact, a ball-track plot per rally, and frame-by-frame strips of
Kuwait 0:27's end).

## The clips, by the titles the page shows

| Page title | Clip | What it is | Your verdict |
| --- | --- | --- | --- |
| Rotterdam 2026 · 0:37 | shot_020 | eval rally 20 | |
| Rotterdam 2026 · 0:35 | shot_018 | eval rally 18 | |
| Rotterdam 2026 · 0:25 | shot_067 | eval rally 67 | |
| Kuwait 2026 · 0:33 | kuwait_shot_003 | the other match (no labels; its 2-minute block is "dev") | Not sure |
| Kuwait 2026 · 0:27 | kuwait_shot_015 | the other match (no labels; straddles two blocks) | Far team (your "Kuwait 2026 · 0:26": the page says 0:27, 826 frames = 27.6 s; it is the only other Kuwait clip) |
| Rotterdam 2026 · 0:28 | shot_032 | dev rally 32 (no rally label) | Near team |
| Rotterdam 2026 · 0:22 | shot_080 | dev rally 80 (labelled: near won, double bounce) | Near team |
| Rotterdam 2026 · 0:21 | shot_030 | dev rally 30 (labelled: far won, double bounce) | Far team |

**None of your five clips is a held-out eval rally,** so version 1.3's eval figure carries only session P's note
(P looked at the 12 eval endings by eye). Two of them (0:22 and 0:21) are labelled dev rallies, so the tables below
cover 8 rallies: your five and dev 7, 34 and 50.

## Each rally, from the second-to-last logged hit to the shot's end

Every contact candidate in that span, in the rally log or not, and every labelled contact no candidate matches within
2 frames ("not a candidate"). Time is the clip's clock. "Read by" is how the type stage named the hitter: a wrist
within 0.35 of the player's box height, a far player's box within 0.5, or the flight fit's 3D point and the nearest
player. P(side) is version 1.1's: from the in/out call's court point and sigma. "By eye" is what the crops show;
"label" is the dev label within 2 frames.


### Rotterdam 0:28 (dev 32)

| Time | Frame | Contact | p | In the log | What the log says | By eye |
| --- | ---: | --- | ---: | --- | --- | --- |
| 0:21.5 | 9803 | racket | 0.54 | yes | far_right, far side; read by flight point, nearest wrist far_right 0.488 m | Far right player lobs (a real hit) |
| 0:22.3 | 9828 | mesh | 0.26 | yes | wall point (8.8, 20.0, 4.0) m, far side | The top of the lob, at the picture's top edge: no contact |
| 0:22.5 | 9832 | mesh | 0.37 | yes | wall point (8.9, 20.0, 3.8) m, far side | The same: no contact |
| 0:23.4 | 9859 | racket | 0.24 | yes | near_right, near side; read by wrist near_right at 0.311 box h | **No hit:** the ball falls past the near right player (racket held up) and lands behind her |
| 0:23.5 | 9862 | floor | 0.57 | yes | (7.2, 1.1) m, near side, P(side) 1.00 | Bounce on the near side behind her (right side) |
| 0:25.3 | 9918 | glass | 0.30 | yes | wall point (0.0, 18.6, 0.2) m, far side | The ball low by the far left wall beside a crouching far player: the near team's return (9875 to 9915) is not tracked; this is a far-side bounce or the side glass |

Version 1.1: ball fell on the hitter's own side (leans far, 0.13)

Your verdict: **near team** ("the ball bounces two times in the far team's area").

**Where it breaks:** (b) at 9859 the ball falling past the near right player is logged as her hit, so version 1.1
judges from it: the bounce behind her (9862) reads as "fell on the hitter's own side" and the call leans the wrong
way. (b) The top of the far team's lob, at the picture's top edge, is logged as the far back fence (9828, 9832).
(a) The deciding contacts were never tracked: the near team's return is in a track gap (9875 to 9915) and after the
first far bounce (9918, logged as the side glass) the track ends at 9930; the shot runs to 10011. **A clear clip
whose deciding contacts the ball track never had: to report, not to force.**

### Rotterdam 0:22 (dev 80)

| Time | Frame | Contact | p | In the log | What the log says | By eye |
| --- | ---: | --- | ---: | --- | --- | --- |
| 0:15.6 | 24869 | racket | 0.17 | yes | far_left, far side; read by box far_left at 0.46 box h (wrist far_left 0.579) | **No hit:** the ball, coming down from the far team's hit at 24848, passes the far left player |
| 0:16.0 | 24882 | (floor, not a candidate) | | no | | Bounce on the near side, in a track gap (24877 to 24897); the near team's lob after it is not tracked either; label: floor near |
| 0:17.2 | 24918 | other | 0.27 | yes | (first typed other; not read by the rules) | The lob high over the far court |
| 0:17.4 | 24923 | glass | 0.29 | yes | wall point (2.9, 20.0, 2.7) m, far side | The lob high over the far court (whether it touched the far back glass can't be seen) |
| 0:17.6 | 24930 | floor | 0.31 | yes | (5.7, 17.4) m, far side, P(side) 1.00 | **First bounce on the far side** (labelled); label: floor far |
| 0:18.0 | 24941 | racket | 0.30 | yes | far_right, far side; read by box far_right at 0.387 box h (wrist far_right 0.528) | **No hit:** the ball passes the crouching far right player (no labelled hit) |
| 0:19.6 | 24988 | floor | 0.43 | yes | (2.7, 14.2) m, far side, P(side) 1.00 | **Second bounce on the far side**, near the net (labelled at 24998) |
| 0:19.7 | 24991 | other | 0.42 | yes | (first typed floor; not read by the rules) | The same bounce |
| 0:19.9 | 24998 | net | 0.43 | yes |  | The same bounce at the net (labelled floor, far); label: floor far |
| 0:20.5 | 25017 | (floor, not a candidate) | | no | | A third far bounce at the far player's feet; the point is over; label: floor far |
| 0:21.2 | 25038 | other | 0.33 | yes | (first typed other; not read by the rules) | After the point: the far player knocks the ball over |
| 0:21.4 | 25042 | mesh | 0.17 | yes | wall point (0.0, 2.4, 2.9) m, near side | After the point |
| 0:21.6 | 25048 | net | 0.22 | yes |  | After the point |
| 0:21.7 | 25052 | floor | 0.48 | yes | (1.3, 8.6) m, near side, P(side) 1.00 | After the point (labelled floor, near); label: floor near |
| 0:21.9 | 25058 | other | 0.38 | yes | (first typed other; not read by the rules) | After the point |
| 0:22.0 | 25062 | glass | 0.30 | yes | wall point (0.0, 3.2, 2.0) m, near side | After the point |
| 0:22.4 | 25074 | other | 0.51 | yes | (first typed other; not read by the rules) | After the point (labelled floor, far); label: floor far |

Version 1.1: ball fell on the hitter's own side (leans near, 0.13)

Your verdict: **near team** ("the far team does not hit the ball before the second bounce on the far side").
Label: near won, double bounce.

**Where it breaks:** (b) two logged far "hits" are the ball passing a far player in the picture (24869, 24941; the
labels have no hit there). (a) The near team's bounce (24882) and lob are in a track gap (24877 to 24897). So version
1.1 judges from the phantom hit at 24941 and reads the second far bounce (24988) as "fell on the hitter's own side":
the right team for the wrong reason. The deciding contacts are logged: the far bounces at 24930 and 24988 (the label
puts the second at 24998, logged there as the net). (g) The right team, at 0.13 only. Everything from 25017 on is
play after the point.

### Rotterdam 0:21 (dev 30)

| Time | Frame | Contact | p | In the log | What the log says | By eye |
| --- | ---: | --- | ---: | --- | --- | --- |
| 0:13.4 | 8894 | racket | 0.51 | yes | near_left, near side; read by flight point, nearest wrist near_left 0.516 m | Near left player hits (labelled; the right player); label: racket near |
| 0:13.5 | 8895 | floor | 0.34 | yes | (5.0, 8.7) m, near side, P(side) 1.00 | **No bounce:** the same hit, the ball at her racket; label: racket near |
| 0:13.9 | 8907 | glass | 0.36 | yes | wall point (6.4, 20.0, 0.8) m, far side | The lob high over the far court: no wall |
| 0:14.1 | 8913 | glass | 0.29 | yes | wall point (7.0, 20.0, 2.0) m, far side | The same |
| 0:14.4 | 8923 | glass | 0.28 | yes | wall point (7.9, 20.0, 2.7) m, far side | The same, the far right player reaching up |
| 0:14.9 | 8938 | racket | 0.27 | yes | far_right, far side; read by box far_right at 0.373 box h (wrist far_right 0.405) | Far right player smashes (labelled; the right player); label: racket far |
| 0:15.3 | 8951 | (floor, not a candidate) | | no | | **First bounce on the near side**, in a track gap (8942 to 8952): not a candidate; label: floor near |
| 0:15.5 | 8956 | mesh | 0.43 | yes | wall point (0.0, 6.2, 0.7) m, near side | The ball off the near left side fence after that bounce (labelled mesh); label: mesh near |
| 0:17.5 | 9016 | other | 0.36 | yes | (first typed floor; not read by the rules) | A bounce on the near side (labelled floor), typed other; label: floor near |
| 0:17.8 | 9024 | floor | 0.56 | yes | (6.0, 1.1) m, near side, P(side) 1.00 | The ball low at the near back (labelled the near back glass); label: glass near |
| 0:18.1 | 9032 | other | 0.82 | yes | (first typed floor; not read by the rules) | **The near right player's hit** (labelled racket), typed other; label: racket near |
| 0:18.2 | 9037 | other | 0.36 | yes | (first typed other; not read by the rules) | The ball rising after her hit (labelled floor, near); label: floor near |
| 0:18.8 | 9054 | (floor, not a candidate) | | no | | **Bounce on the near side** after her hit, in a track gap (9043 to 9061); label: floor near |
| 0:19.9 | 9088 | glass | 0.30 | yes | wall point (0.3, 0.0, 2.8) m, near side | After the point: the ball by the near left glass, the players walking away |
| 0:20.4 | 9101 | other | 0.30 | yes | (first typed other; not read by the rules) | After the point |
| 0:20.5 | 9105 | other | 0.18 | yes | (first typed other; not read by the rules) | After the point |

Version 1.1: mesh on the near side before the floor (leans near, 0.12)

Your verdict: **far team** ("the near team's right player could not hit the ball to the other side of the net,
and the ball bounces two times after the player hits, on the same near side"). Label: far won, double bounce.

**Where it breaks:** (a) the first near bounce after the far smash (8951) is in a track gap (8942 to 8952), so the
fence it hit next (8956) reads as "the fence before the floor" (13(e)) and version 1.1 leans near: wrong. (a) The
near right player's hit (9032, p 0.82) is typed "other" (a floor first, then the physical rules' "one bounce"
check), and the bounce after it (9054) is in a track gap (9043 to 9061). (b) The near hit at 8894 is also logged as
a floor bounce (8895), and the far team's lob in flight as the far back glass three times (8907 to 8923). **The
deciding contacts were not seen** (the bounces in track gaps, the hit typed other).

### Kuwait 0:27 (kuwait 15)

| Time | Frame | Contact | p | In the log | What the log says | By eye |
| --- | ---: | --- | ---: | --- | --- | --- |
| 0:25.1 | 3993 | racket | 0.40 | yes | far_right, far side; read by flight point, nearest wrist far_right 0.902 m | Far right player hits; the ball crosses the net at about 4002 to 4005 |
| 0:25.2 | 3996 | other | 0.36 | yes | (first typed racket; not read by the rules) | The same far hit |
| 0:25.4 | 4001 | floor | 0.21 | yes | (6.3, 17.8) m, far side, P(side) 1.00 | **No bounce:** the ball in flight toward the net |
| 0:25.6 | 4007 | net | 0.31 | yes |  | The ball crossing the net at its tape; the near left player lunging at it |
| 0:25.7 | 4011 | other | 0.17 | yes | (first typed floor; not read by the rules) | **The near left player's volley** (his racket meets the ball at 4009 to 4011), typed other; his wrist 0.62 box heights from the ball |
| 0:26.0 | 4019 | floor | 0.44 | yes | (6.7, 9.3) m, near side, P(side) 1.00 | **Bounce on the near side**, 0.7 m before the net: the near team's ball on its own floor, the point's end (13(j)) |
| 0:26.2 | 4024 | racket | 0.34 | yes | near_right, near side; read by wrist near_right at 0.199 box h | The ball rising past the near right player's racket: maybe a touch, after the point |
| 0:26.8 | 4042 | racket | 0.48 | yes | near_right, near side; read by wrist near_right at 0.191 box h | **No hit:** the ball has dropped off the net and bounces at its base on the near side (it shows over the net's banner), beside the near right player |
| 0:27.0 | 4050 | other | 0.28 | yes | (first typed other; not read by the rules) | The top of that small hop; it lands again at about 4059 (not a candidate) |

Version 1.1: no call: nothing logged after the last hit

Your verdict: **far team** ("the near team hits into the net; the first bounce is in the near team's area,
after a hit by a near team player").

**What the frames show** (`kuwait15_hit_strip.jpg`, `kuwait15_strip.jpg`, every frame): the far right player's ball
crosses the net at 4002 to 4005; the near left player lunges and volleys it at 4009 to 4011; it goes straight down
onto the near floor at 4019, 0.7 m before the net. That ends the point (13(j)). Then the ball rises past the near
right player's racket (4024: maybe a touch, after the point), goes into the net, drops off it and bounces at the
net's base on the near side (4042: it shows over the net's banner), hops, and lands again at about 4059.

**Where it breaks:** (c)/(a) the near left player's volley is not logged as a hit: it is "net" at 4007 and "other"
at 4011, because his wrist is 0.62 to 0.70 of his box height from the ball (the racket rule needs 0.35; session L's
labelled dev hits were 0.07 to 0.55). (b) After the point the log has two "hits" by the near right player: 4024, and
4042, which is the ball bouncing at the net beside him (the ball's pixel is 0.19 box heights from his wrist). Version
1.1 judges from the last of them (4042): nothing after it, so "no call: nothing logged after the last hit". The
logged bounce at 4019 (near side, p 0.44) is the deciding one, but no logged hit by the near team comes before it.

**The floor mapping at the net:** the court fit's net line sits on the net's base in the picture
(`kuwait15_net_line_crop.png`), but the bounce at 4042 maps 0.49 m beyond the net (10.49 m), while by eye it is in
front of it. At the net 1 m of floor is about 15 px in this picture and 1 cm of height about 0.9 px, so a ball 7 cm
above the floor (a frame before or after its bounce) maps 0.4 m further away. Within about a metre of the net the
side of a bounce can't be read from its pixel alone.

### Kuwait 0:33 (kuwait 3)

| Time | Frame | Contact | p | In the log | What the log says | By eye |
| --- | ---: | --- | ---: | --- | --- | --- |
| 0:30.2 | 1583 | racket | 0.34 | yes | far_right, far side; read by flight point, nearest wrist far_right 0.47 m | Far right player hits |
| 0:30.6 | 1597 | floor | 0.40 | yes | (7.8, 14.2) m, far side, P(side) 1.00 | **No bounce:** the ball crossing over the net |
| 0:30.7 | 1600 | other | 0.16 | yes | (first typed floor; not read by the rules) | The ball at the net's band, crossing |
| 0:30.9 | 1606 | other | 0.30 | yes | (first typed floor; not read by the rules) | The ball low on the near side between the near players |
| 0:31.0 | 1609 | floor | 0.50 | yes | (5.9, 6.0) m, near side, P(side) 1.00 | Bounce on the near side |
| 0:31.4 | 1620 | glass | 0.48 | yes | wall point (4.9, 0.0, 1.2) m, near side | The ball heading to the near back glass |
| 0:31.6 | 1627 | floor | 0.48 | yes | (4.4, 0.1) m, near side, P(side) 1.00 | The ball at the foot of the near back glass: off the glass or a second bounce, unclear |
| 0:31.8 | 1632 | other | 0.34 | yes | (first typed floor; not read by the rules) | The ball back from the glass at a near player's feet |
| 0:32.9 | 1664 | racket | 0.69 | yes | near_right, near side; read by wrist near_right at 0.25 box h | A near player collects the ball while walking (after the point); the far pair high-five |

Version 1.1: no call: nothing logged after the last hit

Your verdict: **not sure** ("for this one the result is OK").

**What the crops show:** the far team's ball bounces on the near side (1609), goes to the near back glass (1620)
and is at the glass's foot at 1627 (off the glass, or a second bounce: unclear); at 1664 a near player collects the
ball while walking, and the far pair high-five at the end (a far point, probably). **Where it breaks:** (b) the
player collecting the ball after the point is logged as his hit (1664), so version 1.1 has nothing after the last
hit: no call. (b) The ball crossing the net is logged as a far bounce (1597).

### dev 7

| Time | Frame | Contact | p | In the log | What the log says | By eye |
| --- | ---: | --- | ---: | --- | --- | --- |
| 0:00.2 | 1219 | (racket, not a candidate) | | no | | label: racket near |
| 0:01.4 | 1256 | floor | 0.17 | yes | (0.9, 4.9) m, near side, P(side) 1.00 | The serve's bounce in the near box; after it the track has gaps, and the return, the net and the bounces are not candidates; label: floor near |
| 0:01.6 | 1260 | other | 0.32 | yes | (first typed other; not read by the rules) |  |
| 0:02.5 | 1287 | (net, not a candidate) | | no | | label: net |
| 0:02.9 | 1301 | (floor, not a candidate) | | no | | label: floor far |
| 0:03.9 | 1330 | (floor, not a candidate) | | no | | label: floor near |
| 0:05.0 | 1362 | (floor, not a candidate) | | no | | label: floor near |
| 0:05.7 | 1384 | other | 0.36 | yes | (first typed other; not read by the rules) |  |

Version 1.1: no call: no racket hit seen

Label: far won (net). **Where it breaks:** (a) no racket contact is logged at all (the serve and the return
are not candidates; the track has gaps after the serve's bounce), so there is no hit to judge from: no call.

### dev 34

| Time | Frame | Contact | p | In the log | What the log says | By eye |
| --- | ---: | --- | ---: | --- | --- | --- |
| 0:04.2 | 10170 | racket | 0.43 | yes | far_right, far side; read by flight point, nearest wrist far_right 0.791 m | label: racket far |
| 0:05.3 | 10201 | mesh | 0.42 | yes | wall point (0.0, 4.1, 1.4) m, near side | label: glass near |
| 0:07.4 | 10264 | mesh | 0.25 | yes | wall point (5.5, 20.0, 3.6) m, far side |  |
| 0:08.0 | 10283 | (floor, not a candidate) | | no | | label: floor near |
| 0:09.1 | 10315 | glass | 0.27 | yes | wall point (6.4, 20.0, 2.3) m, far side |  |
| 0:09.3 | 10321 | glass | 0.28 | yes | wall point (7.0, 20.0, 2.3) m, far side |  |
| 0:09.6 | 10331 | racket | 0.29 | yes | far_right, far side; read by wrist far_right at 0.266 box h | The far right player's last hit, into the net (labelled end); the track has 6 points after it; label: racket far |

Version 1.1: no call: nothing logged after the last hit

Label: near won (the far team's ball into the net). **Where it breaks:** (a) the far right player's last hit
(10331) is logged; the net and everything after it are not tracked (6 track points after it, the shot then cuts),
so no call.

### dev 50

| Time | Frame | Contact | p | In the log | What the log says | By eye |
| --- | ---: | --- | ---: | --- | --- | --- |
| 0:05.0 | 14947 | racket | 0.64 | yes | far_right, far side; read by box far_right at 0.0 box h (wrist far_right 0.387) | The ball at the far right player's racket in the picture; with the labelled far bounce at 14970 after it, not her hit (the ball came from the near team's hit at 14894) |
| 0:05.7 | 14970 | (floor, not a candidate) | | no | | label: floor far |
| 0:07.9 | 15034 | (floor, not a candidate) | | no | | label: floor far |
| 0:08.4 | 15049 | other | 0.15 | yes | (first typed other; not read by the rules) |  |
| 0:09.8 | 15092 | mesh | 0.22 | yes | wall point (7.7, 20.0, 3.5) m, far side | The top of a lob, at the picture's top edge: no contact |
| 0:10.0 | 15098 | racket | 0.15 | yes | far_right, far side; read by box far_right at 0.424 box h (wrist far_right 0.727) | **No hit:** the ball falls past the far right player; its path does not change there |
| 0:10.2 | 15103 | floor | 0.31 | yes | (7.1, 14.2) m, far side, P(side) 1.00 | A bounce on the far side, near the net (the near player's diving return before it is not logged) |
| 0:10.3 | 15107 | other | 0.25 | yes | (first typed floor; not read by the rules) |  |
| 0:10.8 | 15121 | floor | 0.36 | yes | (4.0, 20.0) m, far side, P(side) 1.00 | label: floor far |
| 0:11.2 | 15134 | glass | 0.26 | yes | wall point (2.8, 20.0, 1.6) m, far side | label: glass far |
| 0:11.5 | 15142 | glass | 0.43 | yes | wall point (2.0, 20.0, 2.0) m, far side | label: glass far |
| 0:11.6 | 15146 | other | 0.35 | yes | (first typed other; not read by the rules) | label: glass far |
| 0:12.5 | 15172 | glass | 0.23 | yes | wall point (0.0, 3.4, 1.0) m, near side | The ball back on the near side: the far team's return before it is not logged |
| 0:13.1 | 15191 | glass | 0.45 | yes | wall point (1.2, 0.0, 2.8) m, near side |  |
| 0:13.5 | 15203 | floor | 0.58 | yes | (0.0, 5.2) m, near side, P(side) 1.00 | **Bounce on the near side** |
| 0:14.0 | 15217 | mesh | 0.60 | yes | wall point (0.0, 4.5, 0.4) m, near side | label: mesh near |
| 0:14.2 | 15223 | floor | 0.51 | yes | (0.0, 4.1) m, near side, P(side) 1.00 | **Second bounce on the near side**, after the fence: the near team loses (13(b)); label: floor near |

Version 1.1: ball fell on the hitter's own side (leans near, 0.04)

Label: far won (double bounce). **Where it breaks:** (b) the far "hits" at 14947 and 15098 are the ball passing
the far right player (no labelled hit; at 15098 the ball's path does not change). (a) The near team's diving return
and the far team's return before the ball comes back to the near side (15172) are not logged. Version 1.1 judges
from 15098: the far bounce at 15103 reads as "fell on the hitter's own side" and the call leans near: wrong. The
rally's real end is logged: the near bounces at 15203 and 15223 with the fence between (13(b)).


## Where the chain breaks, counted

| Rally | (a) contact missed | (b) contact not real | (c) wrong hitter | (d) bounce on the wrong side | (e) after the log's end | (f) rule not padel's | (g) right team, tiny confidence |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Rotterdam 0:28 (dev 32) | yes (never tracked) | yes (9859 hit; 9828, 9832 fence) | no | no | no | no | |
| Rotterdam 0:22 (dev 80) | yes (the near lob) | yes (24869, 24941 hits) | no | no | no | no | yes (0.13) |
| Rotterdam 0:21 (dev 30) | yes (both near bounces; the hit typed other) | yes (8895 floor; 8907 to 8923 glass) | no | no | no | no | |
| Kuwait 0:27 | yes (the volley typed net/other) | yes (4042 a bounce; 4001 floor) | no (the team is right; the volley is not logged as a hit at all) | no | no | no | |
| Kuwait 0:33 | | yes (1664 after the point; 1597 floor) | no | no | no | no | |
| dev 7 | yes (no hit logged) | | | | no | no | |
| dev 34 | yes (the net, untracked) | | no | | no | no | |
| dev 50 | yes (both returns) | yes (14947, 15098 hits) | no | no | no | no | |

**(a) on 7 of 8, (b) on 6 of 8; never (c), (d) or (e).** (f): version 1.0 and 1.1 end the point at the fence after a
legal bounce (the brief's rule, `configs/events.yaml` `mesh_after_bounce_ends_point: true`); padel's rule 12 keeps the
ball in play. It decides none of these 8 calls (on dev it decides dev 73's version 1.1 leaning).

## Who hit and where it landed, measured

**Against the labels, over the whole of the 5 labelled dev rallies** (`data/scratch_s/hit_side_check.py`): of the
logged racket contacts within 2 frames of a labelled hit, **13 of 13 have the right team and 13 of 13 the right
player**; **6 logged racket contacts have no labelled hit** (14947, 15098, 24646, 24756, 24869, 24941: the ball
passing a player in the picture). Of the logged floor contacts within 2 frames of a labelled floor contact, **9 of 9
are on the right side**; **9 logged floor contacts have no labelled floor contact**. The other way round: 13 of the
19 labelled hits and 10 of the 28 labelled floor contacts are logged as such.

**By eye, in the 8 tables above:** every real logged hit has the right team (9803, 8894, 8938, 3993, 1583, 10170,
10331, and 4024 if it is a touch: 8 of 8) and, where the crops show the player, the right player (6 of 6); **7 logged
hits are not hits** (9859, 24869, 24941, 4042, 1664, 15098, 14947). Every real logged floor contact is on the right
side (12 of 12); 3 are not bounces (8895, the hit itself; 4001 and 1597, the ball in flight).

## Your hypotheses

1. **"The hit's side is read from where the ball's pixel falls on the floor": no.** A racket contact's side is its
   player's court slot, from where that player's feet stand (`padel.events.contact_type.classify`: the wrist or box
   test names the player, `slot_side` takes the slot's half; the flight stage's hitter is the nearest player to the
   fitted 3D point, `padel.events.flight_contacts.use_flight`). The ball's floor point is used only when no player
   is found. Kuwait 0:27's last two logged hits are the near right player's, not a far hit.
2. **A bounce read as a hit, or a tap after the point: yes.** Kuwait 0:27 (4042, the bounce at the net; 4024, a
   touch after the point), Kuwait 0:33 (1664, the ball collected after the point). Far more often, the ball passing a
   player in the picture is logged as that player's hit (dev 32, 80, 50; 6 of the 19 logged hits in the labelled
   dev rallies have no labelled hit). Where the ball's path does not change (9859, 24869, 15098; Kuwait 4001 and
   Rotterdam's other no-turn candidates), it is measurable.
3. **The second bounce missed or after the log's end: missed, yes** (dev 32, dev 30, dev 34, dev 7: in track gaps);
   **after the log's end, never** (no candidate after the log's end in any of these 8 rallies).
4. **A rule of version 1.0 that is not padel's: yes, the fence after a bounce** (rule 12 keeps the ball in play;
   versions 1.0 and 1.1 end the point). It decides none of the 8.

## What this leaves for version 1.3

- **Rules:** padel's rule 12 for the fence after a bounce; the rest of version 1.1's rules are padel's already.
- **Who hit and where it landed: nothing to fix in the team, player or side** of a real contact. What is wrong is
  *which* contacts are real: hits and bounces that are the ball passing a player or a wall in the picture, or the top
  of a lob at the picture's edge. Measurable ones can be set aside generically.
- **Kuwait 0:27** needs its deciding hit (typed "net"/"other") and its post-point "hits" read differently; the
  measurements that would do that (a racket contact with the floor's down-to-up flip; how fast the ball leaves the
  contact) do not separate hits from bounces on the dev labels (3 of 4 such dev contacts are real hits; the
  slowest labelled dev hit leaves at 0.031 box heights per frame, 4042 at 0.029). See docs/point_calls_v1_3.md.
- **Contacts after the log's end** and **a bounce finder for Vs in the track** change none of these calls: the
  missed bounces here are in track gaps, not in the tracked path.
