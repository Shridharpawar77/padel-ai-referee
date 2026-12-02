# Day 2 report, session C3 (the ball's flight in 3D)

Wednesday 2 Dec 2026, from 11:20 (UTC+4). Plan: `~/padel-overnight/overnight-C3.md`.
Decisions with reasons: `docs/decisions.md` (section "2026-12-02, session C3").
Failures and assumptions: `LIMITATIONS.md` (entries dated 2026-12-02, session C3).

No labels exist yet, so **nothing below is an accuracy number**. Every
"what I saw" is my own look at dev shots, for development only.

## Status

| # | Item | Status | Main outputs |
| --- | --- | --- | --- |
| 1 | The flight model and fit | done | `src/padel/ball/flight.py`, `contact_fit.py`, `flight_shot.py`; `scripts/fit_flights.py`; `data/derived/events/flights/` (46 shots) |
| 2 | Reflections | done; few found (7 over 46 shots), see below | `src/padel/ball/reflections.py`, `data/qa/events/c3/reflections_*` |
| 3 | Better ball track, hits and landing points | done | `data/derived/events/flight_tracks/`, contacts with `flight` beside C2, `src/padel/events/flight_contacts.py` |
| 4 | Serves | done; 13 of 46 shots get a serve (C2: 43) | `src/padel/events/serve_calls.py`, rally logs |
| 5 | Wire it in | done | rally logs rebuilt and validated; `build_review.py` runs the flight stage (run once, 44 clips, timing ok); `docs/results/speed.md` |
| 6 | Look at dev shots | done | `data/qa/events/c3/flights_shot_{030,032,080}.mp4`, `flights_views_shot_*.png`, `docs/results/flight_sanity_dev.md` |
| 7 | Report and finish | in progress | |
