# Decision memo: should we send a retention offer, and to whom?

Data: IBM Telco Customer Churn sample, 7,043 customers. All amounts in US dollars. Dollar figures marked "projected" depend on the assumptions listed at the end.

## Problem

About 1 in 4 customers (26.5%) churned, and they took 30.5% of monthly billing with them ($139,131 of $456,117). The obvious idea is a discount to keep people. The question I wanted to answer is narrower: who is it worth offering a discount to, and how do we know it works before we spend money on it?

## Evidence

- **Churn is mostly a month-to-month problem.** Month-to-month customers are 55% of the base but 88.6% of churn. They churn at 42.7%, against 2.8% on two-year contracts.
- **Payment method stands out.** Customers paying by electronic check churn at 53.7% even among month-to-month customers, compared with 31.6–34.1% for other payment methods.
- **The model finds the right people.** The riskiest 10% it picks churn at 78%, which is 2.9x the average.
- **Offering everyone the discount loses money.** With a $50 offer, it's projected to lose $26,725 per 1,000 customers, mostly paying people who would have stayed anyway.
- **Targeting by expected profit pays.** Contacting the 19% of customers with positive expected profit is projected to make $3,540 per 1,000 customers. The same number of customers picked at random is projected to lose $5,083 per 1,000.
- **But the result is fragile.** It needs a save rate of at least 14.6%. At 10%, the same plan loses $2,985 per 1,000. If the offer costs $100 instead of $50, it loses $5,970 per 1,000.

## Recommendation

Don't launch the offer yet. Run a test first.

1. **Confirm the two numbers we guessed:** the real cost of the offer and our gross margin. If either is much worse than assumed, stop here.
2. **Run a 30-day A/B test** on 734 customers from the targeted group (367 offer, 367 control). The group churns at about 67.5% today, so the offer has to cut that by at least 9.6 points to pay for itself.
3. **Ship only if** the drop is statistically significant, at least 9.6 points, and the guardrails hold.

Separately, I'd look at moving electronic check customers to auto-pay. It may be cheaper than a discount and worth its own small test. I can't tell from this data whether the payment method causes churn or just goes along with it.

## Expected impact

Projected, not measured: if the test confirms a save rate around 20%, targeting the right 19% is worth about $3,540 per 1,000 customers over a year, roughly $295 a month. That's a modest number. The bigger value is avoiding the $26,725 per 1,000 loss of a blanket discount.

## Risks and what the data can't tell us

- The save rate, offer cost, margin and months of value are assumptions. The dataset has no offer data at all.
- The dataset's own documentation disagrees on whether churn means "left this month" or "left this quarter". I used monthly, following the Kaggle description.
- The model is slightly off for customers at 2–3 months of tenure (predicts 57%, actual 49%, on 85 customers), so it may overvalue offers to them.
- Contract type, add-ons and payment method all go along with churn, but that doesn't mean changing them would reduce it. Loyal customers may simply choose longer contracts.
- One save rate for everyone is a simplification. The riskiest customers may be the hardest to keep.

## How we'd measure success

- Primary: 30-day churn in the targeted group, offer vs control.
- Guardrails: ARPU no more than 2% lower, support tickets no more than 10% higher (both proposed limits).
- After rollout: actual cost per saved customer compared with what each saved customer brings in.

Assumptions used: $50 offer, 20% save rate, 50% gross margin, 12 months of value. The dashboard's Targeting ROI tab lets you change all four.
