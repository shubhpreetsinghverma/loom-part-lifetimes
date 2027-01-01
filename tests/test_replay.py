import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pytest

from model import READING_DAY, add_inputs, from_day_10, split_by_time
from replay import LIMIT, NEVER, draw_lives, model_rule, prepare, run, what_happened
from survival import LAST_DAY, load_costs


@pytest.fixture(scope="module")
def setup():
    return prepare()


def test_training_data_ends_on_31_december_2025():
    train, test = split_by_time("2026-01-01", LAST_DAY)
    assert len(train) + len(test) == 710
    assert train["fitted_on"].max().year == 2025 and test["fitted_on"].min().year == 2026
    hidden = train["removed_on"] >= "2026-01-01"
    assert hidden.sum() == 76 and train.loc[hidden, "failed"].sum() == 0


def test_no_part_is_judged_by_a_reading_before_day_10():
    train, _ = split_by_time("2026-01-01", LAST_DAY)
    assert (from_day_10(train)["days"] > 0).all()
    assert len(from_day_10(train)) == (train["days"] > READING_DAY).sum()


def test_drawn_lives_keep_the_real_failures(setup):
    parts = setup["parts"]
    lives = draw_lives(parts, setup["unknown"], np.random.default_rng(0))
    failed = (parts["failed"] == 1).to_numpy()
    assert (lives[failed] == parts.loc[failed, "days"]).all()
    assert (lives[~failed] > parts.loc[~failed, "days"]).all()


def test_replay_without_planned_changes_is_close_to_what_happened(setup):
    parts, costs = setup["parts"], setup["costs"]
    real = what_happened(parts, costs)
    assert (real["failures"], real["planned_changes"]) == (150, 11)
    failures = [run(parts, draw_lives(parts, setup["unknown"], np.random.default_rng(i)), np.full(len(parts), NEVER), costs,
                    np.random.default_rng(i))["failed"].sum() for i in range(10)]
    assert abs(np.mean(failures) - 150) < 15


def test_weekly_limit_is_never_broken(setup):
    parts = setup["parts"]
    for ages in setup["rules"].values():
        for i in range(5):
            result = run(parts, draw_lives(parts, setup["unknown"], np.random.default_rng(i)), ages, setup["costs"], np.random.default_rng(i))
            assert result["weeks"].max() <= LIMIT
            assert result["weeks"].sum() == result["planned"].sum() + result["failed"].sum()


def test_costs_add_up(setup):
    parts, costs = setup["parts"], load_costs()
    result = run(parts, draw_lives(parts, setup["unknown"], np.random.default_rng(1)), setup["rules"]["Simple age rule"], costs, np.random.default_rng(1))
    picker = np.array([name == 0 for name in np.arange(80) % 2])          # positions are sorted: picker, shuttle box, picker, ...
    by_hand = (result["planned"][picker].sum() * 1800 + result["failed"][picker].sum() * 9500
               + result["planned"][~picker].sum() * 4200 + result["failed"][~picker].sum() * 14800)
    assert result["cost"].sum() == by_hand


def test_model_rule_changes_a_bad_part_earlier(setup):
    parts = add_inputs(setup["parts"].iloc[[0, 0]])
    fast, slow = 0.97 ** np.arange(401) ** 1.3, 0.999 ** np.arange(401) ** 1.3
    ages = model_rule(parts, np.array([fast, slow]), setup["costs"], setup["mill_cost"])[0]
    assert ages[0] < ages[1]


def test_rules_use_only_what_the_board_says(setup):
    parts, ages = setup["parts"], setup["rules"]["Age rule + day-10 reading"]
    high = (parts["vibration"] >= setup["high"]).to_numpy()
    assert set(ages[high]) == {setup["red_weeks"] * 7}
    assert set(ages[~high]) <= {7 * w for w in setup["weeks"].values()}
