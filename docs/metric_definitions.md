# Metric definitions

| Metric | Definition | Notes |
|---|---|---|
| **Churned** | A subscriber who stopped using the service: `churn_date` is filled | For prepaid there is no cancellation, so churn means no activity. The operator disconnects after 90 days without a top-up |
| **Monthly churn rate** | Subscribers whose `churn_date` is in the month ÷ subscribers active at any time in the month | Compare months and segments with this, not with "% of all subscribers ever" |
| **Annual churn** | 1 − (1 − average monthly rate)¹² | Share of the base lost in a year |
| **Early-life churn** | % of new subscribers who leave in the month of activation or the next 2 months | Measures sales quality |
| **Cohort retention at N months** | % of a group activated in the same period still active N months later | Only count a cohort once it is N months old |
| **Tenure** | Months since activation. Month 1 = the month of activation | Postpaid contracts end at month 12 |
| **ARPU** | Average revenue per user per month: revenue ÷ subscriber-months | In US dollars |
| **Revenue lost** | For each leaver, the average monthly revenue in the 3 full months before the month they left | Taken before usage fell, so the loss is not understated |
| **Slow complaint** | A complaint not resolved within 7 days, or still open | |

## Model metrics
| Metric | Question it answers |
|---|---|
| **Snapshot** | The date the prediction is made. Inputs use only data up to it |
| **Horizon** | The period predicted: here, the 3 months after the snapshot |
| **Precision** | Of the subscribers we flag, what % really leave? Wasted offers if low |
| **Recall** | Of the subscribers who leave, what % did we flag? Missed leavers if low |
| **Precision and recall in the top 10%** | The same, when we contact the 10% with the highest scores: a fixed call-centre capacity |
| **ROC AUC** | How well the scores rank leavers above stayers. 0.5 = random, 1 = perfect |
| **Accuracy** | % of correct predictions. **Misleading here:** predicting "nobody leaves" is about 94% accurate |
