# Data log: part_lives.csv

The file has 710 parts, fitted from 2 January 2023 to 29 November 2026 on 40 looms. **All 710 are used.**

## What I checked

| Check | Found | What I did |
| --- | ---: | --- |
| Repeated part IDs or repeated rows | 0 | Nothing |
| `removed_on` earlier than `fitted_on` | **9** | Swapped the two dates, see below |
| `removed_on` empty | 80 | All 80 say `still running`, so nothing is missing. I count their life up to the last date in the file, 29 November 2026 |
| Gaps in the other columns | 0 | Nothing |
| Impossible ages after the swap | 0 | Lives go from 0 days (fitted on the last day) to 567 days |
| Unknown values in hall, part, supplier or reason | 0 | Nothing |
| A day-10 reading for a part that never reached day 10 | **9** | Kept in the survival curves. The wear model does not use them, see below |
| Loom with more than one speed or hall | 0 | Nothing |

## The nine reversed rows

| Part | Loom | Type | Supplier | In the file: fitted, removed | Corrected: fitted, removed | Life (days) |
| --- | --- | --- | --- | --- | --- | ---: |
| P0041 | L03 | Picker | Rudrani | 2025-10-16, 2025-07-22 | 2025-07-22, 2025-10-16 | 86 |
| P0226 | L14 | Picker | Rudrani | 2024-04-20, 2023-11-28 | 2023-11-28, 2024-04-20 | 144 |
| P0314 | L19 | Picker | Suvarna | 2024-08-08, 2024-05-12 | 2024-05-12, 2024-08-08 | 88 |
| P0325 | L19 | Shuttle box | Rudrani | 2024-10-11, 2024-06-16 | 2024-06-16, 2024-10-11 | 117 |
| P0412 | L24 | Shuttle box | Rudrani | 2024-01-17, 2023-07-06 | 2023-07-06, 2024-01-17 | 195 |
| P0430 | L25 | Picker | Rudrani | 2026-02-25, 2025-09-24 | 2025-09-24, 2026-02-25 | 154 |
| P0450 | L26 | Picker | Suvarna | 2026-08-18, 2026-02-05 | 2026-02-05, 2026-08-18 | 194 |
| P0515 | L30 | Picker | Rudrani | 2025-04-23, 2024-10-08 | 2024-10-08, 2025-04-23 | 197 |
| P0615 | L36 | Picker | Rudrani | 2024-04-13, 2023-10-31 | 2023-10-31, 2024-04-13 | 165 |

**How I know that a swap is right, and not just convenient:** each place on a loom always has one part. After the swap, each of the 630 later parts starts 0 to 2 days after the one before it ended, in the whole mill, with no hole and no overlap. Before the swap, these nine rows left holes of 86 to 197 days.

**Does it matter?** Very little. If I remove the nine rows, the middle life of a Rudrani picker is 103 days and not 105. The other three groups do not change.

## Nine readings that cannot exist

`vibration_day_10` is filled in for P0148, P0171, P0239, P0273, P0442, P0459, P0665 and P0677, which were less than 10 days old on the last day of the file, and for P0510, which broke on day 6. P0510 has the highest reading of all, 11.0.

I don't know where these values come from. They are a warning, though: a model that uses the reading from the day of fitting would be using the future. So the wear model only looks at parts that lived past day 10, and counts their life from there.

## Finished or unfinished

| Reason | Parts | `failed` | Meaning |
| --- | ---: | ---: | --- |
| `failed` | 582 | 1 | Finished life |
| `planned change` | 48 | 0 | Unfinished: a fitter took it out before it failed |
| `still running` | 80 | 0 | Unfinished: not over yet |

## Small things to know

- The file does not say on which day it was made. I use its latest date, 29 November 2026.
- I treat a planned change as "left the study". If the fitter felt that the part was about to break, that is not quite right. In the worst case the middle life of a Suvarna shuttle box falls from 219 to 205 days, and the others by 3 days or less.

`survival.py` does the cleaning, and `tests/test_survival.py` checks these counts.
