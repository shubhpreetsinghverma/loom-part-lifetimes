"""The cheapest day to change a part: cost of every change age, for each part and supplier, with a range."""
from math import gamma

import numpy as np
import pandas as pd
from lifelines import WeibullFitter

from survival import GROUPS, cost_per_day, km_by_day, load_costs, load_parts

AGES = np.arange(20, 301)


def resampled_costs(parts, planned, failure, looms, repeats=1000, seed=5):
    """Cost curves of `repeats` made-up mills, each built from 40 looms drawn at random from the real 40.

    Whole looms are drawn, because parts from the same loom share its speed and hall.
    """
    rng = np.random.default_rng(seed)
    by_loom = [parts.loc[parts["loom"] == loom, ["days", "failed"]].to_numpy() for loom in looms]
    curves = np.empty((repeats, len(AGES)))
    for i in range(repeats):
        sample = np.vstack([by_loom[k] for k in rng.integers(0, len(looms), len(looms))])
        curves[i] = cost_per_day(km_by_day(sample[:, 0], sample[:, 1]), planned, failure, AGES)
    return curves


def near_best(cost, allow=1.10):
    """The unbroken stretch of ages around the best one where the cost stays within 10% of the lowest."""
    too_high = np.flatnonzero(cost > cost.min() * allow)
    best = cost.argmin()
    first = too_high[too_high < best].max(initial=-1) + 1
    last = too_high[too_high > best].min(initial=len(cost)) - 1
    return AGES[first], AGES[last]


def study(parts, repeats=1000):
    """Best change age for each part and supplier. Returns a table and the curves behind it."""
    costs, looms = load_costs(), sorted(parts["loom"].unique())
    rows, curves = [], {}
    for part, supplier in GROUPS:
        group = parts[(parts["part"] == part) & (parts["supplier"] == supplier)]
        planned, failure = costs.loc[part]
        survival = km_by_day(group["days"], group["failed"])
        cost = cost_per_day(survival, planned, failure, AGES)
        many = resampled_costs(group, planned, failure, looms, repeats)
        average = many.mean(axis=0)
        best = AGES[many.argmin(axis=1)]
        weibull = WeibullFitter().fit(group["days"].clip(lower=0.5), group["failed"])
        smooth = cost_per_day(weibull.predict(np.arange(401)).to_numpy(), planned, failure, AGES)
        pick = int(AGES[average.argmin()])
        flat = near_best(average)
        at = lambda age: float(average[np.clip(age, AGES[0], AGES[-1]) - AGES[0]])
        never = failure / (weibull.lambda_ * gamma(1 + 1 / weibull.rho_))
        both = (average / average.min() + smooth / smooth.min()) / 2
        weeks = np.arange(3, 43)
        board = int(weeks[both[weeks * 7 - AGES[0]].argmin()])
        rows.append({"part": part, "supplier": supplier, "best_age": pick,
                     "range_low": int(np.percentile(best, 2.5)), "range_high": int(np.percentile(best, 97.5)),
                     "flat_from": int(flat[0]), "flat_to": int(flat[1]),
                     "raw_km_best_age": int(AGES[cost.argmin()]), "weibull_best_age": int(AGES[smooth.argmin()]),
                     "board_weeks": board, "cost_at_board_age": at(board * 7),
                     "cost_per_day": at(pick), "cost_60": at(60), "cost_90": at(90), "cost_120": at(120),
                     "extra_if_30_days_early_%": 100 * (at(pick - 30) / at(pick) - 1),
                     "extra_if_30_days_late_%": 100 * (at(pick + 30) / at(pick) - 1),
                     "cost_if_never_planned": never, "weibull_shape": weibull.rho_})
        curves[(part, supplier)] = {"km": cost, "average": average, "weibull": smooth,
                                    "low": np.percentile(many, 2.5, axis=0), "high": np.percentile(many, 97.5, axis=0)}
    return pd.DataFrame(rows), curves


def buyer_question(parts, discount=0.18, repeats=1000):
    """Is Rudrani cheaper once its shorter life is counted?

    The purchase price is not in the kit. So I take the best possible case for Rudrani: the whole cost of a
    planned change is the price of the part, and all of it is 18% lower. The same rupees come off a failure.
    """
    costs, looms, rows = load_costs(), sorted(parts["loom"].unique()), []
    for part in ("Picker", "Shuttle box"):
        planned, failure = costs.loc[part]
        off = discount * planned
        group = {s: parts[(parts["part"] == part) & (parts["supplier"] == s)] for s in ("Suvarna", "Rudrani")}
        cost = lambda s, less=0.0: cost_per_day(km_by_day(group[s]["days"], group[s]["failed"]), planned - less, failure - less, AGES).min()
        # the same looms are drawn for both suppliers (same seed), and each draw gets its own best age
        suvarna = resampled_costs(group["Suvarna"], planned, failure, looms, repeats).min(axis=1)
        rudrani = resampled_costs(group["Rudrani"], planned - off, failure - off, looms, repeats).min(axis=1)
        low, high = np.percentile(rudrani / suvarna - 1, [2.5, 97.5])
        rows.append({"part": part, "suvarna_per_day": cost("Suvarna"), "rudrani_per_day": cost("Rudrani"),
                     "rudrani_per_day_18%_off": cost("Rudrani", off),
                     "rudrani_18%_off_costs_more_%": 100 * (cost("Rudrani", off) / cost("Suvarna") - 1), "low_%": 100 * low, "high_%": 100 * high,
                     "discount_needed_%": next((d for d in range(0, 101) if cost("Rudrani", d / 100 * planned) <= cost("Suvarna")), np.nan)})
    return pd.DataFrame(rows)


if __name__ == "__main__":
    for name, today in (("all records", "2026-11-29"), ("as known on 31 December 2025", "2025-12-31")):
        print(name); print(study(load_parts(pd.Timestamp(today)))[0].round(1).T.to_string(), "\n")
