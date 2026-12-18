# Experiment plan: does the retention offer work?

**Status: design only. No real experiment has been run.** Numbers come from `outputs/results.json`. Dollar figures are projected from the assumptions in `config.yaml`.

## Why run a test

The targeting plan is projected to be profitable only if the offer saves enough customers. The 20% save rate behind it is a guess. This test measures it before any rollout.

## Hypothesis

Among customers the model selects, making the $50 offer lowers 30-day churn compared with making no offer.

- **Null hypothesis:** the offer makes no difference to churn.
- **Test:** two-sided, alpha 0.05, power 0.80.

## Design

| Item | Choice |
|---|---|
| Who is in the test | Customers whose expected profit from the offer is above zero (19.0% of customers) |
| Unit of randomization | Individual customer, because churn and billing happen per customer |
| Control | No offer, normal service |
| Treatment | The $50 retention offer |
| Split | 50 / 50, assigned at random once and never changed |
| Analysis | Everyone is analyzed in the group they were assigned to, whether or not they used the offer |

Customers must be scored and assigned **before** they decide to leave. Staff handling cancellations should not be able to see or change the assignment.

## Metrics

**Primary:** 30-day churn rate.

The Kaggle description says churn means the customer "left within the last month", so the model's churn rate can serve as a 30-day baseline without stretching it. IBM's own data dictionary says "this quarter" instead. If that is right, the same sample size applies but the window should be 90 days. Check this against company data before launch.

**Guardrails.** The limits are proposals to agree with the business before launch.

| Guardrail | Why | Proposed limit |
|---|---|---|
| Revenue per customer (ARPU), excluding the offer cost | The offer should not lead customers to downgrade | No more than 2% below control |
| Offer cost per saved customer | The offer must cost less than a saved customer is worth | Below $528, the average projected value of a targeted customer |
| Support tickets per customer | The offer should not create confusion or complaints | No more than 10% above control |

**Follow-up:** churn at 90 and 180 days, and at 9 months. The projected profit needs a saved customer to stay about 8.5 months to break even, and a 30-day test cannot show that.

## Why the test is built around a 10-point drop

The main sample size is tied to the **break-even point**, not to a convenient round number.

- In the targeted group, 67.5% of test set customers churned. That is the baseline.
- The offer needs to save 14.2% of would-be churners to pay for itself (based on actual churn in the test set). That is 14.2% of 67.5%, or a **9.6-point drop** in churn.
- A drop smaller than that loses money even if it is real. Paying for a much larger test to detect a 3-point drop would not change the decision.
- 10 points is the first round number above break-even. If the 20% save rate is right, the true drop would be 13.5 points, so the test has room to find it.

The break-even point moves with the assumptions. A cheaper offer or a higher margin lowers it, and the sample size should then be recalculated.

## Sample size and duration

| Smallest drop to detect | Same as a save rate of | Per arm | Total | Enrollment | Time to result |
|---|---|---|---|---|---|
| 3 points | 4.4% | 3,911 | 7,822 | 33 monthly waves | about 990 days |
| 5 points | 7.4% | 1,427 | 2,854 | 9 monthly waves | about 270 days |
| 8 points | 11.8% | 567 | 1,134 | 1 wave | 30 days |
| **10 points (main)** | **14.8%** | **367** | **734** | **1 wave** | **30 days** |

![Customers needed by effect size](../outputs/figures/experiment_sample_size.png)

**How duration is estimated.** Scaling the test set up to the full file of 7,043 customers gives about 1,340 customers in the segment now. About 205 more would enter each month, estimated from targeted customers in their first month. The file has no dates, so that monthly number is a rough stand-in. Add time for setup and sending offers.

The main test costs up to $18,350 in offers (367 x $50). Enrolling the whole segment of 1,340 instead would detect a 7.3-point drop.

## Decision rule, written before the test

1. **Check the split.** If the groups are clearly not 50 / 50, stop and find the bug before reading results.
2. **Ship** if all three hold:
   - churn is lower with the offer and p < 0.05
   - the measured drop is at least 9.6 points (break-even)
   - every guardrail holds
3. **Don't ship, but try a cheaper offer** if churn fell reliably but by less than 9.6 points.
4. **Don't ship** if there is no reliable drop, or if a guardrail fails.

Results are read once, after the last customer's 30 days are up. Stopping early because the numbers look good would raise the false positive rate.

### What this rule gets right and wrong

Estimated from 20,000 simulated tests for each row, with 367 customers per arm:

| True drop in churn | Chance of a significant drop | Chance we ship |
|---|---|---|
| 0 points | 2.5% | 0.3% |
| 5 points (loses money) | 29.5% | 9.4% |
| 9.6 points (break-even) | 76.9% | 49.0% |
| 10 points | 80.4% | 53.6% |
| 13.5 points (our assumption) | 96.4% | 85.6% |

The rule is strict: 80% power is the chance of finding a real 10-point effect, not the chance of shipping. Near break-even, shipping is close to a coin flip. That is acceptable, because the profit there is close to zero either way. These chances assume the guardrails hold.

## Simulated analysis

> **SIMULATED, not a real result.** Customers are drawn at random from the targeted test set, and the offer is assumed to save 20% of would-be churners. A positive result here is built in by that assumption. It shows how the analysis works and is not evidence that the offer works.

| | Control | Offer |
|---|---|---|
| Customers | 367 | 367 |
| 30-day churn | 65.9% | 54.2% |

- **Drop in churn:** 11.7 points, 95% confidence interval 4.6 to 18.6 points, p = 0.001
- **Offer cost per saved customer:** $427, below the $528 limit
- **Decision under the rule:** ship, if the guardrails hold. ARPU and support tickets are not simulated.

The interval starts at 4.6 points, below the 9.6-point break-even. So even this good-looking result would show that the offer works, without proving that it pays. A real rollout should keep a small control group to keep measuring.

## Limits of this design

- The baseline comes from 268 targeted customers in one snapshot and could differ in live use.
- Customers may respond differently. The test measures the average effect only.
- Break-even depends on 12 months of value and a 50% margin, which are both assumptions.
