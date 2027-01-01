# Learning from lives that are not over

A part that is still running has not failed *yet*. If you throw it away, you keep mostly the short lives and your parts look worse than they are. If you pretend it failed today, you make the same mistake in another way. These records are called **censored**.

**Kaplan-Meier by hand.** Five parts: failed at day 40, still running at day 60, failed at day 90, failed at day 120, still running at day 150.

| Day | At risk | Failed | Share surviving this day | Survival so far |
| --- | --- | --- | --- | --- |
| 40 | 5 | 1 | 4/5 | 0.80 |
| 90 | 3 | 1 | 2/3 | 0.53 |
| 120 | 2 | 1 | 1/2 | 0.27 |

The part that left the study at day 60 counts as "at risk" at day 40 and not at day 90. That is the whole trick.

**When to change a part.** If you always change at age *a*, the long-run cost each day is

cost(a) = (planned cost x S(a) + failure cost x (1 - S(a))) / (average time a part runs before it fails or reaches a)

where S(a) is the chance of surviving to age a, and the average time is the area under S from 0 to a. The best age is where this cost is lowest. If failures do not become more likely with age, there is no best age, and planned changes are a waste.
