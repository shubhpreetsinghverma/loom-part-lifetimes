# Model card: part wear model

| | |
| --- | --- |
| **What it does** | Estimates the chance that a picker or shuttle box is still good after any number of days |
| **Made by** | Shubhpreet Singh Verma, January 2027, for Tantuvi Textiles (fictional) |
| **Type** | Log-normal survival model (`lifelines`), five inputs. Code: `model.py` |
| **Inputs** | Supplier, type of part, loom speed, humidity, vibration reading on day 10 |
| **When it can be used** | From day 10, when the reading exists. Before that, use the weeks on the board |
| **Trained on** | 546 parts fitted from January 2023 to December 2025 that lived past day 10 |
| **Tested on** | 151 parts fitted in 2026 that lived past day 10 |

## Use it for

- Deciding which parts to change first when there are more than 12 to change
- Checking the weeks on the board again every three months

## Do not use it for

- Safety decisions, or as the only reason to keep a part that looks worn
- Parts from a new supplier, a new type of loom, or speeds outside 148 to 180 rpm
- Judging fitters. It knows nothing about how a part was fitted

## How good it is

| Test on 2026 | |
| --- | --- |
| Ranking (0.5 is guessing, 1 is perfect) | 0.80 (95% range 0.76 to 0.85) |
| The same without the reading | 0.62 |
| Predicted and real share still good at day 120 | 64% and 61% |
| Predicted and real share still good at day 180 | 38% and 30% |

## Known limits

1. **Too hopeful after day 120**, most of all for parts with a middle reading.
2. **It understates very high readings.** Above 2.5, follow the board and not the model.
3. **The data is a record, not an experiment.** The model shows that parts on fast looms live shorter. It does not prove that slowing a loom down will help.
4. **Nine readings in the file cannot be real** (see `data_log.md`). Somebody should check how the reading gets into the system.
5. **48 parts were changed early** because of "a feeling". The model assumes that this tells us nothing about their condition.

## When to train it again

- After three months with the new rule
- When a new supplier, type of part or loom arrives
- When more than 1 in 5 pickers, or 2 in 5 shuttle boxes, break before their age on the board although their reading was below 2.5

All data is synthetic. I worked with Claude, an AI assistant, on the code and the text.
