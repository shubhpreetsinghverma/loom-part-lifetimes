"""Replay 2026 on the 80 positions in the mill (40 looms x 2 parts) with different change rules.

What is real and what is not:
- The parts in each position, and the day on which each one failed, are the real ones, in their real order.
- If a rule changes a part early, the next real part goes in sooner. If a position runs out of real 2026
  parts, a part that was really fitted in 2026 on a loom of similar speed is borrowed.
- For a part that never failed in the file, nobody knows when it would have failed. That day is drawn from
  the log-normal model, given that the part had already survived so long. Everything is repeated 300 times.
"""
import numpy as np
import pandas as pd

from change_age import study
from model import READING_DAY, add_inputs, curve_from_fitting, fit, from_day_10, split_by_time
from survival import LAST_DAY, add_lives, load_costs, load_parts, load_raw, swap_reversed_dates

START = pd.Timestamp("2026-01-01")
DAYS = (LAST_DAY - START).days + 1
LIMIT = 12                # changes a week, both types, failures included
KEEP_FREE = 3             # places kept for failures, so planned changes stop at 9 a week
NEVER = 10_000


# ---------- the rules ----------

def simple_rule(parts, weeks):
    """A fixed age for each part and supplier, in weeks."""
    return np.array([weeks[(p, s)] * 7 for p, s in zip(parts["part"], parts["supplier"])])


def reading_rule(parts, weeks, limit, red_age):
    """The fixed age, except that a part with a day-10 reading of `limit` or more is changed at `red_age`."""
    return np.where(parts["vibration"] >= limit, np.minimum(red_age, simple_rule(parts, weeks)), simple_rule(parts, weeks))


def model_rule(parts, curves, costs, mill_cost):
    """The model's own change age for every part.

    Keeping a part one more day is worth it while its extra cost is below what an average part costs
    the mill each day (`mill_cost`). So each part gets the age with the lowest
    expected cost - mill_cost x expected days.
    """
    ages = np.arange(READING_DAY + 1, 301)
    area = np.cumsum(curves, axis=1)[:, ages - 1]
    planned = costs.loc[parts["part"], "planned_change_inr"].to_numpy()[:, None]
    failure = costs.loc[parts["part"], "failure_inr"].to_numpy()[:, None]
    expected = planned * curves[:, ages] + failure * (1 - curves[:, ages])
    rate = parts["part"].map(mill_cost).to_numpy()[:, None]
    best = (expected - rate * area).argmin(axis=1)
    rows = np.arange(len(parts))
    return ages[best], expected[rows, best], area[rows, best]


def learn_model_rule(train, model, costs):
    """Find the average daily cost for each part type that fits with the model's own ages."""
    alive = train[train["days"] > READING_DAY]
    curves = curve_from_fitting(model, alive)
    mill_cost = {"Picker": 40.0, "Shuttle box": 60.0}
    for _ in range(50):
        _, cost, days = model_rule(alive, curves, costs, mill_cost)
        mill_cost = {p: cost[alive["part"] == p].sum() / days[alive["part"] == p].sum() for p in mill_cost}
    return mill_cost


# ---------- the mill in 2026 ----------

def real_2026():
    """Every part that was in a loom in 2026, and what really happened to it."""
    parts = add_inputs(load_parts())
    last = parts["fitted_on"] + pd.to_timedelta(parts["days"], "D")
    return parts[last >= START].sort_values(["loom", "part", "fitted_on", "part_id"]).reset_index(drop=True)


def what_happened(parts, costs):
    ended = parts[parts["removed_on"].notna()]
    planned, failed = ended[ended["failed"] == 0], ended[ended["failed"] == 1]
    return {"planned_changes": len(planned), "failures": len(failed),
            "cost_inr": costs.loc[planned["part"], "planned_change_inr"].sum() + costs.loc[failed["part"], "failure_inr"].sum(),
            "busiest_week": ended["removed_on"].dt.to_period("W-SUN").value_counts().max()}


def draw_lives(parts, curves, rng):
    """The day on which each part fails: the real one if known, a drawn one if not."""
    lives = parts["days"].to_numpy(float).copy()
    for i in np.flatnonzero(parts["failed"].to_numpy() == 0):
        age = int(lives[i])
        beyond = curves[i][age:] / max(curves[i][age], 1e-9)
        lives[i] = age + 1 + np.searchsorted(-beyond[1:], -rng.random())
    return lives


def run(parts, lives, change_age, costs, rng, planned_limit=LIMIT - KEEP_FREE):
    """One replay of 1 January to 29 November 2026 with one set of change ages."""
    slots = parts.groupby(["loom", "part"], sort=True).indices
    names = list(slots)
    queue = [list(slots[n]) for n in names]
    new = np.flatnonzero((parts["fitted_on"] >= START).to_numpy())
    kind, fast = parts["part"].to_numpy(), (parts["loom_speed"] > 160).to_numpy()
    lend = {(k, f): new[(kind[new] == k) & (fast[new] == f)] for k in ("Picker", "Shuttle box") for f in (False, True)}
    planned_cost = costs.loc[[n[1] for n in names], "planned_change_inr"].to_numpy()
    failure_cost = costs.loc[[n[1] for n in names], "failure_inr"].to_numpy()
    pool = [lend[(n[1], fast[q[0]])] for n, q in zip(names, queue)]

    now = np.array([q.pop(0) for q in queue])
    age = (START - parts["fitted_on"].iloc[now]).dt.days.to_numpy().copy()
    planned, failed = np.zeros(len(names), int), np.zeros(len(names), int)
    weeks = np.zeros((DAYS - 1 + START.weekday()) // 7 + 1, int)
    planned_in_week = np.zeros_like(weeks)
    waiting = 0
    for day in range(DAYS):
        week = (day + START.weekday()) // 7
        broken = np.flatnonzero(age >= lives[now])
        room = LIMIT - weeks[week]
        waiting += max(len(broken) - room, 0)       # a broken loom stands still until next week if the week is full
        broken = broken[:room]
        due = np.flatnonzero((age >= change_age[now]) & (age < lives[now]))
        due = due[np.argsort(-(age[due] / change_age[now][due]), kind="stable")]      # the most overdue first
        room = min(planned_limit - planned_in_week[week], room - len(broken))
        due = due[:max(room, 0)]
        failed[broken] += 1
        planned[due] += 1
        planned_in_week[week] += len(due)
        weeks[week] += len(broken) + len(due)
        age += 1
        for s in np.r_[broken, due]:
            now[s] = queue[s].pop(0) if queue[s] else rng.choice(pool[s])
            age[s] = 0                  # the new part starts on the next morning
    return {"looms": [n[0] for n in names], "planned": planned, "failed": failed,
            "cost": planned * planned_cost + failed * failure_cost, "weeks": weeks, "waiting": waiting}


RED_WEEKS = range(2, 10)


def learn_reading_rule(train, curves, weeks, costs, limits=(2.0, 2.5, 3.0)):
    """Which reading is 'high', and when to change such a part? Only round numbers, so that it fits on a board.

    Uses expected costs from parts fitted before 2026. Returns every option, the cheapest first.
    """
    alive, rows = train[train["days"] > READING_DAY], []
    area = np.cumsum(curves, axis=1)
    planned = costs.loc[alive["part"], "planned_change_inr"].to_numpy()
    failure = costs.loc[alive["part"], "failure_inr"].to_numpy()
    line = np.arange(len(alive))
    for limit in limits:
        for red in RED_WEEKS:
            age = reading_rule(alive, weeks, limit, red * 7).astype(int)
            good = curves[line, age]
            cost, days = planned * good + failure * (1 - good), area[line, age - 1]
            each_day = [cost[alive["part"] == p].sum() / days[alive["part"] == p].sum() for p in ("Picker", "Shuttle box")]
            rows.append({"high_from": limit, "change_high_after_weeks": red, "share_high": (alive["vibration"] >= limit).mean(),
                         "expected_cost_per_day": sum(each_day)})
    return pd.DataFrame(rows).sort_values("expected_cost_per_day", ignore_index=True)


def prepare():
    """Learn every rule from what was known on 31 December 2025."""
    costs = load_costs()
    yesterday = START - pd.Timedelta(days=1)
    train, _ = split_by_time(START, LAST_DAY)
    weeks = {(r["part"], r["supplier"]): int(r["board_weeks"]) for _, r in study(load_parts(yesterday))[0].iterrows()}
    learned = fit(from_day_10(train))
    mill_cost = learn_model_rule(train, learned, costs)
    options = learn_reading_rule(train, curve_from_fitting(learned, train[train["days"] > READING_DAY]), weeks, costs)
    high, red = options.loc[0, "high_from"], int(options.loc[0, "change_high_after_weeks"])

    parts = real_2026()
    rules = {"No planned changes": np.full(len(parts), NEVER),
             "Simple age rule": simple_rule(parts, weeks),
             "Age rule + day-10 reading": reading_rule(parts, weeks, high, red * 7),
             "Model rule": model_rule(parts, curve_from_fitting(learned, parts), costs, mill_cost)[0]}
    world = fit(from_day_10(add_inputs(load_parts())))         # used only to draw the unknown failure days
    return {"parts": parts, "rules": rules, "weeks": weeks, "high": high, "red_weeks": red, "options": options,
            "mill_cost": mill_cost, "costs": costs, "unknown": curve_from_fitting(world, parts, last=900)}


def replay(setup, repeats=300, rules=None, planned_limit=LIMIT - KEEP_FREE):
    """Repeat the replay. The same drawn lives are used for every rule, so that the comparison is fair."""
    results = {name: [] for name in rules or setup["rules"]}
    for i in range(repeats):
        lives = draw_lives(setup["parts"], setup["unknown"], np.random.default_rng(i))
        for name in results:
            ages = (rules or setup["rules"])[name]
            results[name].append(run(setup["parts"], lives, ages, setup["costs"], np.random.default_rng(10_000 + i), planned_limit))
    return results


def due_now(setup):
    """Parts running on the last day of the file that the board rule would already have changed, most overdue first."""
    parts = load_parts()
    running = add_inputs(parts[parts["removed_on"].isna()])
    age = reading_rule(running, setup["weeks"], setup["high"], setup["red_weeks"] * 7)
    # a part younger than 10 days has no reading yet, whatever the file says
    age = np.where(running["days"] < READING_DAY, simple_rule(running, setup["weeks"]), age)
    table = running[["part_id", "loom", "part", "supplier", "fitted_on", "days", "vibration_day_10"]].assign(change_at_days=age.astype(int))
    table["days_overdue"] = table["days"] - table["change_at_days"]
    return table[table["days_overdue"] >= 0].sort_values("days_overdue", ascending=False, ignore_index=True)


def mean_of(results, name, what):
    return float(np.mean([np.sum(r[what]) for r in results[name]]))


def saving_range(setup, results, name, repeats=2000, seed=7):
    """95% range of the saving against what really happened, by drawing the 40 looms again with repetition."""
    parts, costs = setup["parts"], setup["costs"]
    ended = parts[parts["removed_on"].notna()]
    price = np.where(ended["failed"] == 1, costs.loc[ended["part"], "failure_inr"], costs.loc[ended["part"], "planned_change_inr"])
    real = pd.Series(price, index=ended["loom"]).groupby(level=0).sum()
    cost = pd.Series(np.mean([r["cost"] for r in results[name]], axis=0), index=results[name][0]["looms"]).groupby(level=0).sum()
    real = real.reindex(cost.index, fill_value=0)
    picks = np.random.default_rng(seed).integers(0, len(cost), (repeats, len(cost)))
    saving = 1 - cost.to_numpy()[picks].sum(1) / real.to_numpy()[picks].sum(1)
    return np.percentile(saving, [2.5, 97.5])
