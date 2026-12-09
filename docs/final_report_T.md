# Session T report: the page says what it saw, plainly

Started: Wed 9 Dec 2026, 07:54 (+04). Item 5 by 10:54 at the latest. Hard stop: 11:54.

Start checks: on `main` in /Users/shridharpawar/Computer_vision_test; no other overnight session running (only
`run_overnight.sh T`; three VS Code extension processes are interactive IDE sessions, left alone); working tree clean
at 86ead4f (session S's last commit); no go_live commit since session S; no earlier start of this session;
fingerprint 865 files, 0 changed or missing, 0 new; 8.2 GiB free on the disk.

## Status

| Item | State | Commits |
| --- | --- | --- |
| 1. Rallies 3 and 4, read only | done 08:03 | 1b5f0c4 |
| 2. The players as a drop-down | done 08:09 | 7322581 |
| 3. The serve card says what was seen first | done 08:13 | a49e39a |
| 4. The point card says who won first | done 08:19 | 94d7e5e |
| 5. Export, checks, docs, stills, report | done 09:01 | c657d26, this report |

Every decision and its reason is in docs/decisions.md, "2026-12-09, session T".

**In short:** the page now says what it saw before it says how sure it is. The players are one row that opens. The
serve card leads with "Serve detected" and puts the verdict on its own line. The point card says "Far team won the
point" first, then "Likely" or "Called", and its ⓘ says in plain words which contacts the reading rests on and how
likely it is that all of them are real. "Likely" replaces "Leans" everywhere, and a leaning never has its number
beside it. **Nothing the pipeline reports changed:** all 89 page-data files, videos and stills of the 8 samples and
the sample match are byte-identical, and only app.js, index.html and style.css differ. **Your rallies 3 and 4 are not
fixed by this, and the page does not pretend they are.** Both lean to the team that lost: rally 3 to the near team,
rally 4 to the far team. The deciding contacts are in ball-track gaps, and rally 4's leaning also rests on a hit
that isn't real. Item 1 has the frames. The ⓘ now shows what each leaning rests on, so a viewer can see why.

## Item 1: rallies 3 and 4, read only (docs/point_diagnosis_t.md)

"Rally 3 of 9" is `upload_shot_006` and "Rally 4 of 9" is `upload_shot_008` (the strip numbers the event log's
rallies in time order). Every contact candidate of each shot is in the doc's tables, in the log or not, with what
the log says (type, side, hitter, p) and what the full-resolution crops show (`demo/qa/t/diagnosis/`, 12 crop sheets,
2 track plots and 5 frame strips).

**Rally 3: the serve.** The card reads the rally log's serve, and the log starts at the **first** serve, at 0:02
(near team, left; p 0.70). The serve was seen: its own-bounce test passes ("seen, 1.3 m from their feet"). What can't
be told is its **verdict**, because its landing falls in the track gap from 0:03.04 to 0:05.97 ("Lands in the box:
not seen", so "Can't tell: didn't see where it landed"). By eye that first serve was a fault: the near right player
collects the ball at the net at about 0:05.5. **The serve you saw at 0:10 is the second serve.** The page's own-bounce
test finds it and the feed shows it ("Serve · Near team, left", tagged "Not in the rally log"), but the rally log
has it only as a racket hit, so the card never read it.

**Rally 3: the point.** The page said **"● Near team · Leans · 0.12 · Hit their fence before bouncing"**. It leaned
to the **near** team, the team that lost, not to the far team. Version 1.1 reads the contacts after the log's last
racket hit, the far right player's smash at 0:14.91. The smash's bounce on the near side falls in a track gap (0:15.08
to 0:15.38), so the first contact it finds is the near fence at 0:15.52. It reads that as "the far team's ball hit
the near fence before bouncing", the far team's fault. It stops there, so your 0:17 contacts (the near player's touch
at 0:17.52, p 0.36, typed "other"; the bounce at 0:17.78, p 0.56) are never read.

| Contact the leaning rests on | p (P(real), version 1.1) | By eye |
| --- | --- | --- |
| 0:14.91, hit, far right player | 0.2711 | real (the smash) |
| 0:15.52, fence, near side | 0.4298 | real, but after the bounce the track missed |
| **Product** | 0.2711 x 0.4298 = 0.1165, **shown as 0.12** | the rule is wrong: the missing bounce makes the fence look first |

**Why so low, and why it can't be the far team at 0.90:** the rule multiplies each contact's p. The finder gives real
contacts low p, because on the labelled dev rallies 6 of 19 logged hits and 9 of 19 logged floor contacts aren't real.
A far-team reading from your 0:17 contacts would be at best 0.36 x 0.56 = 0.20, still only likely. A double bounce
would need the first bounce, which the track never had.

**Rally 4.** The page said **"● Far team · Leans · 0.13 · Fell on the hitter's side"** at 0:23. It leaned to the far
team, the team that lost. It rests on a "hit" by the near right player at 0:23.36 (p 0.24) and a near bounce at
0:23.46 (p 0.57): 0.2357 x 0.5675 = 0.1338. **The hit isn't real:** the ball falls straight past her (its x moves
under 4 px while it drops). The bounce is the far team's lob landing on her side, before her real hit.
**The far team's two bounces are in a track gap** (0:23.92 to 0:25.19, frames 2427 to 2465). In the funnel's stages
that is: detector peak, yes but weak (WASB 0.07 to 0.24, among steadier false peaks); in the track, no; a contact
candidate, no; in the log, no. Her real hit is in the same gap. The serve card says "None in the rally log", which is
right: the clip starts mid-rally.

## Item 2: the players as a drop-down

- **Before:** the section "The players" was always open, its four cards (and "Points won by court end") under the
  side view.
- **After:** one row, **"Players: how each one played"** with a chevron, closed on load (a native `<details>`). A
  click, a tap or Enter opens it and the cards appear exactly as session S left them; another click closes it. It
  stays as the person left it when another rally of the page opens.
- **Checked in headless Chrome** (`data/scratch_t/players_toggle.py`) on eval 20 and the sample's rally 3, at 1280 x
  800 and 390 x 844: closed on load (no card visible), open after one click (all 5 cards visible), closed after
  another, open after Enter, no console error. Still: `demo/qa/t/players_closed.png`.
- go_live.py is unchanged: its check reads the cards' text, which is there while the section is closed.

## Item 3: the serve card says what was seen first

| Clip | Before (session S) | After |
| --- | --- | --- |
| Rally 3 of the sample (and dev 30, the same footage) | "Can't tell" · "Near team, left · 0:02" | "Serve detected" · "0:02 · Near team, left" · "Good or fault: Can't tell: didn't see where it landed"; the ⓘ adds "A serve at 0:10 (Near team, left) is also found by its own bounce, but the rally log has it only as a hit, so it isn't judged." |
| Kuwait 0:27 (kuwait_shot_015) | "Leans fault · 0.42" · "Near team, left · 0:00" | "Serve detected" · "0:00 · Near team, left" · "Good or fault: Likely fault, not called"; ⓘ: "The chance that the serve is real and a fault is 0.42 (1.00 if it is real)." |
| Eval 20, eval 18, Kuwait 0:33 (the first logged hit looks like the return) | "Leans fault · 0.26 …" or "Can't tell …", with "It looks like a return" in the ⓘ | "Serve not in the log" · "The first hit logged, at 0:03, looks like the return"; the ⓘ names the serve the test found before the log and gives the log's own verdict with its number. Never "Serve detected" |
| Sample rally 5 (looks like the return, no other serve found) | "Can't tell" · … | "Serve not seen" · "The first hit logged, at 0:01, looks like the return; the serve wasn't seen" |
| No serve in the log | "No serve" · "None in the rally log" | "Serve not seen" · "None in the rally log" |

Every serve ⓘ that judges a serve ends with its record: "none of the serve's 8 scored calls (its four checks and its
verdict) was made at 0.90; what they found likely was right 5 of 8 times" (docs/results/eval.md, README section 7).

## Item 4: the point card says who won first

| Where | Before (session S) | After |
| --- | --- | --- |
| Point card, rally 3 | "● Near team" · "Leans · 0.12 · Hit their fence before bouncing" | "● Near team won the point" · "Likely · Hit their fence before bouncing" |
| Its ⓘ | "Last hit: Far team, right, 0:14; then off the fence, near side, 0:15. Called only at 0.90 or above." | "We call a point only when we are at least 90% sure. This reading rests on 2 contacts: a hit by Far team, right, at 0:14 and the ball off the fence on the near side at 0:15. The chance that all of them are real is 0.12, because the contact finder still logs some that aren't real (on the labelled dev rallies, 6 of 19 logged hits and 9 of 19 logged floor contacts). On the labelled rallies, the likely winner was right 7 of 10 times." |
| Feed, the point | "Point · Near team · Leans · 0.12 · Hit their fence …" | "Point · Near team won · Likely · Hit their fence …" (tooltip: "Likely: 0.12 is the chance that every contact the point rests on is real") |
| Feed, a bounce | "Bounce · Near side, middle · Leans in · 0.56" | "Bounce · Near side, middle · Likely in" (tooltip: "In or out: likely in; 0.56 is the chance that it happened and is in") |
| Serve's lines in the feed | "Hit below the waist: leans no · 0.36" | "Hit below the waist: likely no" (the data's whole line in its tooltip, as before) |
| Bounces card | "None called · 4 lean in" | "None called · 4 likely in"; ⓘ adds "of 31 floor bounces the rally shows were in, it found in likely on 30 and called none" |
| Match view | "Called / Leans" and "Can't tell"; tooltip "Rally 3 · 0:17 · Leans dark shirts · 0.12" | "Called / Likely" and "Can't tell"; tooltip "Rally 3 · 0:17 · Likely won by dark shirts" |
| Kuwait 0:27 (no leaning) | "Can't tell" · "Nothing logged after the last hit" | the same; ⓘ "We call a point only when we are at least 90% sure. Last hit: Near team, right, 0:26." |

- **A called answer keeps its number** ("In · 0.94", "Called good · 0.93"): at 0.90 or above it reads correctly. A
  leaning never has its number beside it anywhere on the page's face; Advanced keeps every raw number.
- **The figures**, each checked in the repo and named in a comment beside its constant in demo/app.js: 7 of 10
  (docs/results/eval_v1_1.md: eval 6 of 7 leanings right, dev 1 of 3), 6 of 19 and 9 of 19
  (docs/point_diagnosis_s.md), 30 of 31 (docs/results/eval_v1_1.md), 5 of 8 (docs/results/eval.md).

## Item 5: export, checks, docs and stills

- **Export:** `scripts/export_site.py --out dist/site_t --serve-check --port 8011` gave **98 files, 156.8 MB, the
  largest 13.2 MB** (all under 25 MiB; under 1,000 files); it served and fetched 99 URLs. It was swapped in as
  **dist/site**, and session S's site is now **dist/site_before_t**. **The compare**
  (`data/scratch_t/compare_t.py dist/site_before_t dist/site`): **all 89 page-data files, videos and stills** (the
  8 samples and the sample match) are byte-identical. The same 98 files are in both sites. **Only app.js, index.html
  and style.css differ.** Nothing under demo/data/ or demo/matches/ changed in git since 86ead4f, and dist/site's
  three viewer files equal the committed ones.
- **Checks (all passed):**
  - **Fingerprint:** 865 files, 0 changed or missing, 0 new, after every item and at the end.
  - **`scripts/calls_versions.py --check`:** versions 1.0, 1.1 and 1.3 each rebuild their 46 stored logs; 1.1 equals
    the frozen logs but for the calls; 1.3 equals 1.1 but for the point's fields.
  - **The whole suite: 738 pass** (737 after session S, plus the new players-section test), at the end too.
  - **`scripts/go_live.py http://127.0.0.1:8010 --dry-run`** against hosted mode **passed on the first try** (260
    s). It saw hosted mode with the YouTube box, refused the 61 s upload before anything ran, and loaded the home
    page and samples 20 and 18 with no console error and every panel drawn. Dev 80's cut uploaded and ran (220 s),
    every panel drawn. **55 of the Mac's 55 log events were within 2 frames, and the calls the same on 9 of 9.**
    "YouTube from the hosted app: works". It changed no repo file.
  - **No console error** (session S's sweep, copied, now also opening and closing the players' row; 1280 x 800 and
    390 x 844):
    - hosted app (home, the 8 samples, the sample match, go_live's run): 22 page loads. Two of them each had one
      poster still (a .jpg) dropped by a connection reset while go_live's run fit was busy; those two pages, loaded
      again at both widths, had no error (4 loads).
    - local app (home, the 8 samples, the sample match, the 3-minute run's page, from a copy without its source
      video): 22 page loads.
    - the demo site (front, 8 clips, the sample match): 20 page loads.
    - the sample's 9 rallies: 18 page loads.
    - **82 page loads plus 4 reloads: no console error.**
  - **The players' row in a real browser** (`data/scratch_t/players_toggle.py`), at both widths: closed on load, open
    after one click, closed after another, open on Enter, no console error. It ran on eval 20 and the sample's rally
    3 (demo), and on a sample and the 3-minute run's page (local app).
  - **No "Leans" or "lean" left on the page's face:** a scan of the visible text, tooltips and ⓘ of the front and all
    17 clip pages found none outside Advanced. A positive control on "Leans in" found it.
  - **Mutants:** 13 one-line mutants of app.js (3 serve, 8 point and feed, 2 match view) each fail the page test
    (`data/scratch_t/mutants_t.py`); the unmutated page passes.
- **Nothing left running:** the hosted and local apps on 8010, every site server on 8011, go_live's run fit
  (finished at its 15-minute limit) and every browser are stopped; 8010 and 8011 are free. Your 8003 app and 8030
  demo were never touched. Free space at the end: 8.9 GiB.
- **Docs:** README section 5 and the demo's README use the page's new words. LIMITATIONS gained one dated entry (9
  Dec): "Likely" and the number in the ⓘ; why a clear-looking point is still not called; rallies 3 and 4 leaning to
  the team that lost; rally 3's card reading the first serve; version 2's fixes. Nothing was removed. README section
  7's results table keeps "Leans right / wrong": it reports the scorer's figures and does not quote the page.
- **Tests changed to the new design** (the brief's rule):
  - `checkCards` (opens the section first);
  - `checkSummary`'s serve check, now `checkServeCard`;
  - `checkCallWords`;
  - `expectedPoint` and the point checks in `checkEventList`, `checkDrawnWords` and `checkSummary`;
  - new word checks in `checkMatch`;
  - new `test_the_players_section_is_closed_on_load_and_its_title_row_opens_it`.

  No test of a value, a call, a count, a limit or a server message changed. The checks that a leaning is never shown
  as called and that "Called" needs 0.90 are kept, each with its mutants.
- **Stills, 1920 x 1080, `demo/qa/t/deck/`:**
  - `1_match_summary.png`: the sample match, "Called / Likely / Can't tell", rally 3 open.
  - `2_rally3_point.png`: rally 3 at its end, the point card with its ⓘ open and the feed's last lines.
  - `3_rally3_serve.png`: rally 3's serve card with its ⓘ open.
  - `4_players_open.png`: the section open, all four cards and "Points won by court end".
  - `5_eval20_live_feed.png`: eval 20 at 0:26 with the feed.

  Session T's working stills are in `demo/qa/t/` (players closed and open, the cards before and after) and the
  diagnosis crops are in `demo/qa/t/diagnosis/`.

## Left for you

1. **Send the report and the five stills** (`demo/qa/t/deck/`: 1_match_summary.png, 2_rally3_point.png,
   3_rally3_serve.png, 4_players_open.png, 5_eval20_live_feed.png).
2. **Restart your local app (8003) and the demo (8030) to see the changes:** the players' row that opens, the serve
   card, the point card and "Likely" everywhere. Nothing of yours on 8003 or 8030 was touched.
3. **Deploy again (the viewer changed), then go_live, then upload dist/site to Cloudflare Pages:**
   `cd ~/Computer_vision_test && ~/.venvs/modal/bin/modal deploy deploy/modal_app.py`; then
   `~/.venvs/padel-cv/bin/python scripts/go_live.py <the app's link>` (its dry run passed here; if it ever stops on
   "video_lit", run it again, as session Q found); then upload `dist/site/` (98 files, 156.8 MB, none over 25 MiB).
4. **The deck, then final_links.py:** the deck with the page's link and the stills, as a PDF (under 20 MB); then
   `~/.venvs/padel-cv/bin/python scripts/final_links.py --page <the page link> --deck <the PDF>` (`--dry-run` first).
5. **Push main only** (`git push origin main`; never `--all`, `--mirror` or `backup-before-rewrite`), then make the
   repository public.
6. **Local folders you can delete** (all gitignored): `dist/site_before_s`, `dist/site_before_t`, `data/scratch_s/`,
   `data/scratch_t/`, and `demo/qa/s/` and `demo/qa/t/` once the deck is done.
