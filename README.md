# Telco Churn: Prediction, Targeting ROI and a Retention Experiment

Which telecom customers should get a retention offer, is it worth the money, and how would we prove it works?

> Work in progress. Sections are filled in as each step is built.

## Problem

## Key results

## App

## Approach

## Data

Source: [IBM Telco Customer Churn](https://www.kaggle.com/datasets/blastchar/telco-customer-churn) on Kaggle. The raw file is not stored in this repo.

Each row is one customer: demographics, services, contract, billing, and whether they churned.

| Check | Finding |
|---|---|
| Customers | 7,043, no duplicate IDs |
| Churned | 1,869 (26.5%) |
| Blank `TotalCharges` | 11 rows, all with tenure 0. They have not been billed yet, so the total is set to 0. None of them churned. |
| "No internet service" / "No phone service" labels | Always agree with the main service column, so they are stored as false |

A blank `TotalCharges` at any other tenure makes the build fail, so a new data problem would not be hidden.

**What "churn" means here.** The sources disagree on the time window. The Kaggle description says customers who "left within the last month". [IBM's data dictionary](https://community.ibm.com/community/user/businessanalytics/blogs/steven-macko/2019/07/11/telco-customer-churn-1113) for its version of this 7,043-customer sample says "left the company this quarter", although the same page also says "last month" in places. This project uses the Kaggle definition and treats 26.5% as a monthly rate. That is an assumption, and it is high for a monthly rate. The file has no dates, so it cannot settle the question.

## Model results

## Targeting ROI

## Experiment plan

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
