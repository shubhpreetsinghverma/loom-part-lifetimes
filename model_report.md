# Model report: what wears parts out

The full evidence, with code, is in [analysis.ipynb](analysis.ipynb).

## In short

- Half of the Suvarna parts are gone after 181 days, and half of the Rudrani parts after 118 days.
- The vibration reading on day 10 is the best warning sign. With it, the model puts the right part first in 80% of pairs from 2026. Without it, 62%.
- The model is right about survival up to day 120. After that it is too hopeful.

## Middle life: the right way and the wrong way

| Part | Supplier | Middle life (95% range) | Failed parts only | Unfinished parts |
| --- | --- | ---: | ---: | ---: |
| Picker | Rudrani | **105** (96 to 116) | 99 | 10% |
| Picker | Suvarna | **168** (150 to 177) | 157 | 16% |
| Shuttle box | Rudrani | **159** (130 to 181) | 144 | 18% |
| Shuttle box | Suvarna | **219** (192 to 249) | 181 | 28% |

![The right and the wrong curve](figures/right_and_wrong.png)

Dropping the unfinished records always makes the parts look worse, because the records that are dropped are mostly long lives. The more unfinished records a group has, the bigger the error.

## The model

A log-normal survival model with five inputs: supplier, type of part, loom speed, humidity and the day-10 reading. It looks only at parts that lived past day 10, and counts from day 10.

I compared five models on parts fitted in 2025, trained on parts fitted before 2025:

| Model | Ranking (higher is better) | Error, Brier (lower is better) | AIC (lower is better) |
| --- | ---: | ---: | ---: |
| Group curve only, no model | 0.665 | 0.109 | |
| Cox | 0.820 | 0.0781 | |
| Weibull | 0.820 | 0.0776 | 3,055 |
| **Log-normal** | 0.819 | **0.0773** | **3,024** |
| Log-logistic | 0.819 | 0.0774 | 3,031 |
| Survival forest | 0.811 | 0.0814 | |

**Main assumption.** The scores are almost equal, so the assumption decides. Cox and Weibull need each effect to be equally strong at every age. For the vibration reading this is clearly false (p < 0.001). The log-normal model needs something else: a factor makes every life longer or shorter by the same share. Its curve fits the real one within 3 points ([chart](figures/fit_check.png)). But one more unit of vibration cuts life to 0.59 times at low readings and to 0.31 times at high ones, so the share is not really constant.

## Test on 2026

- **Training:** 549 parts fitted before 1 January 2026, as known on 31 December 2025. 76 of them ended in 2026, and the model is not told.
- **Test:** 161 parts fitted from 1 January 2026. 151 were followed past day 10, and 82 of those failed.

| On the 151 test parts | Ranking (95% range) | Error, Brier |
| --- | ---: | ---: |
| Group curve only, no model | 0.62 (0.54 to 0.69) | 0.113 |
| Model without the reading | 0.62 (0.53 to 0.70) | 0.112 |
| **Model with the reading** | **0.80 (0.76 to 0.85)** | **0.075** |

| Share still good at day | 60 | 90 | 120 | 180 |
| --- | ---: | ---: | ---: | ---: |
| Predicted | 93% | 80% | 64% | 38% |
| What happened | 91% | 78% | 61% | 30% |

![Calibration](figures/calibration.png)

At day 180 the prediction is 8 points too high, and for the middle third of the parts 19 points too high. Suvarna pickers in 2026 lasted shorter than in earlier years (143 days against 162 to 179). It may be chance, or something may have changed. I can't tell yet.

## Which factors matter

| Change | Effect on life, with the reading known | Effect without the reading |
| --- | ---: | ---: |
| Day-10 reading 0.5 higher | **-37%** (-39 to -35) | |
| Rudrani, not Suvarna | -22% (-28 to -17) | **-32%** (-37 to -26) |
| Shuttle box, not picker | +23% (+14 to +33) | +33% (+22 to +47) |
| Loom 10 rpm faster | -7% (-9 to -4) | -9% (-12 to -5) |
| Humidity 10 points higher | 0% (-5 to +4) | +3% (-4 to +9) |

The ranges come from redrawing the 40 looms 500 times. I am sure about the reading, the supplier, the type of part and the loom speed. I see no effect of humidity.

**Is the day-10 reading worth collecting?** Yes. The gain in ranking is 0.18 (0.10 to 0.27). In the replay of 2026, one extra line on the board ("2.5 or more: change after 3 weeks") saves about ₹1.65 lakh in 11 months, or ₹490 for each reading.

## Cheapest change age

| Part | Supplier | Best age in days (range) | Cost within 10% of the lowest | 30 days too early | 30 days too late | On the board |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Picker | Rudrani | **67** (40 to 72) | 49 to 73 | +21% | +29% | 10 weeks |
| Picker | Suvarna | **85** (59 to 126) | 63 to 126 | +14% | +6% | 12 weeks |
| Shuttle box | Rudrani | **87** (73 to 212) | 69 to 107 | +24% | +11% | 15 weeks |
| Shuttle box | Suvarna | **147** (127 to 294) | 118 to 300 | +10% | +6% | 21 weeks |

![Cost curves](figures/cost_curves.png)

The best age is the lowest point of the Kaplan-Meier cost curve with all the data. The weeks on the board come from data up to the end of 2025, averaged with a smooth Weibull curve, so that the test on 2026 is fair.

## Replay of 2026

| Policy | Planned changes | Failures | Cost | Saving (95% range) |
| --- | ---: | ---: | ---: | ---: |
| What really happened | 11 | 150 | ₹17.7 lakh | |
| Simple age rule | 240 | 67 | ₹14.6 lakh | 18% (8 to 25) |
| **Age rule + day-10 reading** | 296 | 40 | **₹12.9 lakh** | **27% (20 to 33)** |
| Model rule, its own age for each part | 278 | 33 | ₹11.6 lakh | 35% (27 to 41) |

No week has more than 12 changes. If a failure costs 30% less, the rule in bold still saves 9%. If it costs half, the rule no longer pays.

The replay has to guess when a part *would* have failed if it never failed in the file. So these are estimates, not proof. Every number is in [policy_replay.csv](policy_replay.csv).
