# Telco churn: who should get a retention offer?

**Only about 1 in 5 customers.** Sending a $50 offer to the right 19.0% is projected to earn $3,540 per 1,000 customers. Sending it to everyone is projected to lose $26,725. Both figures rest on a save rate nobody has measured, so I recommend testing the offer before rolling it out.

**[Open the live dashboard](https://telco-churn-retention-roi.streamlit.app/)** | [Read the decision memo](docs/decision_memo.md)

## Problem

A telecom company is losing customers and wants to offer some of them a reason to stay. I worked through three questions:

1. Who is likely to leave, and why?
2. Who is worth an offer, once I count what it costs?
3. How would we prove the offer works before paying for it at scale?

## Key results

| Finding | Number | Type |
|---|---|---|
| Customers who churned | 26.5% of customers, 30.5% of monthly billing | Measured |
| Month-to-month customers who churned | 42.7%, against 2.8% on two-year contracts | Measured |
| Churn among the riskiest 10% the model picks | 78.0%, or 2.9 times the average | Measured on test customers |
| Best share of customers to contact | 19.0% | Projected |
| Net profit from contacting them | $4,988 on the 1,409 test customers | Projected |
| The same, scaled per 1,000 customers | $3,540 | Projected, scaled |
| Save rate needed to break even | 14.6% | Projected |
| Customers needed to test the offer | 734 | Calculated |

- **Measured** numbers come straight from the data.
- **Projected** numbers depend on assumptions I chose: a $50 offer, a 20% save rate, 12 months of value and a 50% gross margin. The dataset has no information on any of these.
- **Scaled** numbers are the test set result multiplied by 1,000 / 1,409. They are not a separate measurement.

All amounts are in US dollars. The dataset describes customers in California but does not name a currency.

## Dashboard

You can change the assumptions and watch the answer move: [telco-churn-retention-roi.streamlit.app](https://telco-churn-retention-roi.streamlit.app/). It may take a moment to load.

![Dashboard overview with churn rate, billing lost and churn by contract](docs/images/overview.png)

![Targeting ROI tab with sliders and the projected profit curve](docs/images/targeting_roi.png)

To run it on your machine:

```powershell
pip install -r app/requirements.txt
streamlit run app/streamlit_app.py
```

## Approach

```mermaid
flowchart LR
    A[Kaggle CSV] --> B[DuckDB<br/>raw text]
    B --> C[dbt<br/>clean and test]
    C --> D[Feature table]
    D --> E[Churn drivers]
    D --> F[Churn model]
    F --> G[Expected profit<br/>per customer]
    H[config.yaml<br/>assumptions] --> G
    G --> I[Who to contact]
    I --> J[Experiment design]
    E --> K[Dashboard]
    F --> K
    I --> K
    J --> K
```

One command runs everything. It is built with Python, DuckDB, dbt, scikit-learn, statsmodels and Streamlit. Every business assumption sits in [config.yaml](config.yaml), and every result is saved to [outputs/results.json](outputs/results.json).

### Data

I used the [IBM Telco Customer Churn](https://www.kaggle.com/datasets/blastchar/telco-customer-churn) dataset: 7,043 customers of a fictional company, one row each. The raw file is not in this repo.

- **Blank totals.** 11 customers have no `TotalCharges`. All 11 have zero months of tenure, so they had not been billed yet. I set their total to 0. A blank anywhere else makes the build fail.
- **What "churn" means.** The sources disagree. Kaggle says customers who "left within the last month". [IBM's data dictionary](https://community.ibm.com/community/user/businessanalytics/blogs/steven-macko/2019/07/11/telco-customer-churn-1113) for its version of the data says "this quarter". I used the Kaggle definition. 26.5% is high for a single month, so I may be wrong, and the file has no dates to check.

### What goes with churn

- **Contract.** This is the biggest gap. Month-to-month customers are 55.0% of the base and 88.6% of churn.
- **Tenure.** It matters mainly without a contract. Month-to-month churn falls from 51.4% in the first year to 26.0% after four years. On a contract it stays between 5.6% and 7.7%.
- **Payment.** Electronic check payers churn at 45.3%. Among month-to-month customers alone it is 53.7%, against 31.6% to 34.1% for other methods.
- **Internet.** Fiber customers churn at 41.9% and DSL customers at 19.0%. The data does not say why.
- **Add-ons.** Internet customers with online security churn at 14.6%. Without it, 41.8%. Streaming TV makes little difference (30.1% and 33.5%).

![Churn rate by tenure, split by contract type](outputs/figures/churn_by_tenure_and_contract.png)

These are patterns, not causes. People who plan to stay may be the ones who sign contracts.

## Model results

I held back 1,409 customers and measured the model on them once the choices were made. Their churn rate is 26.5%.

| Who we contact | Churned | 95% interval | Share of all churners reached | Compared with random |
|---|---|---|---|---|
| Riskiest 10% (141) | 78.0% | 70.5% to 84.1% | 29.4% | 2.9x |
| Riskiest 20% (282) | 65.6% | 59.9% to 70.9% | 49.5% | 2.5x |
| Riskiest 30% (423) | 59.8% | 55.1% to 64.4% | 67.6% | 2.3x |

**I kept logistic regression.** Gradient boosting did no better in cross-validation (PR-AUC 0.661 against 0.665). On the test customers, logistic regression has a ROC-AUC of 0.849 and a PR-AUC of 0.675.

**I checked the probabilities, not just the ranking,** because the next step multiplies them by money. My first version looked fine on average but was wrong about the newest customers. It predicted 46.2% churn in the first month or less, and 60.7% left. The model assumed risk falls in a straight line with tenure, but it drops fast at the start. Using the log of tenure moved the prediction to 57.4%.

On the test customers, predictions are now off by 2.3 points on average across ten risk groups. They are still too high at 2 to 3 months of tenure: 57.3% predicted, 49.4% actual, from only 85 customers.

![Predicted risk against actual churn](outputs/figures/model_calibration.png)

## Targeting ROI

> Every dollar figure here is **projected** from the assumptions in [config.yaml](config.yaml).

A customer gets the offer only if it is expected to make money:

`churn risk x save rate x (monthly charges x months of value x gross margin) - offer cost`

| Plan | Customers contacted | Projected net profit, test set (1,409) | Projected net profit, scaled per 1,000 |
|---|---|---|---|
| **Expected profit above zero** | 268 (19.0%) | **$4,988** | **$3,540** |
| Same number, highest risk first | 268 (19.0%) | $3,846 | $2,729 |
| Same number, picked at random | 268 (19.0%) | -$7,162 | -$5,083 |
| Everyone | 1,409 (100%) | -$37,655 | -$26,725 |

![Projected net profit by share of customers contacted](outputs/figures/profit_curve.png)

- **Ranking by profit beats ranking by risk.** Some risky customers have small bills. For 28.6% of customers, the offer cannot pay off at any level of risk.
- **The model part holds up.** If I swap predicted risk for who really left, the plan earns $3,919 per 1,000 (projected, scaled, 95% interval $2,779 to $5,114). This checks the model. It does not check the save rate.

### What if I'm wrong?

This is the part I would show a manager first. I change one assumption at a time. The last column is what happens if we contact the original 19.0% and the assumption turns out to be wrong. All dollars are projected and scaled per 1,000 customers.

| Assumption | Value | Best share to contact | Best plan earns | Original plan earns |
|---|---|---|---|---|
| Base case | | 19.0% | $3,540 | $3,540 |
| Save rate (base 20%) | 10% | 0.7% | $13 | -$2,985 |
| | 30% | 27.6% | $11,060 | $10,065 |
| Offer cost (base $50) | $25 | 35.0% | $9,965 | $8,295 |
| | $100 | 0.7% | $26 | -$5,970 |
| Gross margin (base 50%) | 40% | 11.8% | $1,298 | $930 |
| | 60% | 23.0% | $6,320 | $6,150 |
| Months of value (base 12) | 3 | 0.0% | $0 | -$6,248 |
| | 6 | 0.7% | $13 | -$2,985 |

The plan needs a save rate of at least 14.6%, or 8.7 months of value, to break even. Below either one it loses money.

## Experiment plan

I have not run a real experiment. This is the design. The full version is in [docs/experiment_plan.md](docs/experiment_plan.md).

- **Who:** the customers the model selects, split 50 / 50 at random. Half get the offer, half do not.
- **What I'd measure:** churn after 30 days. I'd also watch revenue per customer, offer cost per saved customer, and support tickets.
- **How many:** 734 customers, 367 in each group. That is enough to detect a 10-point drop from a 67.5% churn rate.
- **Why 10 points:** the offer has to cut churn by 9.6 points to pay for itself. A smaller drop would lose money even if it were real.
- **When to ship:** only if the drop is statistically significant, at least 9.6 points, and nothing else gets worse beyond the agreed limits.

I also ran the analysis on **simulated** data to check that it works. With the 20% save rate built in, the simulated drop is 11.7 points (95% interval 4.6 to 18.6). That says nothing about whether the offer works, because I assumed it does.

## Limitations

- **The save rate is a guess.** So are the offer cost, margin and months of value. The profit depends on all four.
- **The data is one snapshot.** There are no dates, so I can't test the model on a later month or see trends.
- **The churn window is unclear.** It could be a month or a quarter. The profit formula stays the same, but the experiment would need a 90-day window.
- **One save rate for everyone.** Some customers will respond better than others, and the riskiest may be the hardest to keep.
- **A saved customer may leave later.** A 30-day test can't show whether they stay long enough to pay back the offer.
- **The company is fictional.** The method carries over to real data. The numbers don't.

## How to run

You need Python 3.11 or newer. I used 3.12. These commands are for PowerShell, from the repo folder. On Mac or Linux, activate with `source .venv/bin/activate`.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
kaggle datasets download blastchar/telco-customer-churn -p data/raw --unzip
python run_pipeline.py
pytest
```

The download needs a free Kaggle account and an API token. You can also put the CSV in `data/raw/` by hand.

## What I'd do next

1. Ask the business for real offer costs and margins, and replace my guesses.
2. Run the experiment.
3. Use the results to learn who responds to the offer, not just who is likely to leave.
4. Get dated data, so I can settle the churn window and test the model on a later month.
5. Try a cheaper offer. At $25, the projected best share to contact rises from 19.0% to 35.0%.
