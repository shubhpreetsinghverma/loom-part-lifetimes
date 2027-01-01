"""Compare the models, test the chosen one on 2026 and measure the effect of each factor."""
import numpy as np
import pandas as pd
from lifelines import KaplanMeierFitter
from lifelines.statistics import proportional_hazard_test
from lifelines.utils import concordance_index
from scipy.stats import norm
from sksurv.ensemble import RandomSurvivalForest
from sksurv.metrics import integrated_brier_score
from sksurv.util import Surv

from model import AT_FITTING, READING_DAY, WITH_READING, add_inputs, fit, from_day_10, predict, split_by_time
from survival import GROUPS, LAST_DAY, kaplan_meier, load_parts, survival_at

CHOSEN = "Log-normal"


def scores(train, test, curves):
    """Ranking (C-index: 0.5 is guessing, 1 is perfect) and error of the predicted survival (Brier: lower is better)."""
    times = np.arange(10, min(241, test["days"].max() - 5), 5)
    known = [Surv.from_arrays(x["failed"] == 1, x["days"]) for x in (train, test)]
    return {"ranking": concordance_index(test["days"], curves[:, times].mean(axis=1), test["failed"]),
            "brier": integrated_brier_score(*known, curves[:, times], times)}


def group_curves(train, test, last=400):
    """No model: every part gets the Kaplan-Meier curve of its own part and supplier."""
    days, out = np.arange(last + 1), np.empty((len(test), last + 1))
    for part, supplier in GROUPS:
        old = train[(train["part"] == part) & (train["supplier"] == supplier)]
        out[((test["part"] == part) & (test["supplier"] == supplier)).to_numpy()] = survival_at(kaplan_meier(old["days"], old["failed"]), days)
    return out


def forest_curves(train, test, inputs=WITH_READING, last=400):
    forest = RandomSurvivalForest(500, min_samples_leaf=10, random_state=0, n_jobs=-1)
    forest.fit(train[inputs].to_numpy(), Surv.from_arrays(train["failed"] == 1, train["days"]))
    return np.array([np.interp(np.arange(last + 1), np.r_[0, forest.unique_times_], np.r_[1, s])
                     for s in forest.predict_survival_function(test[inputs].to_numpy(), return_array=True)])


def choose_model():
    """Train on parts fitted before 2025, compare on parts fitted in 2025. Nothing from 2026 is used."""
    train, check = (from_day_10(x) for x in split_by_time("2025-01-01", "2025-12-31"))
    rows = [{"model": "Group curve only", **scores(train, check, group_curves(train, check)), "aic": np.nan}]
    for kind in ("Cox", "Weibull", "Log-normal", "Log-logistic"):
        model = fit(train, kind=kind)
        rows.append({"model": kind, **scores(train, check, predict(model, check)), "aic": np.nan if kind == "Cox" else model.AIC_})
    rows.append({"model": "Survival forest", **scores(train, check, forest_curves(train, check)), "aic": np.nan})
    return pd.DataFrame(rows)


def check_cox():
    """The main assumption of the Cox and Weibull models: an effect is equally strong at every age."""
    train = from_day_10(split_by_time("2026-01-01", LAST_DAY)[0])
    cox = fit(train, kind="Cox")
    test = proportional_hazard_test(cox, train[WITH_READING + ["days", "failed"]], time_transform="rank").summary
    return test["p"].reindex(WITH_READING)


def residuals(model, parts):
    """If the log-normal model fits, these behave like a (partly unfinished) sample of a normal curve."""
    mu = model.predict_median(parts[WITH_READING]).to_numpy()
    sigma = np.exp(model.params_["sigma_"]["Intercept"])
    z = (np.log(parts["days"]) - np.log(mu)) / sigma
    curve = KaplanMeierFitter().fit(z, parts["failed"]).survival_function_.iloc[1:, 0]
    return curve.index.to_numpy(), curve.to_numpy(), norm.sf(curve.index.to_numpy())


def effect_by_reading(train):
    """Does one more mm/s shorten life by the same share at low and high readings? It should, for this model."""
    middle = train["vibration"].median()
    return {"below the median": np.exp(fit(train[train["vibration"] <= middle]).params_["mu_"]["vibration"]),
            "above the median": np.exp(fit(train[train["vibration"] > middle]).params_["mu_"]["vibration"])}


def test_2026(repeats=1000, seed=3):
    """The time-based test, with and without the reading, on the same parts."""
    train, test = split_by_time("2026-01-01", LAST_DAY)
    old, new = from_day_10(train), from_day_10(test)
    with_it, without = fit(old), fit(old, AT_FITTING)
    curves = {"Group curve only": group_curves(old, new), "Model without the reading": predict(without, new, AT_FITTING),
              "Model with the reading": predict(with_it, new), "Survival forest with the reading": forest_curves(old, new)}
    table = pd.DataFrame([{"model": k, **scores(old, new, c)} for k, c in curves.items()])
    rng, looms = np.random.default_rng(seed), new["loom"].unique()
    rows_of = {loom: np.flatnonzero(new["loom"] == loom) for loom in looms}
    rank = {k: c[:, 10:241:5].mean(axis=1) for k, c in curves.items()}
    days, failed, draws = new["days"].to_numpy(), new["failed"].to_numpy(), []
    for _ in range(repeats):
        rows = np.concatenate([rows_of[loom] for loom in rng.choice(looms, len(looms))])
        draws.append([concordance_index(days[rows], rank[k][rows], failed[rows]) for k in curves])
    draws = np.array(draws)
    table["ranking_low"], table["ranking_high"] = np.percentile(draws, [2.5, 97.5], axis=0)
    gain = np.percentile(draws[:, 2] - draws[:, 1], [2.5, 97.5])
    at_fitting = fit(train[train["days"] > 0], AT_FITTING)
    day_0 = concordance_index(test["days"], predict(at_fitting, test, AT_FITTING)[:, 10:241:5].mean(axis=1), test["failed"])
    return {"train": train, "test": test, "old": old, "new": new, "table": table, "gain_range": gain, "curves": curves,
            "model": with_it, "without": without, "day_0_ranking": day_0}


def calibration(new, curves, ages=(60, 90, 120, 180)):
    """Predicted and real share still good, for three equal groups of test parts from weak to strong."""
    strength = pd.qcut(pd.Series(curves[:, 10:241:5].mean(axis=1)).rank(method="first"), 3, labels=["weakest third", "middle third", "strongest third"])
    rows = []
    for name in ["all parts"] + list(strength.cat.categories):
        mask = np.ones(len(new), bool) if name == "all parts" else (strength == name).to_numpy()
        real = kaplan_meier(new["days"][mask], new["failed"][mask])
        for age in ages:
            t = age - READING_DAY
            rows.append({"group": name, "parts": int(mask.sum()), "age": age, "predicted": curves[mask, t].mean(),
                         "real": float(survival_at(real, t)), "low": float(survival_at(real, t, "low")), "high": float(survival_at(real, t, "high"))})
    return pd.DataFrame(rows)


LABELS = {"rudrani": "Rudrani instead of Suvarna", "shuttle_box": "Shuttle box instead of picker", "speed": "Loom 10 rpm faster",
          "humidity_10": "Humidity 10 points higher", "vibration": "Day-10 reading 0.5 higher"}


def effects(inputs=WITH_READING, repeats=500, seed=11):
    """How much each factor changes the life of a part, from all 710 records, with a range from redrawing the looms.

    With the reading among the inputs, the supplier effect is what is left between two parts with the same
    reading. Without it, the effect is the whole difference between the suppliers.
    """
    parts = add_inputs(load_parts())
    parts = from_day_10(parts) if "vibration" in inputs else parts[parts["days"] > 0].copy()
    parts["vibration"] *= 2                       # one unit is now half a unit of the reading
    looms = parts["loom"].unique()
    by_loom = {loom: parts[parts["loom"] == loom] for loom in looms}
    rng, draws = np.random.default_rng(seed), []
    for _ in range(repeats):
        draws.append(fit(pd.concat([by_loom[x] for x in rng.choice(looms, len(looms))], ignore_index=True), inputs).params_["mu_"][inputs])
    low, high = np.exp(np.percentile(draws, [2.5, 97.5], axis=0))
    value = np.exp(fit(parts, inputs).params_["mu_"][inputs])
    return pd.DataFrame({"factor": [LABELS[i] for i in inputs], "life_change_%": 100 * (value.to_numpy() - 1),
                         "low_%": 100 * (low - 1), "high_%": 100 * (high - 1)})
