# Telco Churn: Prediction, Targeting ROI and a Retention Experiment

Which telecom customers should get a retention offer, is it worth the money, and how would we prove it works?

> Work in progress. Sections are filled in as each step is built.

## Problem

## Key results

## Dashboard

An interactive dashboard with a targeting ROI simulator and an experiment calculator. Run it locally with:

```powershell
streamlit run app/streamlit_app.py
```

## Approach

## Data

Source: [IBM Telco Customer Churn](https://www.kaggle.com/datasets/blastchar/telco-customer-churn) on Kaggle. The raw file is not stored in this repo.

All amounts in this project are in US dollars. The dataset describes customers in California but does not name a currency.

Each row is one customer: demographics, services, contract, billing, and whether they churned.

| Check | Finding |
|---|---|
| Customers | 7,043, no duplicate IDs |
| Churned | 1,869 (26.5%) |
| Blank `TotalCharges` | 11 rows, all with tenure 0. They have not been billed yet, so the total is set to 0. None of them churned. |
| "No internet service" / "No phone service" labels | Always agree with the main service column, so they are stored as false |

A blank `TotalCharges` at any other tenure makes the build fail, so a new data problem would not be hidden.

**What "churn" means here.** The sources disagree on the time window. The Kaggle description says customers who "left within the last month". [IBM's data dictionary](https://community.ibm.com/community/user/businessanalytics/blogs/steven-macko/2019/07/11/telco-customer-churn-1113) for its version of this 7,043-customer sample says "left the company this quarter", although the same page also says "last month" in places. This project uses the Kaggle definition and treats 26.5% as a monthly rate. That is an assumption, and it is high for a monthly rate. The file has no dates, so it cannot settle the question.

## Churn drivers

Churned customers made up 26.5% of the base and 30.5% of monthly billing ($139,131 of $456,117).

- **Contract is the biggest divide.** Month-to-month customers churn at 42.7%, against 11.3% on one-year and 2.8% on two-year contracts. They are 55.0% of customers but 88.6% of churn.
- **Tenure matters mainly without a contract.** Month-to-month churn falls from 51.4% in the first year to 26.0% after four years. Customers on a contract stay between 5.6% and 7.7% at every tenure.
- **Electronic check payers churn at 45.3%**, more than twice any other method. Part of that is contract mix, but among month-to-month customers alone it is still 53.7%, against 31.6% to 34.1% for the rest.
- **Fiber customers churn at 41.9%, DSL at 19.0%.** The gap holds among month-to-month customers (54.6% against 32.2%). The data does not say whether price, quality or competition is behind it.
- **The type of add-on matters.** Among internet customers, churn is 14.6% with online security and 41.8% without. Tech support looks similar (15.2% and 41.6%). Streaming TV makes little difference (30.1% and 33.5%).

![Churn rate by tenure, split by contract type](outputs/figures/churn_by_tenure_and_contract.png)

![Churn rate with and without each add-on](outputs/figures/churn_by_add_on_type.png)

These are patterns, not causes. Customers who already plan to stay may be the ones who sign contracts and buy add-ons, so moving someone to a contract would not necessarily cut their risk to 2.8%. More charts are in [outputs/figures](outputs/figures).

## Model results

Measured on 1,409 customers the model never saw. The base churn rate there is 26.5%.

| Customers contacted | Churners among them (precision) | 95% interval | Share of all churners reached (recall) | Lift over random |
|---|---|---|---|---|
| Riskiest 10% (141) | 78.0% | 70.5% to 84.1% | 29.4% | 2.9x |
| Riskiest 20% (282) | 65.6% | 59.9% to 70.9% | 49.5% | 2.5x |
| Riskiest 30% (423) | 59.8% | 55.1% to 64.4% | 67.6% | 2.3x |

ROC-AUC is 0.849 and PR-AUC is 0.675.

![Share of churners reached by share of customers contacted](outputs/figures/model_gains.png)

**Why logistic regression.** Tuned gradient boosting did not beat it in cross-validation (PR-AUC 0.661 against 0.665), so the simpler model was kept. The choice was made on training data only. On the test set the two are nearly identical.

**Can the probabilities be trusted?** The targeting step multiplies them by money, so this matters more than ranking.

- The first version looked well calibrated overall but hid a problem. It predicted 46.2% churn for customers in their first month or less, and the actual rate was 60.7%. It assumed risk changes in a straight line with tenure, when it really drops fast early on.
- Using the log of tenure raised that prediction to 57.4% and improved ranking too.
- Standard recalibration (sigmoid and isotonic) gave no meaningful improvement after that, so none is applied.
- On the test set, predicted and actual churn differ by 2.3 points on average across ten risk groups. The riskiest group was predicted at 76.3% and churned at 78.0%.
- Some error remains for very new customers. At 2 to 3 months of tenure the model predicts 57.3% and the actual rate is 49.4%, from only 85 test customers. Cross-validation shows the same direction (53.7% against 49.6%).

![Predicted risk against actual churn](outputs/figures/model_calibration.png)

**What the model relies on.** Tenure matters most, then internet type and contract type. Everything else adds little once those are known. Monthly charges add almost nothing, because the bill is mostly determined by the services a customer has. Importance shows what helps prediction, not what causes churn.

## Targeting ROI

> Every dollar figure in this section is **projected**. It depends on assumptions in [config.yaml](config.yaml) that the dataset cannot confirm: a $50 offer, a 20% save rate, 12 months of value per saved customer and a 50% gross margin.

A customer gets the offer only if the expected profit is above zero:

`churn risk x save rate x (monthly charges x months of value x gross margin) - offer cost`

| Plan | Customers contacted | Net profit, test set (1,409 customers) | Net profit, scaled per 1,000 customers |
|---|---|---|---|
| **Expected profit above zero** | 268 (19.0%) | **$4,988** | **$3,540** |
| Same number, highest churn risk | 268 (19.0%) | $3,846 | $2,729 |
| Same number, at random | 268 (19.0%) | -$7,162 | -$5,083 |
| Everyone | 1,409 (100%) | -$37,655 | -$26,725 |

The scaled column is the test set result multiplied by 1,000 / 1,409. It is not a separate measurement. Net profit is the total for one campaign, earned over the 12 months of value, or about $416 a month for the test set ($295 scaled per 1,000).

![Projected net profit by share of customers contacted](outputs/figures/profit_curve.png)

**Does it hold up against actual churn?** Replacing predicted risk with who really churned gives $5,522 for the test set, or $3,919 scaled per 1,000 (95% interval $2,779 to $5,114). The interval covers the luck of which customers are in the test set, not wrong assumptions. This checks the churn model, not the save rate.

**Ranking by profit beats ranking by risk.** Both plans contact 268 customers, but the profit ranking skips risky customers with small bills. For 28.6% of customers, the bill is too small for the offer to pay off at any churn risk.

### What if the assumptions are wrong?

One assumption changes at a time. All dollars are projected and scaled per 1,000 customers. The last column shows the cost of being wrong: we contact the original 19.0%, then the assumption turns out differently.

| Assumption | Value | Best share to contact | Net profit, best plan | Net profit, original plan |
|---|---|---|---|---|
| Base case | | 19.0% | $3,540 | $3,540 |
| Save rate | 10% | 0.7% | $13 | -$2,985 |
| | 30% | 27.6% | $11,060 | $10,065 |
| Offer cost | $25 | 35.0% | $9,965 | $8,295 |
| | $100 | 0.7% | $26 | -$5,970 |
| Gross margin | 40% | 11.8% | $1,298 | $930 |
| | 60% | 23.0% | $6,320 | $6,150 |
| Months of value | 3 | 0% | $0 | -$6,248 |
| | 6 | 0.7% | $13 | -$2,985 |

The plan breaks even at a 14.6% save rate, or at 8.7 months of value, with everything else unchanged. Below either one it loses money. The save rate is a guess, so the next step is an experiment, not a rollout.

## Experiment plan

The 20% save rate is a guess, so the recommendation is to test the offer before rolling it out. No real experiment has been run. Full design: [docs/experiment_plan.md](docs/experiment_plan.md).

- **Setup:** customers the model selects are split 50 / 50 at random between the $50 offer and no offer.
- **Primary metric:** 30-day churn. Guardrails are revenue per customer, offer cost per saved customer, and support tickets.
- **Sample size:** 367 customers per arm (734 in total) to detect a 10-point drop from a 67.5% baseline, at alpha 0.05 and 80% power. About 1,340 customers would qualify today (scaled up from the test set), so it fits in one wave with results after 30 days.
- **Why 10 points:** the offer has to cut churn by 9.6 points to pay for itself. Smaller drops would lose money even if they were real.
- **Decision rule, set in advance:** ship only if the drop is statistically significant, at least 9.6 points, and the guardrails hold.

![Customers needed by effect size](outputs/figures/experiment_sample_size.png)

A **simulated** run of the analysis, which assumes the 20% save rate is true, gives an 11.7-point drop (95% interval 4.6 to 18.6). It shows how the analysis works and is not evidence that the offer works.

## Limitations

## How to run

Needs Python 3.11+ (developed on 3.12). Commands are for PowerShell, from the repo root. On Mac or Linux, activate with `source .venv/bin/activate`.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
kaggle datasets download blastchar/telco-customer-churn -p data/raw --unzip
python run_pipeline.py
pytest
```

The download needs a free Kaggle account and API token. You can also download the CSV by hand into `data/raw/`.

## What I'd do next
