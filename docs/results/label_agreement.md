# How consistent the labels are: two review passes over the same rallies

First pass: still pictures only (`~/padel-overnight/review_backup/answers_first_pass.json`); second pass: with the 1.5 s lead-up video (`data/review/answers.json`). Both answered the same proposals. **Every score in the project uses the second pass.** Compared: the rallies finished in both passes (6: shots 7, 18, 20, 34, 65, 84).

Neither pass added a missed bounce; they were all added in the second look (3 Dec, after the first eval score: `second_look.md`), which this comparison does not cover.

## Contacts

- With every contact: raw agreement 38.1%, Cohen's kappa 0.2992 (n=218).
- **Rule change, not a disagreement:** first-pass "other" against second-pass "not a contact": 61 contacts (in the first pass a ball in the air was often typed O; in the second it is X, and O means only "can't tell").
- Without those: raw agreement 52.9%, kappa 0.4112 (n=157).
- In/out on contacts both passes call floor: agreement 92.3% (n=26).

Per rally:

| Shot | Split | Contacts | Raw agreement | Kappa | Rule-change contacts |
| --- | --- | --- | --- | --- | --- |
| 7 | dev | 3 | 0.0% | 0.0 | 2 |
| 18 | eval | 75 | 42.7% | 0.3465 | 19 |
| 20 | eval | 73 | 43.8% | 0.3557 | 20 |
| 34 | dev | 15 | 26.7% | 0.175 | 5 |
| 65 | eval | 30 | 36.7% | 0.2857 | 10 |
| 84 | eval | 22 | 18.2% | 0.1061 | 5 |

Confusion (first pass | second pass: contacts):

| First | Second | n |
| --- | --- | --- |
| floor | floor | 26 |
| floor | glass | 3 |
| floor | none | 12 |
| glass | glass | 11 |
| glass | none | 11 |
| glass | other | 1 |
| mesh | none | 9 |
| net | floor | 1 |
| net | none | 5 |
| none | none | 2 |
| none | other | 1 |
| none | racket | 3 |
| other | floor | 6 |
| other | glass | 3 |
| other | none | 61 |
| other | other | 1 |
| other | racket | 1 |
| player | player | 1 |
| racket | glass | 2 |
| racket | net | 1 |
| racket | none | 14 |
| racket | other | 1 |
| racket | racket | 42 |

## Rallies

- Start frame: median difference 18.0, largest 435 (n=6).
- End frame: median difference 0.0, largest 3 (n=6).
- Winner the same in 6 of 6; end reason in 4 of 6; serve seen or not in 6 of 6.
- Added misses: 0 in the first pass, 0 in the second, 0 in both within 3 frames.

Rallies answered in the first pass but not finished in both: rally:41, rally:47.
