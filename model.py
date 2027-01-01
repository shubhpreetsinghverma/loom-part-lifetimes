"""The wear model: how supplier, part, loom speed, humidity and the day-10 vibration change the life of a part."""
import numpy as np
import pandas as pd
from lifelines import CoxPHFitter, LogLogisticAFTFitter, LogNormalAFTFitter, WeibullAFTFitter

from survival import LAST_DAY, add_lives, load_raw, swap_reversed_dates

READING_DAY = 10                      # the vibration reading is taken on day 10
AT_FITTING = ["rudrani", "shuttle_box", "speed", "humidity_10"]      # known on the day the part is fitted
WITH_READING = AT_FITTING + ["vibration"]                            # known from day 10


def add_inputs(df):
    df = df.copy()
    df["rudrani"] = (df["supplier"] == "Rudrani").astype(float)
    df["shuttle_box"] = (df["part"] == "Shuttle box").astype(float)
    df["speed"] = (df["loom_speed"] - 164) / 10            # one unit = 10 rpm
    df["humidity_10"] = (df["humidity"] - 58) / 10         # one unit = 10 points
    df["vibration"] = df["vibration_day_10"]
    return df


def from_day_10(df):
    """Parts that lived past day 10, with the clock started again on day 10.

    The reading does not exist before day 10. Counting days from fitting would let the model use a
    reading from the future, and would give it credit for parts that failed before the reading.
    """
    df = df[df["days"] > READING_DAY].copy()
    df["days"] -= READING_DAY
    return df


def split_by_time(cut, end):
    """Train on parts fitted before `cut`, as known on the day before. Test on parts fitted from `cut` to `end`."""
    cut = pd.Timestamp(cut)
    parts = swap_reversed_dates(load_raw())
    train = add_lives(parts[parts["fitted_on"] < cut], cut - pd.Timedelta(days=1))
    test = add_lives(parts[parts["fitted_on"] >= cut], pd.Timestamp(end))
    return add_inputs(train), add_inputs(test)


KINDS = {"Cox": CoxPHFitter, "Weibull": WeibullAFTFitter, "Log-normal": LogNormalAFTFitter, "Log-logistic": LogLogisticAFTFitter}


def fit(train, inputs=WITH_READING, kind="Log-normal"):
    return KINDS[kind]().fit(train[inputs + ["days", "failed"]], "days", "failed")


def predict(model, df, inputs=WITH_READING, last=400):
    """One row for each part: survival for day 0, 1, ... `last` on the model's own clock."""
    return model.predict_survival_function(df[inputs], times=np.arange(last + 1)).to_numpy().T


def curve_from_fitting(model, df, last=400):
    """Survival by age since fitting, for parts that have passed their day-10 reading."""
    return np.hstack([np.ones((len(df), READING_DAY)), predict(model, df, last=last - READING_DAY)])
