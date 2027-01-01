import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd
import pytest
from lifelines import KaplanMeierFitter

from change_age import AGES, near_best
from survival import (GROUPS, LAST_DAY, add_lives, best_age, cost_per_day, kaplan_meier, km_by_day, load_costs, load_parts,
                      load_raw, middle_life, survival_at)

HAND = ([40, 60, 90, 120, 150], [1, 0, 1, 1, 0])          # the example in docs/unfinished_lives.md


def test_matches_the_hand_example():
    curve = kaplan_meier(*HAND)
    assert curve["day"].tolist() == [40, 90, 120]
    assert curve["at_risk"].tolist() == [5, 3, 2]
    assert curve["survival"].round(2).tolist() == [0.80, 0.53, 0.27]


def test_day_60_of_the_hand_example_has_no_drop():
    assert survival_at(kaplan_meier(*HAND), 60) == pytest.approx(0.80)


def test_hand_example_with_one_number_changed():
    # The part that was still running at day 60 is now still running at day 100, so it is at risk at day 90.
    curve = kaplan_meier([40, 100, 90, 120, 150], [1, 0, 1, 1, 0])
    assert curve["at_risk"].tolist() == [5, 4, 2]
    assert curve["survival"].tolist() == pytest.approx([0.8, 0.6, 0.3])


@pytest.mark.parametrize("group", GROUPS)
def test_matches_lifelines_on_the_real_parts(group):
    parts = load_parts()
    parts = parts[(parts["part"] == group[0]) & (parts["supplier"] == group[1])]
    mine = kaplan_meier(parts["days"], parts["failed"])
    library = KaplanMeierFitter().fit(parts["days"], parts["failed"])
    assert mine["survival"].to_numpy() == pytest.approx(library.predict(mine["day"]).to_numpy())
    limits = library.confidence_interval_.loc[mine["day"]].to_numpy()
    assert mine[["low", "high"]].to_numpy() == pytest.approx(limits, abs=1e-6)
    assert middle_life(mine) == library.median_survival_time_


def test_failure_and_unfinished_on_the_same_day():
    curve = kaplan_meier([50, 50, 80], [1, 0, 1])
    assert curve["at_risk"].tolist() == [3, 1]


def test_middle_life_is_infinite_if_half_never_fail():
    assert middle_life(kaplan_meier([10, 20, 30], [1, 0, 0])) == np.inf


def test_bad_lives_are_refused():
    with pytest.raises(ValueError):
        kaplan_meier([10, -5], [1, 1])


def test_all_710_records_are_used_and_nine_are_corrected():
    parts = load_parts()
    assert len(parts) == 710 and parts["part_id"].is_unique
    assert parts["dates_swapped"].sum() == 9
    assert parts["days"].min() >= 0
    assert parts["failed"].sum() == 582


def test_after_the_swap_every_part_starts_when_the_last_one_ended():
    parts = load_parts().sort_values(["loom", "part", "fitted_on", "part_id"])
    gap = (parts["fitted_on"] - parts.groupby(["loom", "part"])["removed_on"].shift()).dt.days.dropna()
    assert gap.between(0, 2).all()


def test_an_old_today_hides_the_future():
    today = pd.Timestamp("2025-12-31")
    parts = add_lives(load_parts().drop(columns=["days", "failed"]), today)
    assert (parts["fitted_on"] + pd.to_timedelta(parts["days"], "D") <= today).all()
    assert parts.loc[parts["removed_on"] > today, "failed"].sum() == 0


def test_cost_formula_by_hand():
    # All good on day 0 and 1, half left on day 2: cost at age 2 = (10 x 0.5 + 50 x 0.5) / (1 + 1)
    assert cost_per_day([1, 1, 0.5], 10, 50, [2])[0] == pytest.approx(15)


def test_no_best_age_without_wear():
    # If parts do not wear, the chance of failure is the same every day and waiting is always cheaper.
    steady = 0.99 ** np.arange(401)
    assert best_age(steady, 1800, 9500)[0] == 300


def test_ages_near_the_best_one():
    cost = np.full(281, 20.0)
    cost[50:61], cost[55], cost[100] = 10.5, 10.0, 10.1          # the dip at 100 is cut off from the best age at 55
    assert near_best(cost) == (AGES[50], AGES[60])


def test_costs_are_read():
    assert load_costs().loc["Picker", "failure_inr"] == 9500
    assert load_raw()["fitted_on"].max() <= LAST_DAY and len(km_by_day([5, 9], [1, 1])) == 401
