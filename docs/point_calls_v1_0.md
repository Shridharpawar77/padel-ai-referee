# Point calls, version 1.0 (the frozen pipeline): why they abstain at 0.00

Session J, written before version 1.1 changed anything. One line per rally with a log: Rotterdam's frozen logs
(`results/rallies/`, dev and eval) and the Kuwait run's (`data/runs/kuwait_2026/`, not in git). Made by
`scripts/point_calls.py --out`. "Overruled" means racket hits followed the contact the rules read as
point-ending. P(side) is the probability that a floor contact is on its logged side of the net, from its in/out
call's court point and sigma.

## Why

- **Why 0.00 with a leaning.** `padel.events.rally.rally_outcome` reads the contacts from the first racket hit and
  stops at the first one its rules call point-ending. On 47 of these 53 rallies (16 of the 19 eval logs) that
  contact came early in the rally (eval 20: frame 6163, clip frame 486, read as "ball fell on the hitter's own
  side"), and racket hits followed, so `padel.events.rally_builder.overrule_if_play_continues` made the outcome
  abstain with **confidence 0.0** but kept the overruled verdict's `winner_if_called`. The page's leaning
  (`padel.viz.events_data.leaning`) reads that field, so "abstained 0.00, leans NEAR WINS" is the winner of a
  verdict the rally itself had already contradicted, not a reading of how it ended.
- **Why the double bounce never fires at the end (eval 20: 1065 and 1105; eval 67: 708, 730 and 752, clip
  frames).** The rules never reach the end: they return at the first verdict, and nothing after it is judged.
  Judged from the last hit, eval 67 would fire (hit far, bounces near, 22 frames apart). Eval 20 would still not
  fire under version 1.0's own double-bounce rule: it counts bounces only on the side that did not hit, and the
  last hit (6681) is logged on the near side, the same side as the two bounces (6742, 6782; a far bounce at 6685
  comes between). Padel's rule does not depend on who hit: two bounces in a row on one side lose the point for
  that side.
- **Why the serve "leans FAULT" at 0.00 (eval 20).** `padel.events.serve.serve_verdict` sets the verdict's
  confidence to 0.0 when a check was not seen (here the serve's bounce, "lands in box"), but its p stays the
  product of the seen checks (below the waist, p 0.37), so the page showed a FAULT leaning from one unsure check.

## Every rally

| Rally | Shot | Version 1.0 point call (rule; overruled?) | Last racket hit (who, side, frame) | Typed contacts after it (kind, side, frame, p, P(side)) |
| --- | --- | --- | --- | --- |
| Rotterdam dev | 2 | abstained, leans near 0.00 (other; overruled: play went on after frame 499) | team_A_right, far, 986 | none |
| Rotterdam dev | 7 | no call (no contact decides the point) | none | none |
| Rotterdam dev | 9 | abstained, leans far 0.00 (other; overruled: play went on after frame 1562) | team_B_right, far, 1650 | floor near 1667 (p 0.37 P(side) 1.00); net - 1704 (p 0.40); net far 1716 (p 0.34); mesh far 1859 (p 0.28) |
| Rotterdam dev | 11 | abstained, leans near 0.00 (other; overruled: play went on after frame 1987) | team_B_right, far, 2230 | none |
| Rotterdam dev | 12 | abstained, leans near 0.00 (double_bounce; overruled: play went on after frame 2491) | team_B_right, far, 2564 | glass far 2590 (p 0.35); floor near 2623 (p 0.17 P(side) 1.00); floor near 2638 (p 0.31 P(side) 1.00); player near 2710 (p 0.49); glass near 2736 (p 0.47); glass near 2743 (p 0.43); glass near 2748 (p 0.44); glass near 2753 (p 0.35); glass near 2766 (p 0.31) |
| Rotterdam dev | 14 | abstained, leans far 0.00 (other; overruled: play went on after frame 2865) | team_B_right, far, 3054 | glass far 3060 (p 0.44) |
| Rotterdam eval | 16 | no call (no contact decides the point) | team_B_right, far, 3816 | glass far 3826 (p 0.39); floor near 3850 (p 0.32 P(side) 1.00) |
| Rotterdam eval | 18 | abstained, leans near 0.00 (other; overruled: play went on after frame 4090) | team_A_left, far, 4846 | floor near 4857 (p 0.06 P(side) 1.00); glass near 4877 (p 0.53); glass near 4881 (p 0.43); floor near 4890 (p 0.16 P(side) 1.00); glass near 4959 (p 0.44); floor near 4993 (p 0.35 P(side) 1.00); floor near 5013 (p 0.39 P(side) 1.00); floor near 5026 (p 0.41 P(side) 1.00) |
| Rotterdam eval | 19 | abstained, leans near 0.00 (other; overruled: play went on after frame 5502) | team_B_right, near, 5667 | none |
| Rotterdam eval | 20 | abstained, leans near 0.00 (other; overruled: play went on after frame 6163) | team_B_right, near, 6681 | floor far 6685 (p 0.19 P(side) 1.00); floor near 6742 (p 0.33 P(side) 1.00); floor near 6782 (p 0.52 P(side) 1.00) |
| Rotterdam eval | 21 | no call (no contact decides the point) | none | none |
| Rotterdam straddle | 23 | abstained, leans far 0.00 (other; overruled: play went on after frame 7047) | team_A_left, far, 7276 | floor near 7284 (p 0.59 P(side) 1.00); floor far 7313 (p 0.47 P(side) 1.00); glass far 7334 (p 0.30); floor near 7371 (p 0.30 P(side) 1.00); floor near 7402 (p 0.42 P(side) 1.00); glass near 7439 (p 0.20) |
| Rotterdam dev | 25 | abstained, leans near 0.00 (other; overruled: play went on after frame 7532) | team_A_left, far, 7838 | floor near 7870 (p 0.35 P(side) 1.00); floor near 7887 (p 0.58 P(side) 1.00); floor near 7913 (p 0.43 P(side) 1.00); floor near 7945 (p 0.49 P(side) 1.00); floor near 7966 (p 0.46 P(side) 1.00) |
| Rotterdam dev | 27 | abstained, leans near 0.00 (wall_first; overruled: play went on after frame 8197) | team_A_left, near, 8259 | none |
| Rotterdam dev | 30 | abstained, leans far 0.00 (wall_first; overruled: play went on after frame 8676) | team_B_left, far, 8938 | mesh near 8956 (p 0.43); floor near 9024 (p 0.56 P(side) 1.00); glass near 9088 (p 0.30) |
| Rotterdam dev | 32 | abstained, leans far 0.00 (double_bounce; overruled: play went on after frame 9453) | team_B_right, near, 9859 | floor near 9862 (p 0.57 P(side) 1.00); glass far 9918 (p 0.30) |
| Rotterdam dev | 34 | abstained, leans near 0.00 (other; overruled: play went on after frame 10101) | team_A_left, far, 10331 | none |
| Rotterdam dev | 37 | abstained, leans far 0.00 (player_hit; overruled: play went on after frame 10565) | team_B_left, near, 10645 | mesh near 10665 (p 0.32); net - 10673 (p 0.21); floor far 10694 (p 0.41 P(side) 1.00); floor near 10736 (p 0.27 P(side) 1.00); mesh near 10757 (p 0.23); floor near 10762 (p 0.30 P(side) 1.00) |
| Rotterdam eval | 39 | abstained, leans near 0.00 (other; overruled: play went on after frame 10952) | team_B_left, far, 11337 | floor near 11369 (p 0.42 P(side) 1.00); floor far 11382 (p 0.40 P(side) 1.00) |
| Rotterdam eval | 41 | abstained, leans far 0.00 (wall_first; overruled: play went on after frame 11622) | team_B_left, far, 11980 | floor near 11998 (p 0.43 P(side) 1.00); glass far 12070 (p 0.20); glass near 12102 (p 0.23); player near 12124 (p 0.42); net - 12128 (p 0.38); floor near 12167 (p 0.52 P(side) 1.00); glass near 12179 (p 0.40); floor near 12193 (p 0.33 P(side) 1.00); glass near 12217 (p 0.57); glass near 12232 (p 0.38); glass near 12239 (p 0.40); glass near 12243 (p 0.44) |
| Rotterdam eval | 43 | abstained, leans near 0.00 (other; overruled: play went on after frame 12402) | team_B_right, far, 12812 | mesh far 12850 (p 0.25); glass far 12856 (p 0.32); player far 12870 (p 0.45); floor near 12886 (p 0.48 P(side) 1.00) |
| Rotterdam eval | 45 | abstained, leans near 0.00 (other; overruled: play went on after frame 13073) | team_B_right, far, 13160 | none |
| Rotterdam eval | 47 | abstained, leans far 0.00 (other; overruled: play went on after frame 13432) | team_B_left, far, 14151 | mesh near 14193 (p 0.22); floor near 14213 (p 0.49 P(side) 1.00); floor near 14233 (p 0.40 P(side) 1.00) |
| Rotterdam straddle | 48 | abstained, leans near 0.00 (other; overruled: play went on after frame 14346) | team_A_right, near, 14720 | none |
| Rotterdam dev | 50 | abstained, leans near 0.00 (other; overruled: play went on after frame 15092) | team_A_left, far, 15098 | floor far 15103 (p 0.31 P(side) 1.00); floor far 15121 (p 0.36 P(side) 1.00); glass far 15134 (p 0.26); glass far 15142 (p 0.43); glass near 15172 (p 0.23); glass near 15191 (p 0.45); floor near 15203 (p 0.58 P(side) 1.00); mesh near 15217 (p 0.60); floor near 15223 (p 0.51 P(side) 1.00) |
| Rotterdam dev | 52 | abstained, leans near 0.00 (other; overruled: play went on after frame 15481) | team_B_right, near, 15642 | floor near 15651 (p 0.55 P(side) 1.00); floor near 15664 (p 0.35 P(side) 0.98) |
| Rotterdam dev | 53 | abstained, leans far 0.00 (net; overruled: play went on after frame 15745) | team_A_right, far, 16013 | none |
| Rotterdam dev | 55 | abstained, leans far 0.06 (other) | team_A_left, near, 16430 | none |
| Rotterdam dev | 57 | abstained, leans far 0.00 (wall_first; overruled: play went on after frame 16676) | team_B_right, far, 16764 | glass far 16836 (p 0.19); mesh far 16840 (p 0.28) |
| Rotterdam dev | 58 | abstained, leans near 0.00 (other; overruled: play went on after frame 17103) | team_B_right, far, 17275 | net - 17331 (p 0.51) |
| Rotterdam dev | 59 | abstained, leans far 0.00 (wall_first; overruled: play went on after frame 17575) | team_A_left, far, 17828 | floor far 17839 (p 0.28 P(side) 1.00); floor near 17853 (p 0.56 P(side) 1.00); floor near 17873 (p 0.20 P(side) 1.00); glass far 17899 (p 0.25); glass far 17903 (p 0.25); glass far 17926 (p 0.20); floor near 17939 (p 0.53 P(side) 1.00); floor near 17969 (p 0.34 P(side) 1.00) |
| Rotterdam eval | 60 | abstained, leans near 0.00 (other; overruled: play went on after frame 18208) | team_A_left, far, 18319 | floor far 18326 (p 0.42 P(side) 1.00); glass far 18359 (p 0.25); glass far 18364 (p 0.23); floor near 18394 (p 0.17 P(side) 1.00) |
| Rotterdam eval | 62 | abstained, leans near 0.00 (other; overruled: play went on after frame 18642) | team_A_right, far, 18939 | floor far 18972 (p 0.41 P(side) 1.00); glass far 18978 (p 0.32); floor far 18984 (p 0.26 P(side) 1.00) |
| Rotterdam eval | 63 | abstained, leans near 0.68 (player_hit) | none | none |
| Rotterdam eval | 65 | abstained, leans near 0.00 (other; overruled: play went on after frame 19482) | team_A_right, far, 19625 | floor near 19754 (p 0.41 P(side) 1.00) |
| Rotterdam eval | 67 | abstained, leans near 0.00 (other; overruled: play went on after frame 20012) | team_A_right, far, 20526 | floor near 20547 (p 0.43 P(side) 1.00); floor near 20569 (p 0.70 P(side) 1.00); floor near 20591 (p 0.60 P(side) 1.00) |
| Rotterdam straddle | 70 | abstained, leans near 0.00 (other; overruled: play went on after frame 21287) | team_A_right, far, 21588 | floor far 21594 (p 0.35 P(side) 1.00); glass far 21605 (p 0.35); glass far 21611 (p 0.32) |
| Rotterdam dev | 72 | abstained, leans near 0.00 (other; overruled: play went on after frame 21964) | team_B_left, far, 22210 | none |
| Rotterdam dev | 73 | abstained, leans far 0.00 (wall_first; overruled: play went on after frame 22427) | team_B_right, far, 22656 | floor near 22664 (p 0.13 P(side) 1.00); mesh near 22679 (p 0.19); mesh near 22694 (p 0.42) |
| Rotterdam dev | 75 | abstained, leans far 0.00 (other; overruled: play went on after frame 22999) | team_A_left, near, 23408 | none |
| Rotterdam dev | 77 | abstained, leans near 0.00 (other; overruled: play went on after frame 23591) | team_A_right, near, 23797 | floor near 23844 (p 0.39 P(side) 1.00); floor near 23860 (p 0.67 P(side) 1.00) |
| Rotterdam dev | 79 | abstained, leans near 0.00 (other; overruled: play went on after frame 24182) | team_A_right, far, 24303 | floor near 24343 (p 0.31 P(side) 1.00); floor near 24361 (p 0.45 P(side) 1.00); glass near 24388 (p 0.39) |
| Rotterdam dev | 80 | abstained, leans near 0.00 (other; overruled: play went on after frame 24613) | team_A_left, far, 24941 | floor far 24988 (p 0.43 P(side) 1.00); net - 24998 (p 0.43); mesh near 25042 (p 0.17); net - 25048 (p 0.22); floor near 25052 (p 0.48 P(side) 1.00); glass near 25062 (p 0.30) |
| Rotterdam straddle | 82 | abstained, leans far 0.00 (other; overruled: play went on after frame 25115) | team_A_left, far, 25265 | glass far 25280 (p 0.29); mesh far 25284 (p 0.29); glass far 25290 (p 0.25); floor far 25310 (p 0.42 P(side) 1.00); mesh far 25332 (p 0.36); floor near 25359 (p 0.56 P(side) 1.00); floor near 25385 (p 0.56 P(side) 1.00); floor near 25402 (p 0.31 P(side) 1.00) |
| Rotterdam eval | 84 | abstained, leans far 0.00 (other; overruled: play went on after frame 25484) | team_B_left, near, 25692 | none |
| Rotterdam eval | 86 | abstained, leans near 0.00 (other; overruled: play went on after frame 25871) | team_A_right, far, 25989 | glass near 26078 (p 0.52); net - 26142 (p 0.26) |
| Kuwait dev | 0 | abstained, leans near 0.00 (other; overruled: play went on after frame 77) | team_A_right, far, 92 | floor near 98 (p 0.35 P(side) 1.00); glass far 123 (p 0.28); glass far 129 (p 0.29); glass far 133 (p 0.23); glass far 137 (p 0.31); glass far 147 (p 0.23); glass far 152 (p 0.27); floor far 159 (p 0.41 P(side) 1.00); glass far 171 (p 0.42); glass far 188 (p 0.33); floor far 197 (p 0.44 P(side) 1.00) |
| Kuwait dev | 3 | abstained, leans near 0.00 (other; overruled: play went on after frame 775) | team_B_right, near, 1664 | none |
| Kuwait dev | 7 | no call (no contact decides the point) | none | none |
| Kuwait dev | 9 | abstained, leans near 0.00 (other; overruled: play went on after frame 2156) | team_A_right, far, 2712 | none |
| Kuwait straddle | 15 | abstained, leans far 0.00 (other; overruled: play went on after frame 3274) | team_B_right, near, 4042 | none |
| Kuwait eval | 18 | abstained, leans near 0.00 (other; overruled: play went on after frame 4441) | team_B_left, far, 4612 | mesh near 4630 (p 0.22); net - 4675 (p 0.31); floor far 4682 (p 0.48 P(side) 1.00) |
| Kuwait eval | 26 | abstained, leans far 0.00 (wall_first; overruled: play went on after frame 5224) | team_A_right, far, 5370 | floor far 5375 (p 0.14 P(side) 1.00); floor near 5390 (p 0.32 P(side) 1.00) |
