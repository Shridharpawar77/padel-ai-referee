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
| 2 | Clips and overlay data | not started | |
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

## Decisions

- **Clip rule as above.** Length is the only ranking key: it favours whole
  exchanges, and cannot be tuned to flatter the output. Ties go to the
  earlier shot.
