"""All charts. Each function returns the figure, so the notebook can show it and run_all.py can save it."""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from change_age import AGES
from survival import GROUPS, kaplan_meier, middle_life

INK, GREY = "#222222", "#767676"
COLOUR = {"Suvarna": "#1f6fd1", "Rudrani": "#d9541e"}
plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#c2c2c2",
                     "xtick.color": "#555555", "ytick.color": "#555555", "axes.titlelocation": "left", "axes.titlesize": 12,
                     "axes.titleweight": "bold", "legend.frameon": False, "figure.facecolor": "white"})


def staircase(ax, days, failed, colour, label=None, band=True, style="-", last=360):
    curve = kaplan_meier(days, failed)
    x, y = np.r_[0, curve["day"], last], np.r_[1, curve["survival"], curve["survival"].iloc[-1]]
    ax.step(x, 100 * y, where="post", color=colour, lw=2.2, ls=style, label=label)
    if band:
        ax.fill_between(np.r_[curve["day"], last], 100 * np.r_[curve["low"], curve["low"].iloc[-1]],
                        100 * np.r_[curve["high"], curve["high"].iloc[-1]], step="post", color=colour, alpha=0.14, lw=0)
    return curve


def finish(ax, title=None, last=360):
    ax.set(xlim=(0, last), ylim=(0, 102), xlabel="age of the part (days)")
    ax.set_yticks(range(0, 101, 25), [f"{v}%" for v in range(0, 101, 25)])
    ax.grid(axis="y", color="#e9e9e9")
    ax.set_axisbelow(True)
    if title:
        ax.set_title(title)


def pick(parts, part=None, supplier=None):
    if part:
        parts = parts[parts["part"] == part]
    return parts[parts["supplier"] == supplier] if supplier else parts


def suppliers_in_one(parts):
    fig, ax = plt.subplots(figsize=(8, 4.8))
    for supplier in ("Suvarna", "Rudrani"):
        group = pick(parts, None, supplier)
        middle = middle_life(staircase(ax, group["days"], group["failed"], COLOUR[supplier], f"{supplier} ({len(group)} parts)"))
        ax.plot([middle, middle], [0, 50], color=COLOUR[supplier], lw=1, ls=":")
        ax.annotate(f"{middle:.0f} days", (middle, 50), (6, 5), textcoords="offset points", color=COLOUR[supplier], weight="bold")
    ax.axhline(50, color=GREY, lw=0.8, ls=":")
    ax.set_ylabel("parts still good")
    ax.legend(loc="upper right")
    finish(ax)
    fig.tight_layout()
    return fig


def by_part(parts):
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4), sharey=True)
    for ax, part in zip(axes, ("Picker", "Shuttle box")):
        for supplier in ("Suvarna", "Rudrani"):
            group = pick(parts, part, supplier)
            middle = middle_life(staircase(ax, group["days"], group["failed"], COLOUR[supplier], supplier))
            ax.annotate(f"{middle:.0f}", (middle, 50), (5, 5), textcoords="offset points", color=COLOUR[supplier], weight="bold")
        ax.axhline(50, color=GREY, lw=0.8, ls=":")
        finish(ax, part)
    axes[0].set_ylabel("parts still good")
    axes[0].legend(loc="upper right")
    fig.tight_layout()
    return fig


def right_and_wrong(parts):
    fig, axes = plt.subplots(2, 2, figsize=(11, 7.4), sharex=True, sharey=True)
    for ax, (part, supplier) in zip(axes.flat, GROUPS):
        group = pick(parts, part, supplier)
        only_failed = group[group["failed"] == 1]
        right = staircase(ax, group["days"], group["failed"], COLOUR[supplier], "all records")
        wrong = staircase(ax, only_failed["days"], only_failed["failed"], INK, "failed parts only (wrong)", band=False, style="--")
        finish(ax, f"{part}, {supplier}: {middle_life(right):.0f} days, not {middle_life(wrong):.0f}")
        ax.legend(loc="upper right", fontsize=10)
    for ax in axes[0]:
        ax.set_xlabel("")
    for ax in axes[:, 0]:
        ax.set_ylabel("parts still good")
    fig.tight_layout()
    return fig


def cost_curves(table, curves):
    fig, axes = plt.subplots(2, 2, figsize=(11, 7.4), sharex=True)
    for ax, (_, row) in zip(axes.flat, table.iterrows()):
        c = curves[(row["part"], row["supplier"])]
        colour = COLOUR[row["supplier"]]
        ax.axvspan(row["flat_from"], row["flat_to"], color="#efe9dc", lw=0, label="within 10% of the cheapest")
        ax.plot(AGES, c["average"], color=colour, lw=2.4, label="from Kaplan-Meier")
        ax.fill_between(AGES, c["low"], c["high"], color=colour, alpha=0.14, lw=0)
        ax.plot(AGES, c["weibull"], color=INK, lw=1.2, ls="--", label="from a smooth Weibull curve")
        ax.plot(row["best_age"], row["cost_per_day"], "o", color=colour, ms=8)
        ax.set(xlim=(20, 300), ylim=(0, row["cost_per_day"] * 2.6))
        ax.set_title(f"{row['part']}, {row['supplier']}: {row['best_age']} days, ₹{row['cost_per_day']:.0f} a day")
        ax.grid(axis="y", color="#e9e9e9")
        ax.set_axisbelow(True)
    axes[0, 0].legend(loc="lower right", fontsize=10)
    for ax in axes[1]:
        ax.set_xlabel("age at which every part is changed (days)")
    for ax in axes[:, 0]:
        ax.set_ylabel("cost of one loom position (₹ a day)")
    fig.tight_layout()
    return fig


def reading_bands(parts, limit=2.5):
    fig, ax = plt.subplots(figsize=(8, 4.6))
    alive = parts[parts["days"] > 10]
    for low, high, colour, label in ((0, 2.0, "#1b8a6b", "below 2.0"), (2.0, limit, "#b58900", f"2.0 to {limit}"), (limit, 99, "#c0392b", f"{limit} or more")):
        group = alive[(alive["vibration_day_10"] >= low) & (alive["vibration_day_10"] < high)]
        staircase(ax, group["days"], group["failed"], colour, f"{label} ({len(group)} parts)")
    ax.set_ylabel("parts still good")
    ax.legend(title="reading on day 10", loc="upper right")
    finish(ax)
    fig.tight_layout()
    return fig


def calibration_chart(table):
    fig, ax = plt.subplots(figsize=(6.4, 5.8))
    ax.plot([0, 100], [0, 100], color=GREY, lw=1, ls="--")
    marks = {"weakest third": ("#c0392b", "o"), "middle third": ("#b58900", "s"), "strongest third": ("#1b8a6b", "^")}
    for group, (colour, mark) in marks.items():
        rows = table[table["group"] == group]
        ax.errorbar(100 * rows["predicted"], 100 * rows["real"], yerr=100 * np.clip([rows["real"] - rows["low"], rows["high"] - rows["real"]], 0, None),
                    color=colour, marker=mark, ms=7, lw=0, elinewidth=1.2, label=f"{group} (predicted)")
        for x, y, age in zip(rows["predicted"], rows["real"], rows["age"]):
            if y < 0.995:
                ax.annotate(f"day {age}", (100 * x, 100 * y), (-8, 5) if group == "middle third" else (8, -11),
                            textcoords="offset points", ha="right" if group == "middle third" else "left", fontsize=8.5, color=colour)
    ax.set(xlim=(0, 112), ylim=(0, 103), xlabel="predicted share still good (%)", ylabel="real share still good in 2026 (%)")
    ax.grid(color="#eeeeee")
    ax.legend(loc="upper left", fontsize=10)
    fig.tight_layout()
    return fig


def effects_chart(table):
    fig, ax = plt.subplots(figsize=(8, 3.4))
    table = table.iloc[::-1]
    y = np.arange(len(table))
    ax.axvline(0, color=GREY, lw=1)
    ax.hlines(y, table["low_%"], table["high_%"], color=COLOUR["Suvarna"], lw=3, alpha=0.45)
    ax.plot(table["life_change_%"], y, "o", color=COLOUR["Suvarna"], ms=8)
    for v, i in zip(table["life_change_%"], y):
        ax.annotate(f"{v:+.0f}%" if abs(v) >= 0.5 else "0%", (v, i), (0, 9), textcoords="offset points", ha="center")
    ax.set_yticks(y, table["factor"])
    ax.set(ylim=(-0.5, len(table) - 0.3), xlabel="change in the life of a part (%)")
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.grid(axis="x", color="#eeeeee")
    fig.tight_layout()
    return fig


def fit_check(x, real, normal):
    fig, ax = plt.subplots(figsize=(6.4, 4.2))
    ax.step(x, 100 * real, where="post", color=COLOUR["Suvarna"], lw=2.2, label="real parts")
    ax.plot(x, 100 * normal, color=INK, lw=1.3, ls="--", label="what the log-normal model expects")
    ax.set(xlim=(-3.5, 3.1), xlabel="life compared with the prediction (standard units)", ylabel="parts still good (%)")
    ax.legend()
    fig.tight_layout()
    return fig


def replay_chart(table):
    fig, ax = plt.subplots(figsize=(8.4, 3.6))
    table = table.iloc[::-1].reset_index(drop=True)
    failures, planned = table["failure_cost_inr"] / 1e5, table["planned_cost_inr"] / 1e5
    ax.barh(table.index, failures, color="#d9541e", height=0.58, label="failures")
    ax.barh(table.index, planned, left=failures + 0.04, color="#9dc3ee", height=0.58, label="planned changes")
    for i, row in table.iterrows():
        ax.annotate(f"₹{row['cost_inr'] / 1e5:.1f} lakh, {row['failures']:.0f} failures", (row["cost_inr"] / 1e5 + 0.04, i), (7, 0),
                    textcoords="offset points", va="center")
    ax.set_yticks(table.index, table["policy"])
    ax.set(xlim=(0, 24.5), xlabel="cost from 1 January to 29 November 2026 (₹ lakh)")
    ax.tick_params(axis="y", length=0)
    ax.legend(loc="lower center", ncol=2, bbox_to_anchor=(0.4, 1.0))
    fig.tight_layout()
    return fig
