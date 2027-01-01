# Viva answers

The five questions come from the Torodo report guide. My examples come from Tasks 2 to 5.

## 1. Why did you choose this method and not another one?

In Task 5, 128 of the 710 parts had not failed yet. A normal average can't use them, and leaving them out makes the parts look weaker than they are. Kaplan-Meier uses every part for as long as it was seen, so I started there.

For the wear model I compared five models on parts fitted in 2025. Their scores were almost the same, so I looked at what each one assumes. Cox and Weibull need an effect to be equally strong at every age. The vibration reading is not like that: a high reading is very dangerous early and matters little later. The log-normal model does not need this, so I chose it.

## 2. How do you know your result is right?

My Kaplan-Meier function gives the same numbers as the hand example and as the lifelines library. The model was trained only on what was known on 31 December 2025, and then tested on parts fitted in 2026. It puts the right part first in 80% of pairs.

For the replay I made one more check. Without any rule, it should give what really happened. It gives 154 failures, and the mill had 150 failures and 11 early changes.

I am less sure about two things. After day 120 the model is too hopeful. And nobody can know exactly when a part that was changed early would have failed, so the 27% is an estimate.

## 3. What was the hardest problem, and how did you solve it?

In Task 5, the wrong method gave a number that looked right. The average of the failed Suvarna parts is 181 days, and the curve also says 181. But one is an average and the other is a middle value. Two errors hid each other. When I compared middle with middle, it was 163 against 181. I learned to ask if two numbers measure the same thing before I compare them.

In Task 4 it was separating two changes that happened on the same day. I solved it by looking at the halls that had only one of the two changes.

## 4. What would change if the data were ten times bigger, or wrong in some places?

**Ten times bigger:** the ranges would get smaller. The best change age for a Rudrani shuttle box is now somewhere between 73 and 212 days, and more data would help most there. My Kaplan-Meier function would still be fast enough.

**Wrong in some places:** this was already the case. Nine parts had their two dates swapped. I could prove it, because after the swap every part starts within two days of the one before it. Nine parts also had a "day-10" reading although they never reached day 10. If I had not seen that, the model would have used information from the future.

## 5. Which part did you do without any help?

I worked with Claude, an AI assistant, in all four projects. It did most of the code, the analysis and the text, and I say so in each repository. In Task 3, I chose the labels for the ten difficult pictures alone, before I saw what the inspectors had said, and I got two stains wrong. I also asked a second person to test the labelling guide.

## Questions about Task 5

- **What does the curve say at day 60 in the hand example?** 0.80, the same as at day 40. A part left the study at day 60, but it did not fail. It only makes the group smaller for the next failure.
- **Which input is not known on the day a part is fitted?** The vibration reading. That is why the model starts at day 10.
- **Does the rule still win if a failure costs 30% less?** Yes, but it saves 9% and not 27%. If a failure costs half, the rule no longer pays.
- **How many changes does the rule need in its busiest week?** 12, which is the limit. On average it is 7.
- **Could a fitter explain it?** Yes: find the part and the supplier on the board, count the weeks, and change at 3 weeks if the reading was 2.5 or more.
