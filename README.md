# Task 5: Part Lifetime (Survival) Analysis

**Shubhpreet Singh Verma** · Torodo, AI & Machine Learning

When a picker or a shuttle box breaks on a running loom at Tantuvi Textiles (a fictional weaving mill), the cloth under it is ruined. Changing a part too early wastes a good part. I used 710 part histories to find the right age to change each part, and turned it into a rule that fits on a board.

| Change the part at this age | Suvarna | Rudrani |
| --- | ---: | ---: |
| Picker | 12 weeks | 10 weeks |
| Shuttle box | 21 weeks | 15 weeks |
| **Vibration reading on day 10 is 2.5 or more** | **3 weeks** | **3 weeks** |

At most 9 planned changes a week, the most overdue part first. That keeps 3 of the 12 places free for parts that break.

**Start with** [part_lifetimes.ipynb](part_lifetimes.ipynb), which goes from the raw list to my advice for the workshop ([open it in Colab](https://colab.research.google.com/github/shubhpreetsinghverma/loom-part-lifetimes/blob/main/part_lifetimes.ipynb)). [analysis.ipynb](analysis.ipynb) has the wear model, the test on 2026 and the replay.

## Results

![Survival curves by supplier](figures/survival_by_supplier.png)

| Part | Supplier | Half are gone after (95% range) | If unfinished parts are left out | Cheapest change age (range) |
| --- | --- | ---: | ---: | ---: |
| Picker | Rudrani | 105 days (96 to 116) | 99 | 67 days (40 to 72) |
| Picker | Suvarna | 168 days (150 to 177) | 157 | 85 days (59 to 126) |
| Shuttle box | Rudrani | 159 days (130 to 181) | 144 | 87 days (73 to 212) |
| Shuttle box | Suvarna | 219 days (192 to 249) | 181 | 147 days (127 to 294) |

**2026, played again with each rule.** The rules were learned only from what was known on 31 December 2025.

| Policy | Planned changes | Failures | Cost | Saving (95% range) |
| --- | ---: | ---: | ---: | ---: |
| What really happened | 11 | 150 | ₹17.7 lakh | |
| Simple age rule | 240 | 67 | ₹14.6 lakh | 18% (8 to 25) |
| **Age rule + day-10 reading (the board above)** | 296 | 40 | **₹12.9 lakh** | **27% (20 to 33)** |
| Model rule, its own age for each part | 278 | 33 | ₹11.6 lakh | 35% (27 to 41) |

![Replay of 2026](figures/replay.png)

- **Is Rudrani really cheaper?** Not for pickers: even with the full 18% off, they cost 37% more for each day they run. For shuttle boxes probably not (19% more), but the range includes a draw.
- **What wears parts out?** A high day-10 reading is the strongest sign. After that come the supplier and the loom speed. I see no effect of humidity.
- **Is the day-10 reading worth taking?** Yes. It lifts the model's ranking score on 2026 from 0.62 to 0.80.

**What I am less sure about:** the model is too hopeful after day 120. The replay has to estimate when a part that was changed early would have failed. And if a failure costs only half of what `costs.csv` says, the rule no longer pays.

## Data

All 710 records are used. Nine had their two dates swapped, and I corrected them: afterwards every part in the mill starts 0 to 2 days after the one before it. 128 parts had not failed (48 planned changes, 80 still running) and are kept as unfinished lives. The details are in [data_log.md](data_log.md).

## Run it

```
git clone https://github.com/shubhpreetsinghverma/loom-part-lifetimes && cd loom-part-lifetimes
pip install -r requirements.txt
python run_all.py
pytest -q
```

`run_all.py` makes every table and chart again in about four minutes. I used Python 3.11 and 3.13.

## Files

| File | What it is |
| --- | --- |
| `part_lifetimes.ipynb` | From the raw list to my advice: cleaning, curves, the wrong way, 60, 90 or 120 days |
| `analysis.ipynb` | The detailed evidence: hand example, models, test on 2026, change ages, replay, Rudrani |
| `workshop_note.pdf` | Two pages for the workshop manager, with the board |
| `model_report.md`, `model_card.md` | How good the model is, what matters, and what it must not be used for |
| `data_log.md` | Every check and correction |
| `policy_replay.csv` | Cost and failures for each policy |
| `survival.py` | Cleaning, my Kaplan-Meier function and the cost formula |
| `change_age.py`, `model.py`, `evaluate.py`, `replay.py`, `charts.py` | Change ages, wear model, tests, replay and charts |
| `tests/` | 25 tests, which run on GitHub at every push |
| `results/`, `figures/` | The tables and charts behind the numbers above. `results/due_now.csv` lists the parts that are overdue |
| `internship_report.pdf`, `slides.pdf`, `viva_answers.md` | My internship report, slides and viva answers |
| `data/`, `docs/` | The kit from Torodo, unchanged |

All data is synthetic. Do not use this model for safety decisions about real machines. I worked with Claude, an AI assistant, on the code, the analysis and the text.
