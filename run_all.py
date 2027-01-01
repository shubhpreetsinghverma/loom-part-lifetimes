"""Work out every number and chart again. Takes about four minutes: python run_all.py"""
import json
import warnings
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import numpy as np
import pandas as pd

import charts
import evaluate
from change_age import buyer_question, study
from model import AT_FITTING, WITH_READING
from replay import due_now, mean_of, prepare, replay, saving_range, what_happened
from survival import GROUPS, LAST_DAY, kaplan_meier, load_parts, load_raw, middle_life

warnings.filterwarnings("ignore", category=DeprecationWarning)
HERE = Path(__file__).resolve().parent
OUT, FIG = HERE / "results", HERE / "figures"


def save(table, name):
    table.round(4).to_csv(OUT / name, index=False)
    print(f"\n{name}\n{table.round(3).to_string(index=False)}")


def chart(figure, name):
    figure.savefig(FIG / name, dpi=150)


def lives_table(parts):
    """The middle life with all records, with failed parts only, and under other assumptions."""
    rows = []
    planned_as_failed = ((parts["failed"] == 1) | (parts["reason"] == "planned change")).astype(int)
    without_nine = parts[~parts["dates_swapped"]]
    for part, supplier in [(None, "Rudrani"), (None, "Suvarna")] + GROUPS:
        group = charts.pick(parts, part, supplier)
        failed = group[group["failed"] == 1]
        curve = kaplan_meier(group["days"], group["failed"])
        dropped = charts.pick(without_nine, part, supplier)
        rows.append({"part": part or "Both", "supplier": supplier, "parts": len(group), "failed": len(failed), "unfinished": len(group) - len(failed),
                     "middle_life": middle_life(curve), "low": middle_life(curve, "low"), "high": middle_life(curve, "high"),
                     "middle_life_failed_only": middle_life(kaplan_meier(failed["days"], failed["failed"])),
                     "average_failed_only": failed["days"].mean(),
                     "if_9_rows_removed": middle_life(kaplan_meier(dropped["days"], dropped["failed"])),
                     "if_planned_counted_as_failed": middle_life(kaplan_meier(group["days"], planned_as_failed[group.index]))})
    return pd.DataFrame(rows)


def replay_table(setup, results):
    costs, rows, real = setup["costs"], [], what_happened(setup["parts"], setup["costs"])
    ended = setup["parts"][setup["parts"]["removed_on"].notna()]
    failure_cost = costs.loc[ended.loc[ended["failed"] == 1, "part"], "failure_inr"].sum()
    rows.append({"policy": "What really happened", "planned_changes": real["planned_changes"], "failures": real["failures"], "cost_inr": real["cost_inr"],
                 "failure_cost_inr": failure_cost, "planned_cost_inr": real["cost_inr"] - failure_cost, "busiest_week": real["busiest_week"]})
    for name, runs in results.items():
        slots = ["Picker", "Shuttle box"] * 40
        per_failure = costs.loc[slots, "failure_inr"].to_numpy()
        failed = float(np.mean([(r["failed"] * per_failure).sum() for r in runs]))
        cost = [r["cost"].sum() for r in runs]
        low, high = saving_range(setup, results, name)
        rows.append({"policy": name, "planned_changes": mean_of(results, name, "planned"), "failures": mean_of(results, name, "failed"),
                     "cost_inr": np.mean(cost), "failure_cost_inr": failed, "planned_cost_inr": np.mean(cost) - failed,
                     "busiest_week": max(r["weeks"].max() for r in runs),
                     "saving_%": 100 * (1 - np.mean(cost) / real["cost_inr"]), "saving_low_%": 100 * low, "saving_high_%": 100 * high,
                     "broken_looms_kept_waiting": np.mean([r["waiting"] for r in runs])})
    return pd.DataFrame(rows)


def cheaper_failures(table, costs_kept=(1.0, 0.7, 0.5)):
    """Cost of the same changes if a failure costs less than costs.csv says."""
    return pd.DataFrame([{"failure_costs": f"{100 * k:.0f}%", **{r["policy"]: r["planned_cost_inr"] + k * r["failure_cost_inr"] for _, r in table.iterrows()}}
                         for k in costs_kept])


def main():
    for folder in (OUT, FIG):
        folder.mkdir(exist_ok=True)
    facts, parts, raw = {}, load_parts(), load_raw()

    swapped = parts[parts["dates_swapped"]]
    as_given = raw.set_index("part_id").loc[swapped["part_id"]]
    save(pd.DataFrame({"part_id": swapped["part_id"], "loom": swapped["loom"], "part": swapped["part"], "supplier": swapped["supplier"],
                       "fitted_on_in_file": as_given["fitted_on"].dt.date.to_numpy(), "removed_on_in_file": as_given["removed_on"].dt.date.to_numpy(),
                       "fitted_on_corrected": swapped["fitted_on"].dt.date, "removed_on_corrected": swapped["removed_on"].dt.date,
                       "life_days": swapped["days"]}), "corrected_dates.csv")
    save(lives_table(parts), "middle_life.csv")
    chart(charts.suppliers_in_one(parts), "survival_by_supplier.png")
    chart(charts.by_part(parts), "survival_by_part.png")
    chart(charts.right_and_wrong(parts), "right_and_wrong.png")
    chart(charts.reading_bands(parts), "reading_bands.png")

    save(evaluate.choose_model(), "model_choice.csv")
    facts["cox_assumption_p"] = evaluate.check_cox().to_dict()
    test = evaluate.test_2026()
    save(test["table"], "model_test_2026.csv")
    facts["gain_from_reading_range"] = list(test["gain_range"])
    facts["ranking_on_the_day_of_fitting"] = test["day_0_ranking"]
    facts["train_parts"], facts["train_failed"] = len(test["train"]), int(test["train"]["failed"].sum())
    facts["endings_hidden_from_training"] = int((test["train"]["removed_on"] >= "2026-01-01").sum())
    facts["test_parts"], facts["test_past_day_10"], facts["test_failed"] = len(test["test"]), len(test["new"]), int(test["new"]["failed"].sum())
    facts["reading_effect_low_and_high"] = evaluate.effect_by_reading(test["old"])
    table = evaluate.calibration(test["new"], test["curves"]["Model with the reading"])
    save(table, "calibration.csv")
    chart(charts.calibration_chart(table), "calibration.png")
    x, real, normal = evaluate.residuals(test["model"], test["old"])
    facts["largest_gap_in_fit_check"] = float(np.abs(real - normal).max())
    chart(charts.fit_check(x, real, normal), "fit_check.png")
    table = evaluate.effects(WITH_READING)
    save(table, "effects.csv")
    chart(charts.effects_chart(table), "effects.png")
    save(evaluate.effects(AT_FITTING), "effects_without_reading.csv")

    table, curves = study(parts)
    save(table, "best_change_age.csv")
    chart(charts.cost_curves(table, curves), "cost_curves.png")
    save(study(load_parts(pd.Timestamp("2025-12-31")))[0], "best_change_age_known_end_2025.csv")
    save(buyer_question(parts), "rudrani_or_suvarna.csv")

    setup = prepare()
    facts["board_weeks"] = {f"{p}, {s}": w for (p, s), w in setup["weeks"].items()}
    facts["high_reading"], facts["change_high_after_weeks"] = float(setup["high"]), setup["red_weeks"]
    save(setup["options"].head(8), "reading_rule_options.csv")
    save(due_now(setup), "due_now.csv")
    results = replay(setup)
    table = replay_table(setup, results)
    table.round(1).to_csv(HERE / "policy_replay.csv", index=False)
    print("\npolicy_replay.csv\n" + table.round(1).to_string(index=False))
    chart(charts.replay_chart(table), "replay.png")
    save(cheaper_failures(table), "cheaper_failures.csv")
    weeks = pd.DataFrame({name: np.mean([r["weeks"] for r in runs], axis=0) for name, runs in results.items()})
    weeks.insert(0, "week", range(1, len(weeks) + 1))
    save(weeks, "changes_per_week.csv")
    readings = mean_of(results, "Age rule + day-10 reading", "planned") + mean_of(results, "Age rule + day-10 reading", "failed")
    saved = mean_of(results, "Simple age rule", "cost") - mean_of(results, "Age rule + day-10 reading", "cost")
    facts["saved_by_reading_inr"], facts["saved_for_each_reading_inr"] = saved, saved / readings
    facts["last_day"] = str(LAST_DAY.date())
    (OUT / "facts.json").write_text(json.dumps(facts, indent=2, default=float) + "\n")
    print(json.dumps(facts, indent=2, default=float))


if __name__ == "__main__":
    main()
