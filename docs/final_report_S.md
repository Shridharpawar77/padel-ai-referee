# Session S report: the players' cards back, and the point judged the way a referee does

Started: Tue 8 Dec 2026, 16:19 (+04). Hard stop: 01:19 on 9 Dec.

Start checks: on `main` in /Users/shridharpawar/Computer_vision_test; no other overnight session running
(only `run_overnight.sh S`; three VS Code extension processes are interactive IDE sessions, left alone); working tree
clean at 9468464 (session Q's last commit); no earlier start of this session; fingerprint 865 files, 0 changed or
missing, 0 new; 12 GiB free on the disk.

**In short:** the players' cards are back exactly as session P had them. The diagnosis of your five clips (and the
labelled dev rallies) found that **who hit and where it landed are read right whenever the contact is real** (13 of
13 matched dev hits with the right team and player, 9 of 9 matched floor contacts on the right side). The calls
fail on **contacts that are missed (7 of 8 rallies) or are not real (6 of 8)**: the ball passing a player read as
their hit, a bounce read as a hit, the top of a lob read as the fence. Version 1.3 reads padel's rules (FIP's
numbers) on the contacts that are real. It ties version 1.1 on dev and eval, drops one wrong leaning (Rotterdam
0:28), but **still says Can't tell on Kuwait 0:27**: there the deciding volley is logged as "net"/"other", and no
dev-measured rule separates the post-point "hits" from real ones. So by your rule **version 1.1 stays the default**
and 1.3 sits beside it. The point card now says who won plainly. Every rally of an app run now opens.

## Status

| Item | State | Commits |
| --- | --- | --- |
| 1. The players' cards back | done 16:24 | f8ec710 |
| 2. The five clips, diagnosed | done 16:58 | efbe360 |
| 3. The point, version 1.3 | done 17:00: beside 1.1, which stays the default | 9bc7f4a, bf04e7c |
| 4. The page on the default (1.1), who won said plainly | done 17:05 | f78f4c5 |
| 5. Every rally of a run opens | done 18:40 (the sample rebuilt 17:42; its fit copied 18:40) | c3679fe, dc85c89, ed583ec |
| 6. Export, checks, docs, stills, report | done 18:47 | de285d3, this report |

Every decision and its reason is in docs/decisions.md, "2026-12-08, session S".

## Item 1: the players' cards back

- Session P's players section from 9aecac7, ported by hand (`data/scratch_s/port_players.py`): one card per player,
  named by where they play in this rally, in the team's colour; the metrics as tiles; the flag ("Indicative") and
  its why; "Winners and errors: Withheld" and "Points won by court end: Withheld", each with why; P's lead line under
  the title. Q's charts, their code and their CSS are gone. The feed, the match view, the panel switch, the shorter
  text and the footer link stay.
- **Still:** `demo/qa/s/players_after.png` (1280 x 800), with `players_after_1920.png` beside P's
  `demo/qa/p/deck/4_scouting.png`. They look the same. The pixel compare differs only by a 1 px vertical offset (a
  sub-pixel scroll position: shifted by 1 px, the card area matches but for anti-aliasing). Below the cards the page
  now shows "More rallies" where P's showed "Results: how accurate is it?", which session Q removed.
- **Tests:** P's page test had no player-card assertions, so nothing came back from it. Q's `checkCharts` is gone,
  replaced by a new `checkCards` on all 8 clips: one card per player, each tile scouting.json's value as P's card
  writes it (the test formats it itself), the heat map, the flag and its why, and both withheld. Four mutants (a
  value off, no "Withheld", a metric dropped, no heat map) each fail it.

## Item 2: the five clips, diagnosed (docs/point_diagnosis_s.md, committed before any change)

The titles: Rotterdam 0:28 = dev 32, 0:22 = dev 80, 0:21 = dev 30, Kuwait 0:33 = kuwait_shot_003, and your "Kuwait
0:26" = kuwait_shot_015, which the page titles "Kuwait 2026 · 0:27". **None of your five is an eval rally.** The
doc has one table per rally (your five plus dev 7, 34 and 50), with every contact from the second-to-last logged
hit to the shot's end (in the log or not), what the log says and what the full-resolution crops show. The crops
are in `demo/qa/s/diagnosis/`.

**Your clips, before and after:**

| Clip | Your verdict | Version 1.1 | Version 1.3 | What broke | What fixed it |
| --- | --- | --- | --- | --- | --- |
| Rotterdam 0:28 | near | leans far 0.13 (wrong) | Can't tell: one bounce on the near side; the near team's return or a second bounce wasn't seen | a phantom hit (9859: the ball falling past the near player) and the lob's top read as the far fence; the deciding return and far bounces are in track gaps | the path test and the top-edge rule set the phantoms aside: no wrong leaning. The deciding contacts were never tracked, so it is reported, not forced |
| Rotterdam 0:22 | near | leans near 0.13 | leans near 0.09 | phantom far hits (24869, 24941); the near lob in a track gap | right team in both; 1.3's reason is still "fell on the hitter's side", because 24941 turns (93°), so the path test keeps it |
| Rotterdam 0:21 | far | leans near 0.12 (wrong) | leans near 0.09 (wrong) | the first near bounce (8951) and the last one (9054) are in track gaps; the near player's hit is typed "other" | nothing can: the deciding contacts were not seen |
| Kuwait 0:27 | far | Can't tell | Can't tell | the near left player's volley (4009–4011) is logged as "net" and "other" (wrist 0.62–0.70 box heights from the ball); after the point (the near bounce at 4019) the log has two "hits" by the near right player (a touch at 4024, and at 4042 the ball's bounce at the net beside him), and the rules judge from the last | **not fixed:** no measurement on dev separates 4042 from a real hit (3 of 4 dev racket contacts with the floor's down-to-up flip are real hits; the slowest labelled dev hit leaves at 0.031 box heights per frame, 4042 at 0.029). A rule that read it differently would be a rule for this clip |
| Kuwait 0:33 | not sure | Can't tell | Can't tell (not called, no leaning) | a player collecting the ball after the point is logged as his hit | (fine) |

**Your hypotheses:** (1) no: a hit's side is its player's court slot (from where the feet stand), not the ball's
floor pixel. (2) yes: on Kuwait 0:27 and 0:33, and far more often the ball passing a player in the picture. (3)
missed, yes (track gaps); after the log's end, never in these 8. (4) yes, the fence after a bounce (rule 12); it
decides none of the 8.

**Who hit and where it landed, right and wrong** (before and after are the same: version 1.3 changes no hitter or
side):

| Measured on | Hits: right team / wrong | Hits: right player / wrong | Logged hits that are not hits | Floor contacts: right side / wrong | Logged floor contacts that are not bounces |
| --- | --- | --- | --- | --- | --- |
| The 5 labelled dev rallies, against the labels | 13 / 0 | 13 / 0 | 6 of 19 (no labelled hit) | 9 / 0 | 9 of 19 (no labelled floor) |
| The 8 tables, by eye | 8 / 0 | 6 / 0 (where the crops show the player) | 7 | 12 / 0 | 3 |

## Item 3: the point, version 1.3 (docs/point_calls_v1_3.md)

- **The rules** are FIP's Regulations (revision 1 January 2017), which the LTA publishes at your link. I read the PDF's
  text from its compressed streams, since no PDF reader is installed. Three of its numbers differ from the brief's
  and the code cites the PDF's: the second bounce is **13(b)**; walls and fence after the bounce are **12**; the
  hitter's own glass is in **13(e)**'s words. The rest match: 13(j), 13(e), 13(f), 13(h), 13(i), 15(a), 13(c).
- **What version 1.3 changes:** the fence after a bounce is in play (rule 12), and a bounce back on the hitter's
  side is read as a return the log does not have. It **sets aside contacts that are not real**: where the ball's
  path does not change (on dev, 10 such contacts, none labelled) and the picture's top edge (3 on dev, none
  labelled). It computes **P(real) from p, calibrated on dev** (0.14 to 0.80). Who hit and where it landed are the
  log's own.
- **It can never call a point at 0.90 on this pipeline's contacts:** the most a contact carries is 0.80, so two
  contacts give at most 0.64. That is what the dev labels say.
- **Tests:** `tests/test_calls_v1_3.py`, 29 tests. They cover one synthetic rally per rule and per allowed case (the
  hitter's own glass then over the net; the fence after a bounce; the net then the hitter's own floor; two bounces
  with the glass between; a hit between two bounces; a high ball at the net hit by a near player; the other side's
  glass or fence first; a player touched; a return not seen), plus the path test, the top edge, P(real), the call
  only at the threshold, and every field but the point's equal to 1.1's on all 46 frozen logs. **1.3 twins** of 1.1's
  ten point tests sit beside them. Three mutants (a side flipped, the "no hit between" check dropped, a wall's side
  ignored) each fail them (`data/scratch_s/mutants_v13.py`).
- **Where it lives:** `src/padel/events/calls_v1_3.py`, `results_v1_3/rallies/` (46 logs) and
  `scripts/calls_versions.py --check`, which rebuilds 1.0, 1.1 and 1.3. 1.0 and 1.1 equal their stored logs; 1.3
  equals 1.1 in every field but the point's, and no racket contact's player, team or side differs. `calls_v1_1.py`,
  `hits_v1_2.py`, results/ and results_v1_1/ are untouched.

**The scorer's point-call figures (12 eval points with a labelled winner), scored once:**

| | Version 1.0 | Version 1.1 | Version 1.3 |
| --- | ---: | ---: | ---: |
| Called right / wrong | 0 / 0 | 0 / 0 | 0 / 0 |
| Leans right / wrong | 4 / 8 (11 at the 0.00 default) | 6 / 1 | 6 / 1 |
| No call | 0 | 5 | 5 |

On the 5 labelled dev rallies, versions 1.1 and 1.3 each lean on 3 (1 right, 2 wrong), with 2 no calls; version
1.0 leaned on 4 (3 right, all at the 0.00 default). Every figure of `score_eval.py` equals version 1.1's apart from
meta. **Note:** not a clean held-out test, because session P looked at the 12 eval endings by eye before 1.3 was
written. None of your five clips is an eval rally.

**The default decision:** your rule was copied into decisions.md before eval was scored. (1) **fails on Kuwait
0:27** (Can't tell, not the far team). Rotterdam 0:22 is right; Rotterdam 0:28 and 0:21 had their deciding
contacts in track gaps, so they are reported, not forced. (2) holds. (3) holds. **Version 1.1 stays the page's and
the app's point call, and 1.3 stays beside it.** Across all 62 rallies (Rotterdam's 46, Kuwait's 7, the sample's
9), 1.3 changes 6 answers: 4 leanings become no calls and 2 switch side; no labelled rally is among them.

## Item 4: the page and the app on the default (version 1.1)

- **Nothing the pipeline reports changes on the page:** the default is still 1.1. `refresh_display.py` now reads
  `DEFAULT_CALLS_VERSION`, and rebuilding the 8 clips into a scratch copy gives **all 25 page-data files
  byte-identical** (`data/scratch_s/page_rebuild_check.py`). With 1.3 instead, only the 8 events.json files would
  change, in the point's fields; every overlay.json and scouting.json would stay byte-identical. go_live's reference,
  the app's runs and the sample match keep version 1.1's calls.
- **Who won, said plainly:** the point card reads "● Far team", then "Leans · 0.17 · Double bounce, near side" (or
  "Called · 0.94 · …"; a leaning is never shown as called), or "Can't tell" with the missing piece. The rule is in a
  few words: "Double bounce, near side", "Into the net", "Hit their glass before bouncing", "Fell on the hitter's
  side", "Hit their own fence", "Hit a player". Its ⓘ gives the chain, for example "Last hit: Far team, right,
  0:14; then off the fence, near side, 0:15. Called only at 0.90 or above." The feed's point message and the
  video's tag say the same in one line, at the deciding contact's time; before, it sat at the rally log's end, up to
  5 s later.
- **Words:** the first screen is 44 words on eval 20 and 48 on Kuwait 0:27, the same as after session Q. The whole
  page is longer because the player cards are back.
- **Advanced, "About the calls":** names version 1.3 beside 1.1, with a link to point_calls_v1_3.md.
- **Tests changed to the new design:** the page test's point checks in `checkEventList`, `checkDrawnWords` and
  `checkSummary`. They now check the team, the call or leaning and the rule's words, read independently from each
  clip's events.json, plus the point at its deciding contact's frame, a leaning never shown as called, and the chain.
  Four mutants each fail them.

## Item 5: every rally of a run opens (started 17:06, inside the 5 h 30 window)

- **The rule, app runs only:** `build_demo.py --every-rally` makes a clip page for every live shot with a rally
  log, in time order, named `upload_shot_<n>` as before. `run_clip.py`'s demo stage passes the flag. `run_video.py`,
  the demo's rule of the 3 longest and the 8 samples are unchanged, and the stored files are byte-identical.
- **The 3-minute run again** (session Q's lossless cut, read in place, through the local app on 8010): run
  767f0f725cd7f030, **1,677 s** (Q's: 1,700 s), **9 rallies and 9 clip pages** (before: 3). Its event log equals Q's
  run's in every field but meta (the commit and the time; "dirty", since it started a minute before item 5's commit
  with the same code uncommitted). **"Team not named": 0** (3 before). The sample match now reads: dark shirts lean on
  5, light shirts on 1, Can't tell 3.
- **Cost on the 3-minute run:** the demo stage 57.5 s (was 22.5), page data 2.6 s (1.6), overlay videos 44.6 s (18.5):
  **62 s more** in total. **Page data 10.4 MB (4.6), videos 102.5 MB (44.3)**: about 1 MB of page data and 6 to 15 MB
  of video (the clip plus its overlay download) per extra rally.
- **The whole-rally fit** keeps its 15-minute limit per rally and goes longest first (`run_fit.fit_order`). On the 9:
  **it reached all 9** in 3,641 s (17:38 to 18:38): 7 with every chain, 2 stopped at the limit (rally 8: 3 of 5
  chains, rally 17: 6 of 7); all 9 show it. The sample was copied again with it (ed583ec): only each rally's fit
  block changed, and rally 10's serve line, which reads the fit's points.
- **Hosted mode** keeps its limits (60 s, 300 MB, the daily cap), and its 24-hour clean-up deletes a run's folder
  whole, so the new pages go with it. The no-clip message now names the rule it reads.
- **The sample, rebuilt:** copied into `demo/matches/rotterdam_3min/` by `data/scratch_s/make_sample.py` (Q's,
  copied), every file under 25 MiB (largest 8.4 MB).
- **Tests:** new: `every_rally_shots` (`tests/test_viz_clips.py`) and the fit's order (`tests/test_run_clip.py`).
  **Changed to the new rule:** `test_the_fallback_is_on_in_the_apps_runs_and_off_in_run_videos_default`
  (`tests/test_court_fallback.py`: the app's demo stage now has `--every-rally`, run_video.py's does not), and
  `test_every_sample_match_file_the_page_fetches_exists_and_parses` (`tests/test_demo_page.py`: a page for every
  rally of the log; before, a subset, which was the "3 clips" rule). The page test's match checks were already
  data-driven: every rally of the log, its clip page, and the team on the strip equal to the page's own (from its
  overlay), on all 9.

## Item 6: export, checks, docs and stills

- **Export:** `scripts/export_site.py --out dist/site_s --serve-check --port 8011`, then swapped in as **dist/site**,
  with session Q's site kept as **dist/site_before_s**. Exported again after the fit was copied into the sample; that
  second export replaced the first, and only the sample's 9 overlay files and rally 10's events differ between them.
  **98 files, 156.8 MB, the largest 13.2 MB** (all under 25 MiB; under 1,000 files); 99 URLs served and fetched. Against Q's site (`data/scratch_s/compare_sites.py`):
  **all 41 page-data files, videos and stills of the 8 samples are byte-identical**. Only app.js, index.html and
  style.css differ, plus the sample match: its clips.json, event log and index entry; its 3 old clips in meta (and
  Q's finished-fit block, see item 5); 6 new clips. Nothing under demo/data/ changed since 9468464.
- **Checks (all passed):**
  - **Fingerprint:** 865 files, 0 changed or missing, 0 new, after every item.
  - **`scripts/calls_versions.py --check`:** versions 1.0, 1.1 and 1.3 each rebuild their 46 stored logs; 1.1 equals
    the frozen logs but for the calls; 1.3 equals 1.1 but for the point's fields.
  - **The whole suite: 737 pass** (706 after session Q), at the end too.
  - **`scripts/go_live.py http://127.0.0.1:8010 --dry-run`** against hosted mode **passed on the first try**:
    hosted mode with the YouTube box (another site refused), the 61 s upload refused before anything runs, the home
    page with no console error and 9 samples, samples 20 and 18 with every panel drawn, dev 80's cut uploaded and
    run (300 s) with every panel drawn, **55 of the Mac's 55 log events within 2 frames, the calls the same on 9 of
    9**, and "YouTube from the hosted app: works". It changed no repo file.
  - **No console error** (session Q's sweep, copied, at 1280 x 800 and 390 x 844): the demo (the front, the 8 clips,
    the sample match; a strip click opens another of its rallies) 20 page loads; the local app (home, the 8 samples,
    the sample match, the 9-rally run's page) 22; the hosted app (home, the 8 samples, the sample match, go_live's
    run) 22; each of the sample's 9 rallies, before and after its fit was copied, 18 and 20 (with the final site's
    front): **102 page loads, 0 errors**. No progress-page load this time: no run was in progress during a sweep.
  - **Nothing left running:** the local and hosted apps on 8010, every site server on 8011, both runs' fits
    (finished) and every browser are stopped; 8010 and 8011 are free. Your 8003 app and 8030 demo were never
    touched. Free space at the end: 11 GiB.
- **Docs:** README section 7 has the point call's eval figures for versions 1.0, 1.1 and 1.3 side by side, with the
  note (and a line in the top table); LIMITATIONS gained two dated entries (what 1.3 reads and cannot; the app run's
  page for every rally); nothing removed. The demo's README and section 5 describe the point card and the players'
  cards.
- **Stills, 1920 x 1080, `demo/qa/s/deck/`:** `1_home.png` (the app's home, hosted mode, the sample match first),
  `2_match_summary.png` (the sample match: all 9 blocks with their team), `3_eval20_live_feed.png`,
  `4_flight_side_view.png`, `5_players.png` (the four cards), and `6_point_call.png` (Kuwait 0:27 at its end: "Can't
  tell · Nothing logged after the last hit" and the feed's last lines). Version 1.3 fixes none of your clear clips
  on the page (it is not the default), so the still shows Kuwait 0:27 as it is.

## Left for me

1. **Send the report and the six stills** (`demo/qa/s/deck/`: 1_home.png, 2_match_summary.png,
   3_eval20_live_feed.png, 4_flight_side_view.png, 5_players.png, 6_point_call.png).
2. **Restart your local app (8003) and the demo (8030) to see the changes:** the players' cards, the point card,
   and the sample match with all 9 rallies opening. Nothing of yours on 8003 or 8030 was touched.
3. **Deploy, then go_live, then upload dist/site to Cloudflare Pages:**
   `cd ~/Computer_vision_test && ~/.venvs/modal/bin/modal deploy deploy/modal_app.py` (this session changed the
   app's page builder, the fit's order, a message and the viewer's script); then
   `~/.venvs/padel-cv/bin/python scripts/go_live.py <the app's link>` (it passed its dry run here on the first
   try; if it ever stops on "video_lit", run it again, as session Q found); then upload `dist/site/` (98 files,
   157 MB, none over 25 MiB; after go_live's re-export, the same files with the app's link set).
4. **The deck, then final_links.py:** the deck with the page's link, go_live's last lines and the six stills, as a
   PDF (under 20 MB); then `~/.venvs/padel-cv/bin/python scripts/final_links.py --page <the page link> --deck <the
   PDF>` (`--dry-run` first).
5. **Push main only** (`git push origin main`; never `--all`, `--mirror` or `backup-before-rewrite`; main is now
   about 200 commits ahead of the last fetched `origin/main`), then make the repository public.
6. **Local folders you can delete** (all gitignored): `dist/site_before_q` (0.09 GB), `dist/site_before_s` (0.12
   GB), `data/scratch_q/` (2.2 GB), `data/scratch_s/` (1.2 GB: the 9-rally run, the hosted test runs, my scripts),
   and `demo/qa/q/` (0.05 GB) and `demo/qa/s/` (0.02 GB) once the deck is done. Free space now: 11 GiB.

**A decision for you, if you want 1.3 on the page anyway:** set `DEFAULT_CALLS_VERSION = "1.3"` in
`src/padel/events/calls_v1_3.py` and run `scripts/refresh_display.py`. Only the 8 events.json files' point fields
change (checked in a scratch copy). The default rule kept 1.1 because of Kuwait 0:27. A second measured option,
not taken: requiring the ball to be tracked between the contacts a rule reads would turn the wrong leanings on
Rotterdam 0:21 and dev 50 into Can't tell, but also dev 80's right one (decisions.md, item 3).
