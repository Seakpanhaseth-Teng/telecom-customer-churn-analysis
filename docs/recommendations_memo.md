# Memo: reducing subscriber churn

**To:** Head of Consumer Business | **From:** Data Analyst | **Date:** July 2026 | **Data:** January 2023 to June 2026, 9,239 subscribers (synthetic)

## The problem
Each month **2.5%** of subscribers leave: 2.9% of prepaid and 1.4% of postpaid. That is about **27% of the base every year**, which new sales must replace. In 2025, **1,489 subscribers** left, taking **$10,100 of monthly revenue ($121,000 a year)**. Churn is stable, not rising, so this is a steady cost we can reduce.

## Why people leave
1. **They tell us before they go.** In the 2 months before leaving, data use falls by more than half. A model using this and 12 other signals finds **70% of next quarter's leavers among the riskiest 10%** of subscribers.
2. **Contracts end.** Postpaid churn is 0.6% a month during a contract and **8% in months 12 and 13**, when the contract ends.
3. **Slow complaints.** When a complaint takes more than 7 days, **17%** leave within 90 days, against 8% when it is fixed quickly. Only 55% of network complaints are fixed within 7 days.
4. Also: weak networks (remote provinces churn twice as much as Phnom Penh; a 5-month network problem in Battambang in 2025 **doubled churn there**), and **1 in 3 prepaid SIMs sold by dealers leaves within 3 months** (16% from our own shops).

## Three actions
| Action | What we do | Kept a year | Net value a year |
|---|---|---|---|
| **1. Monthly save list** | Call centre calls the 10% with the highest risk score (about 490 a month) and offers a $1 bonus | ~150 subscribers | **~$23,000** |
| **2. Postpaid renewal offer** | At month 10 of each contract, offer a renewal deal worth about $5 | ~56 subscribers | **~$11,000** |
| **3. Complaints fixed within 7 days** | Make 7 days the target for every complaint; escalate network complaints to engineering on day 3 | ~31 subscribers | **~$6,000** |

Together: about **$40,000 a year, a third of the revenue lost to churn**. Values use 12 months of each subscriber's revenue and assumed success rates (20%, 40% and 70% of the avoidable churn). **These assumptions must be tested.**

Also recommended, at no extra cost: pay dealer commission only after a SIM has been used for 3 months (about $5,000 a year), and include churn in the business case for network upgrades in remote provinces.

## Next step
Run actions 1 and 2 as a **3-month pilot with a control group** (a random half of the eligible subscribers gets no offer). Compare churn in the two groups to measure the real effect before rolling out. I will report the results in October.

*Method and limitations: see `notebooks/analysis.ipynb`. The risk model is a logistic regression tested on a later period than it was trained on. It predicts who is likely to leave, not who will respond to an offer: only the pilot can measure that.*
