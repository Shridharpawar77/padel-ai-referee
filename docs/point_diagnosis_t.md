# Rallies 3 and 4 of the sample match, read only (session T item 1)

Written 9 Dec 2026, before any change to the page. Nothing in the pipeline, its logs or the page data was changed.

**Which rallies.** The sample match's strip numbers the rallies of its event log in time order
(`demo/matches/rotterdam_3min/event_log.json`; `logMatchRallies` in demo/app.js). "Rally 3 of 9" is
`upload_shot_006` (the run's shot 6, a 21.3 s clip) and "Rally 4 of 9" is `upload_shot_008` (shot 8, 28.5 s). Times
below are the clip's own clock, as the page shows them (it rounds down: 10.94 s shows as 0:10). Frames are the
run's source frames (session S's 3-minute run, `data/scratch_s/runs_local/767f0f725cd7f030/source.mp4`, 29.97 fps);
clip time 0 is frame 1042 for rally 3 and frame 1710 for rally 4.

**How it was read.** `data/scratch_t/diagnose_t.py` lists every contact candidate of the shot (the contact finder's
own file, in the rally log or not), its type, side, hitter and p as the log has them, and the ball track's gaps.
It cuts full-resolution crops at frames -4, 0 and +4 around each candidate (a red ring where the candidate puts the
ball, the track's point as a green dot): `demo/qa/t/diagnosis/rally3_1.jpg` to `rally3_5.jpg` and `rally4_1.jpg` to
`rally4_7.jpg`, with a track plot each (`rally3_track.png`, `rally4_track.png`). `data/scratch_t/frames_strip_t.py`
made the frame strips named under each table. Calls version 1.1 is the page's default, so "the log" below means
version 1.1's rally log, as the page reads it from events.json.

**P(real).** In version 1.1, the number a point's leaning shows is the product of the p of the contacts its rule
reads: each contact's p is the contact finder's own probability that it is real. Version 1.1 does not calibrate it
(version 1.3 does, on dev, and caps it at 0.80).

## Rally 3 of 9 (upload_shot_006)

Your reading: the far team won. At 0:17 the ball bounces on the near side right after the near player plays it, and
what follows confirms the near team lost.

| Time | Frame | The log says (type, side, hitter, p) | In the rally log | What the crops show |
| --- | --- | --- | --- | --- |
| 0:01.77 | 1095 | other, near, near left, 0.72 | no (before it) | The server bouncing the ball before her first serve (ball in her hand, then dropping) |
| 0:01.90 | 1099 | racket, near, near left, 0.58 | no | The ball leaving her hand: not a hit |
| 0:02.04 | 1103 | other, near, 0.32 | no | The ball falling to the floor: no contact |
| 0:02.17 | 1107 | floor, near, 0.56 (the server's bounce row: p 0.70) | no (shown as "Server's bounce") | The server's bounce before the first serve: real |
| 0:02.40 | 1114 | other, near, 0.52 | no | The ball rising after that bounce: no contact |
| 0:02.64 | 1121 | racket, near, near left, 0.70 | **yes: the log's serve** (its first row) | **The first serve:** real |
| 0:03.04 to 0:05.97 | | track gap | | The first serve's flight and landing are not tracked. The frame strips show the near right player walk to the net and collect the ball there (5.1 to 5.7 s): **the first serve was a fault**, most likely into the net (`rally3_strip_first_serve.jpg`, `rally3_strip_first_serve_crop.jpg`) |
| 0:06.17 | 1227 | mesh, far, 0.20 | yes | The ball low by the left side fence at the net, being cleared after the fault: not play |
| 0:08.27 | 1290 | other, far, 0.17 | yes | The ball by the net post, out of play |
| 0:08.51 | 1297 | other, near, 0.08 | yes | The same: out of play |
| 0:10.48 | 1356 | floor, near, 0.55 (leans in 0.55) | yes | The server's bounce before the second serve: real (not a bounce in play) |
| 0:10.81 | 1366 | other, near, 0.54 | yes | The ball rising after that bounce: no contact |
| 0:10.94 | 1370 | racket, near, near left, 0.67 | yes, **as a hit**; the page also shows it as a serve its own-bounce test found, "not in the rally log" | **The second serve:** real |
| 0:11.31 to 0:12.88 | | track gaps | | The far team's return: not tracked, not in the log |
| 0:13.05 | 1433 | other, near, 0.21 | yes | The return travelling in the near court: no contact |
| 0:13.18 | 1437 | floor, near, 0.46 (leans in 0.46) | yes | The return's bounce on the near side: real |
| 0:13.45 | 1445 | racket, near, near left, 0.51 | yes | The near left player's lob: real |
| 0:13.48 | 1446 | floor, near, 0.34 (leans in 0.34) | yes | The same moment as the hit (ball on her racket): not a bounce |
| 0:13.88, 0:14.08, 0:14.41 | 1458, 1464, 1474 | glass, far, 0.36, 0.29, 0.28 | yes | The lob in the air over the far court, near the top of the picture: no wall contact to be seen (as session S found, the top of a lob read as the back wall) |
| 0:14.91 | 1489 | racket, far, far right (the row's player: team_B_left), 0.27 | yes | **The far right player's smash:** real |
| 0:15.08 to 0:15.38 | | track gap | | **The smash's bounce on the near side:** not tracked; the crops are blurred (`rally3_strip_smash_bounce.jpg`) |
| 0:15.52 | 1507 | mesh, near, 0.43 | yes | **The ball reaching the near left side fence low (0.75 m)**, after its bounce: in play (rule 12) |
| 0:15.88 to 0:17.08 | | track gap | | The ball coming back off the fence |
| 0:17.52 | 1567 | other, near, 0.36 | yes | The near right player reaching for the ball at the floor: a touch or a miss, not clear |
| 0:17.78 | 1575 | floor, near, 0.56 (leans in 0.56) | yes | **The ball on the floor near the near back wall:** real |
| 0:18.05 | 1583 | other, near, 0.82 | yes | The near left player scooping the dead ball off the floor, after the point |
| 0:18.22 | 1588 | other, near, 0.36 | yes | The ball flying away after the scoop |
| 0:19.92, 0:20.35, 0:20.49 | 1639, 1652, 1656 | glass, other, other, near, 0.30, 0.30, 0.18 | yes (the log's last rows) | The ball outside the court beyond the side fence, the players walking off: after the point |

From 0:18.3 the near players walk to the net and the score graphic changes at 0:20.7 (`rally3_strip_end.jpg`).
By eye the far team won: their smash bounced on the near side, went off the fence, and the near team never got it
back over the net. Whether the deciding contact is the second bounce at 0:17.78 (padel's rule 13(b)) or the near
player's touch at 0:17.52 into her own floor (13(j)), it is the far team's point either way.

**The serve card: what it reads and why it says Can't tell.** The card reads the rally log's serve, which is the
**first** serve, at 0:02, by the near team's left player. It was seen: the hit is logged (p 0.70) and the page's
own-bounce test passes ("Server's own bounce: seen, 1.3 m from their feet"). What can't be told is its **verdict**:
"Lands in the box: not seen", because its landing falls in the track gap from 0:03.04 to 0:05.97. The card shows
"Can't tell · Near team, left · 0:02", and its ⓘ says "Didn't see where it landed". (By eye that serve was a
fault.) **The serve at 0:10 is the second serve.** The page's own-bounce test finds it and the feed shows it
("0:10 · Serve · Near team, left", tagged "Not in the rally log"), but the rally log has it as a plain racket hit, so the card
never reads it. So the serve was not missed; two serves were seen, and the card reads the first, whose landing
wasn't. (Version 1.1's serve checks, run on the second serve for the feed's lines, lean "fault" at 0.67 because
"Server behind the line" comes out at p 0.00; it is not in the log and not scored.)

**The point card: what its leaning rests on.** The page says **"● Near team · Leans · 0.12 · Hit their fence
before bouncing"** at 0:15, and its ⓘ says "Last hit: Far team, right, 0:14; then off the fence, near side, 0:15".
**It leans to the near team, the team that lost**, not to the far team. Version 1.1 reads the contacts after the
log's last racket hit (the far smash at 0:14.91). The first contact it finds is the near fence at 0:15.52, with
no floor contact between, because the smash's bounce fell in the track gap. Its rule then reads "wall before the
floor": the far team's ball hit the near side's fence before bouncing, the far team's fault, so the near team
wins. Version 1.1 stops at that first point-ending contact, so the 0:17.52 touch and the 0:17.78 bounce are never
read.

| Contact the leaning rests on | p (P(real) in version 1.1) | By eye |
| --- | --- | --- |
| 0:14.91, racket, far right player | 0.2711 | real (the smash) |
| 0:15.52, mesh, near side | 0.4298 | real, but after the bounce the track missed |
| **Product** | 0.2711 x 0.4298 = **0.1165**, shown as **0.12** | the rule is wrong: the missing bounce makes the fence look first |

**Why the confidence is low, and why it can't be the far team at 0.90.** Each contact carries its own p, and the
rule multiplies them. Here both are real, but the finder gives them 0.27 and 0.43, because on the labelled dev
rallies a logged hit is not real 6 times in 19 and a logged floor contact 9 times in 19 (session S's
measurement). For the far team, the contacts a rule could read are the near touch at 0:17.52 (p 0.36, typed
"other", not a hit) and the bounce at 0:17.78 (p 0.56): 0.36 x 0.56 = 0.20 at best. That is still a leaning, never
a call at 0.90. A double bounce on the near side would need the first bounce, which the track never had. Version
1.3 (not the default) also leans to the near team here, at 0.09 (`docs/point_calls_v1_3.md`). The fix is version
2's: TrackNetV3 in WASB's gaps, so the smash's bounce is there to read.

## Rally 4 of 9 (upload_shot_008)

Your reading: the near team won; the far team let the ball bounce twice on their side.

| Time | Frame | The log says (type, side, hitter, p) | What the crops show |
| --- | --- | --- | --- |
| 0:01.90 | 1767 | (the rally log starts; no serve in it) | The shot starts with the rally under way: the serve is before the clip |
| 0:02.14 | 1774 | other, far, 0.29 | The far left player's hit: real, typed "other" |
| 0:03.04 | 1801 | floor, near, 0.22 (leans in 0.22) | The ball still falling toward the near right player: not yet the bounce |
| 0:03.14 | 1804 | other, near, 0.32 | The bounce on the near side beside the near right player: real, typed "other" |
| 0:03.30, 0:03.44 | 1809, 1813 | mesh, near, 0.27, 0.18 | The ball rising by the right side wall after the near right player's lob: no fence contact to be seen; her lob itself is not logged as a hit |
| 0:04.44 | 1843 | racket, far, far right, 0.23 | The far right player's overhead: real |
| 0:05.07 | 1862 | net, 0.23 | The ball crossing above the net: no net contact to be seen |
| 0:06.04 | 1891 | other, far, 0.39 | The far player at the net volleying: real, typed "other" |
| 0:07.11 | 1923 | floor, near, 0.24 (leans in 0.24) | The ball still in the air in the near court |
| 0:07.24, 0:07.37 | 1927, 1931 | other, near, 0.28, 0.48 | The bounce by the near left player (about 0:07.37): real, typed "other"; her hit after it is in a track gap |
| 0:09.81 | 2004 | floor, near, 0.31 (leans in 0.31) | The ball still in the air near the net: the bounce is a few frames later |
| 0:09.94 | 2008 | racket, near, near right, 0.61 | The near right player's hit: real |
| 0:11.28 | 2048 | racket, far, far left, 0.16 | The near team's lob rising past the far left player at the net: not a hit (the ball passing a player) |
| 0:11.91, 0:12.08 | 2067, 2072 | other, far, 0.27, 0.30 | The lob's top at the top edge of the picture: no contact |
| 0:12.55 | 2086 | other, far, 0.21 | The lob falling toward the far left player: no contact |
| 0:12.68 | 2090 | racket, far, far left, 0.26 | The far left player's overhead: real |
| 0:14.11 | 2133 | racket, far, far left, 0.24 | The far left player's volley at the net: real (the near team's shot before it is in a track gap) |
| 0:16.45 | 2203 | other, near, 0.21 | The ball passing the lunging near right player toward the left wall: no contact |
| 0:16.58 | 2207 | glass, near, 0.21 | The ball off the near left side glass: real |
| 0:16.72 | 2211 | other, near, 0.33 | The ball coming off the glass: no contact |
| 0:16.88 | 2216 | glass, near, 0.30 | The ball at the glass again in the near left corner: possibly the back glass, not clear |
| 0:17.05 | 2221 | floor, near, 0.37 (leans out 0.27) | The ball dropping in the near left corner: a floor contact, likely real |
| 0:17.68 | 2240 | player, near, near left, 0.60 | The near left player's overhead (racket at the ball above her head): a real hit, typed "player" |
| 0:17.85 | 2245 | racket, far, far left, 0.34 | The lob rising past the far left player at the net: not a hit |
| 0:18.72 | 2271 | other, far, far right, 0.35 | The lob arriving at the far right player: no contact |
| 0:18.85 | 2275 | racket, far, far right, 0.39 | The far right player's overhead: real |
| 0:19.32 | 2289 | racket, near, near right, 0.65 | The near right player's hit: real |
| 0:20.02 | 2310 | glass, far, 0.46 | The ball reaching the far back glass: likely real (she plays it off the glass) |
| 0:20.89 | 2336 | racket, far, far right, 0.36 | The far right player's hit off the glass: real |
| 0:21.12, 0:21.29 | 2343, 2348 | other, far, far right, 0.38, 0.38 | The ball arriving at her again: no contact |
| 0:21.49 | 2354 | racket, far, far right, 0.54 | **The far right player's lob:** real |
| 0:22.32, 0:22.46 | 2379, 2383 | mesh, far, 0.26, 0.37 | The lob's top at the top edge of the picture: not the fence |
| 0:23.36 | 2410 | racket, near, near right, **0.24** | **The ball falling straight past the near right player: not a hit.** The track's x stays within 4 px from 0:23.02 to 0:23.46 while the ball drops (a 1 degree turn) |
| 0:23.46 | 2413 | floor, near, **0.57** (leans in 0.57) | **The far team's lob bouncing on the near side:** real, before her hit |
| 0:23.92 to 0:25.19 | | **track gap** | **The near right player's real hit** (she lunges and swings at about 0:23.9 to 0:24.2), the ball crossing to the far left, and **its bounces on the far side** (`rally4_strip_end.jpg`, `rally4_strip_far_bounces.jpg`) |
| 0:25.33 | 2469 | glass, far, 0.30 | The ball low by the far left player's racket in mid-court, after it has bounced: no glass contact |
| 0:25.76 to the end (0:28.43) | | track gap | The far players stop; the near players walk to the net from about 0:25.9; the score graphic changes at 0:28 |

**What the page says.** The serve card: "No serve · None in the rally log" (ⓘ "The clip may start with the rally
under way"), which is right: the clip starts mid-rally. The point card: **"● Far team · Leans · 0.13 · Fell on the
hitter's side"** at 0:23, with the ⓘ "Last hit: Near team, right, 0:23; then bounce, near side, 0:23". **It leans
to the far team, the team that lost.** It rests on two contacts:

| Contact the leaning rests on | p (P(real) in version 1.1) | By eye |
| --- | --- | --- |
| 0:23.36, racket, near right player | 0.2357 | **not real** (the ball falling past her) |
| 0:23.46, floor, near side | 0.5675 | real, but it is the far team's lob landing, before her hit |
| **Product** | 0.2357 x 0.5675 = **0.1338**, shown as **0.13** | the rule reads a phantom hit followed by the other team's bounce as "fell on the hitter's side" |

**Where the far team's two bounces are: in a track gap.** Both fall between 0:23.92 and 0:25.19 (frames 2427 to
2465), where the final ball track has no ball, so in the funnel's stages (`padel.evaluation.bounce_funnel`): the
detector's peak, yes but weak; in the track, no; a contact candidate, no; in the log, no. WASB has weak peaks
(scores 0.07 to 0.24) along the ball's way to the far left from about 0:24.4 to 0:25.1. They are mixed with steady
false peaks elsewhere in the picture (about 0.3 to 0.5), and the track kept none. The near right player's real
hit is in the same gap. The contact finder's far-bounce search after the last near hit found nothing it accepts
(its best, at 0:25.36, is the ball falling, not a bounce). So the far team's bounces are not in the log, and not
in the track. The page has nothing to read them from, and its leaning comes from the two contacts before the gap,
one of which isn't real.

**What would fix it.** Version 1.3 (not the default) sets the 0:23.36 "hit" aside: the ball's path does not
change there. It says "Can't tell: one bounce on the near side; the near team's return or a second bounce wasn't
seen", which is honest but still not the right team. Reading the far bounces needs the ball through the gap:
version 2's TrackNetV3 in WASB's gaps (on the 94 eval bounces the first labels had missed, TrackNetV3 had a peak on
93 and WASB on 65; `docs/figures/README.md`).

## What this means for tonight

Tonight changes how the page says things, not what it reads (the brief), so neither rally's leaning changes, and
the page must not claim more than its data. On the page:

- **Rally 3's serve card** should lead with what was seen: "Serve detected · 0:02 · Near team, left", then "Good or
  fault: Can't tell: didn't see where it landed" (item 3). The second serve at 0:10 stays in the feed as it is.
- **Both point cards** should say the team first and "Likely" for a leaning, with the number moved into the ⓘ in
  plain words, naming the contacts it rests on and their times (item 4). The words get plainer; both leanings stay
  wrong, and the ⓘ will now say what they rest on, so a viewer can see why.
