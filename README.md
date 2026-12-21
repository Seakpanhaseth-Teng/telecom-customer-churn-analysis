# Telecom Customer Churn Analysis

**Why do mobile subscribers leave, who is likely to leave next, and what should the operator do about it?**

| | |
|---|---|
| **Domain** | Telecommunications, customer analytics |
| **Data** | 9,239 prepaid and postpaid subscribers, 181,000 subscriber-months of usage, 5,300 complaints and network quality by province, January 2023 to June 2026 |
| **Tools** | Python (pandas, scikit-learn, matplotlib), SQL (SQLite, PostgreSQL) |
| **Deliverables** | Churn analysis, cohort retention curves, two explainable models, retention business case, one-page memo |
| **Relevant roles** | Data Analyst, Customer Analytics, CRM Analyst, Business Analyst |

## Summary

A Cambodian mobile operator loses **2.5% of its subscribers every month** (2.9% prepaid, 1.4% postpaid): about 27% of the base each year. In 2025, 1,489 subscribers left, taking **$121,000 a year** of revenue. The analysis finds why, builds a model that lets the call centre **reach 70% of next quarter's leavers by contacting only 10% of subscribers**, and estimates three retention actions worth about **$40,000 a year**, a third of the revenue lost.

## Key findings

1. **Usage falls before people leave.** Data use falls by more than half in the two months before a subscriber leaves: an early warning the company can act on.
2. **Contracts end, customers leave.** Postpaid churn is 0.6% a month during a contract and **8% in months 12 and 13**, when the 12-month contract ends.
3. **Slow complaints double churn.** When a complaint takes more than 7 days, 17% of customers leave within 90 days, against 8% when it is fixed quickly.
4. **The network matters.** Remote provinces with the slowest networks churn about twice as much as Phnom Penh. A five-month network problem in Battambang in 2025 doubled churn there.
5. **Dealer sales bring short-lived customers.** 35% of prepaid SIMs sold by dealers leave within 3 months, against 13 to 16% from own shops and online.
6. **A price change had a cost.** After the Monthly Data 5 plan's price rose, its churn ran about 1 point a month higher from July to October 2025.
7. **Some differences are noise.** Gender and handset type make no real difference.

## The model

- **No leakage:** one row per subscriber at a snapshot date. Inputs use only what was known on that date (usage trends, tenure, plan, complaints, network quality, contract timing); the outcome is whether the subscriber left in the **next 3 months**. An automated check confirms the inputs do not change when all later data is removed.
- **Honest testing:** trained on four snapshots (December 2024 to September 2025) and tested on a **later** one (December 2025), the way the model would be used in practice.
- **The right metrics:** only about 5% leave within 3 months, so predicting "nobody leaves" is about 94% accurate and useless. The models are judged on how many leavers the call centre reaches within its capacity.

| Test period (snapshot December 2025) | Logistic regression | Decision tree (depth 4) |
|---|---|---|
| ROC AUC | 0.88 | 0.85 |
| Leavers reached by calling the riskiest 10% | 70% | 71% |

The logistic regression builds the call list; the tree's rules explain it to managers in plain terms.

## Recommendations

| Action | What to do | Net value a year |
|---|---|---|
| **1. Monthly save list** | Call the 10% with the highest risk score (about 490 a month) with a small bonus offer | ~$23,000 |
| **2. Postpaid renewal offer** | Offer a renewal deal at month 10 of each contract | ~$11,000 |
| **3. Complaints fixed within 7 days** | Make 7 days the target; escalate network complaints on day 3 | ~$6,000 |

Values use 12 months of each subscriber's revenue and stated success rates. These are assumptions, so the [memo](docs/recommendations_memo.md) recommends a **3-month pilot with a control group** to measure the real effect before rolling out.

## Charts

![Share of leavers reached against share of subscribers contacted](docs/images/model_gain_curve.png)

![Postpaid churn by months since activation](docs/images/postpaid_contract_end.png)

![Churn after a complaint, by resolution time](docs/images/complaints_and_churn.png)

![Estimated value of each retention action](docs/images/retention_action_value.png)

## Repository structure

```
telecom-customer-churn-analysis/
├── data/raw/                  # plans, subscribers, monthly usage, complaints, network quality
├── docs/
│   ├── recommendations_memo.md  # one-page memo for management
│   ├── metric_definitions.md  # churn, retention, ARPU and model metrics, defined
│   ├── data_dictionary.md     # with an entity-relationship diagram
│   └── images/
├── notebooks/analysis.ipynb   # churn analysis, cohorts, drivers, models, business case
├── sql/
│   ├── schema.sql, postgres_schema.sql
│   └── analysis.sql           # business questions, each answered and explained
├── src/
│   ├── churn_features.py      # snapshot features and the two models
│   ├── sql_runner.py          # runs analysis.sql block by block
│   ├── run_checks.py          # 16 automated checks, including a leakage test
│   └── scenario.py            # settings for the simulated data
└── generate_data.py
```

## Skills demonstrated

- **Churn and cohort analysis:** monthly churn rate, early-life churn, retention curves
- **Feature design without leakage** and out-of-time validation
- **Machine learning:** logistic regression and decision trees with scikit-learn, explained in business terms
- **Honest evaluation:** ROC AUC, precision and recall at capacity, gain curves instead of accuracy
- **Business case:** turning model output into actions with estimated value and a pilot plan

## How to run

Requires Python 3.11 or newer.

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows. On macOS or Linux: source .venv/bin/activate
pip install -r requirements.txt

python generate_data.py          # rebuilds the data and the SQLite database (fixed seed: same result every time)
jupyter lab notebooks/analysis.ipynb
python src/run_checks.py         # automated checks of the results
```

## About the data

All data is synthetic, generated by `generate_data.py` with a fixed seed. It is designed to be realistic for Cambodia: romanized Khmer names, real provinces, riel and US dollars, +855 phone numbers. The business scenario behind it (trends, events and data problems) is set in `src/scenario.py`. No real people or organisations are included. The operator is fictional.

## Limitations

- Synthetic data makes effects cleaner than in real life.
- The value of each action rests on assumed success rates; only a pilot with a control group can measure them.
- The model finds who is likely to leave, not who can be persuaded to stay.
- Plan changes are not recorded: each subscriber keeps one plan.
