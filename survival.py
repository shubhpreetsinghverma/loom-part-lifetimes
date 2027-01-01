"""Cleaning, my own Kaplan-Meier function and the cost formula.

Every other file imports from here, so a number can only be worked out in one way.
"""
from pathlib import Path

import numpy as np
import pandas as pd

DATA = Path(__file__).resolve().parent / "data"
LAST_DAY = pd.Timestamp("2026-11-29")      # the latest date in the file; parts still running are counted up to here
GROUPS = [("Picker", "Rudrani"), ("Picker", "Suvarna"), ("Shuttle box", "Rudrani"), ("Shuttle box", "Suvarna")]


# ---------- cleaning ----------

def load_raw(path=DATA / "part_lives.csv"):
    return pd.read_csv(path, parse_dates=["fitted_on", "removed_on"])


def swap_reversed_dates(df):
    """Put the two dates in the right order where the part was 'removed' before it was fitted."""
    df = df.copy()
    wrong = df["removed_on"] < df["fitted_on"]
    df.loc[wrong, ["fitted_on", "removed_on"]] = df.loc[wrong, ["removed_on", "fitted_on"]].to_numpy()
    df["dates_swapped"] = wrong
    return df


def add_lives(df, today=LAST_DAY):
    """Add `days` and `failed` as they were known on `today`.

    Parts fitted after `today` are left out. A part that ended after `today` was still running then,
    so it becomes an unfinished life. This is what keeps the future out of the training data.
    """
    df = df[df["fitted_on"] <= today].copy()
    known_end = df["removed_on"].where(df["removed_on"] <= today)
    df["failed"] = ((df["reason"] == "failed") & known_end.notna()).astype(int)
    df["days"] = (known_end.fillna(today) - df["fitted_on"]).dt.days
    return df


def load_parts(today=LAST_DAY):
    """All 710 records, dates corrected, with `days` and `failed`."""
    return add_lives(swap_reversed_dates(load_raw()), today)


def load_costs():
    return pd.read_csv(DATA / "costs.csv").set_index("part")


# ---------- Kaplan-Meier ----------

def kaplan_meier(days, failed):
    """Kaplan-Meier survival curve, one row for each day on which a part failed.

    At each such day: survival so far = survival before x (1 - failed today / still at risk today).
    A part that left unfinished counts as at risk up to and including its last day.
    `low` and `high` are the 95% range (Greenwood's formula on the log-log scale).
    """
    days, failed = np.asarray(days, float), np.asarray(failed, int)
    if len(days) != len(failed) or len(days) == 0:
        raise ValueError("days and failed must have the same length, and at least one part")
    if np.isnan(days).any() or (days < 0).any():
        raise ValueError("every life must be a number of days, 0 or more")
    rows, survival, spread = [], 1.0, 0.0
    for day in np.unique(days[failed == 1]):
        at_risk = int((days >= day).sum())
        fails = int(((days == day) & (failed == 1)).sum())
        survival *= 1 - fails / at_risk
        if survival > 0:
            spread += fails / (at_risk * (at_risk - fails))
            width = 1.959964 * np.sqrt(spread) / abs(np.log(survival))
            low, high = survival ** np.exp(width), survival ** np.exp(-width)
        else:
            low = high = 0.0
        rows.append((day, at_risk, fails, survival, low, high))
    return pd.DataFrame(rows, columns=["day", "at_risk", "failed", "survival", "low", "high"])


def survival_at(curve, day, column="survival"):
    """Share of parts still good after `day` (the curve is a staircase)."""
    steps = np.r_[1.0, curve[column].to_numpy()]
    return steps[np.searchsorted(curve["day"].to_numpy(), day, side="right")]


def middle_life(curve, column="survival"):
    """The first day on which half of the parts, or more, are gone."""
    below = curve.loc[curve[column] <= 0.5 + 1e-12, "day"]
    return float(below.iloc[0]) if len(below) else np.inf


# ---------- cost ----------

def cost_per_day(survival, planned, failure, ages):
    """Long-run cost each day if every part is changed at age a.

    `survival[t]` is the chance of surviving t days, for t = 0, 1, 2, ...
    cost(a) = (planned x S(a) + failure x (1 - S(a))) / area under S from 0 to a
    """
    survival, ages = np.asarray(survival, float), np.asarray(ages, int)
    area = np.r_[0.0, np.cumsum(survival[:-1])]      # the curve is flat between two days, like the staircase
    return (planned * survival[ages] + failure * (1 - survival[ages])) / area[ages]


def best_age(survival, planned, failure, ages=range(20, 301)):
    """The cheapest change age and its cost for each day."""
    ages = np.asarray(ages, int)
    cost = cost_per_day(survival, planned, failure, ages)
    return int(ages[cost.argmin()]), float(cost.min())


def km_by_day(days, failed, last=400):
    """Kaplan-Meier survival for day 0, 1, 2, ... `last`."""
    return survival_at(kaplan_meier(days, failed), np.arange(last + 1))
