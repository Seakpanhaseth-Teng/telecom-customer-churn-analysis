"""Check the SQL answers and the churn model against the scenario patterns.

    python src/run_checks.py [--show]
"""
import sys

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

import churn_features as cf
from sql_runner import connect, run_all, titles

failures = 0


def check(name, ok, detail=""):
    global failures
    failures += not ok
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f"  ({detail})" if detail else ""))


def main():
    r = run_all(connect())
    if "--show" in sys.argv:
        pd.set_option("display.width", 200, "display.max_columns", 30, "display.max_rows", 100)
        for key, title in titles().items():
            print(f"\n=== {key} {title}\n{r[key].to_string(index=False)}")
    t = cf.load()
    s, u = t["subscribers"], t["monthly_usage"]

    print("Integrity")
    check("Usage only while subscribed", (u.merge(s, on="subscriber_id").pipe(
        lambda d: (d.month >= d.activation_date.dt.strftime("%Y-%m")) & (d.churn_date.isna() | (d.month <= d.churn_date.dt.strftime("%Y-%m")))).all()))
    left = s.churn_date.dt.strftime("%Y-%m").value_counts()
    active = u.month.value_counts()
    pandas_rate = 100 * left.get("2025-06", 0) / active["2025-06"]
    check("Q02 churn rate matches pandas", abs(r["Q02"].set_index("month").churn_pct["2025-06"] - pandas_rate) < 0.01, f"{pandas_rate:.2f}%")

    print("\nScenario patterns")
    q2 = r["Q02"]
    check("Prepaid churns at least twice as often as postpaid", q2.prepaid_pct.mean() > 2 * q2.postpaid_pct.mean(),
          f"{q2.prepaid_pct.mean():.1f}% against {q2.postpaid_pct.mean():.1f}%")
    q4 = r["Q04"].set_index(["plan_type", "sales_channel"]).left_within_3_months_pct
    check("Dealer prepaid SIMs leave early far more often", q4["Prepaid", "Dealer"] > 1.8 * q4["Prepaid", "Own shop"],
          f"{q4['Prepaid', 'Dealer']}% against {q4['Prepaid', 'Own shop']}%")
    q6 = r["Q06"].set_index("tenure_month").churn_pct
    check("Postpaid churn peaks when the contract ends", q6[[12, 13]].mean() > 4 * q6[range(4, 12)].mean(),
          f"{q6[[12, 13]].mean():.1f}% against {q6[range(4, 12)].mean():.1f}%")
    q7 = r["Q07"].sort_values("download_mbps")
    check("Provinces with the slowest network churn more", q7.head(6).monthly_churn_pct.mean() > 1.4 * q7.tail(6).monthly_churn_pct.mean())
    q8 = r["Q08"].set_index("month")
    check("Battambang churn rose during the outage", q8.churn_pct["2025-06":"2025-10"].mean() > 2 * q8.churn_pct["2025-01":"2025-05"].mean())
    q9 = r["Q09"].set_index("category")
    check("Slow complaints lead to more churn", q9.left_90d_if_slow_pct["All"] > 1.8 * q9.left_90d_if_fast_pct["All"],
          f"{q9.left_90d_if_slow_pct['All']}% against {q9.left_90d_if_fast_pct['All']}%")
    q10 = r["Q10"].set_index("months_before_leaving")
    check("Usage falls in the 2 months before leaving", q10.avg_data_gb[1] < 0.5 * q10.avg_data_gb[4])
    q11 = r["Q11"].set_index("month")
    gap = q11.data5_churn_pct - q11.other_prepaid_churn_pct
    check("Monthly Data 5 churn rose after the price change", gap["2025-07":"2025-10"].mean() > 0.6 and gap["2025-01":"2025-06"].mean() < 0.3)
    g = s.assign(left=s.status.eq("Churned")).groupby("gender").left.mean()
    check("Gender makes no real difference", abs(g["F"] - g["M"]) < 0.03, f"{100 * abs(g['F'] - g['M']):.1f} points")

    print("\nModel")
    train = pd.concat([cf.snapshot(t, m) for m in cf.TRAIN_SNAPSHOTS])
    test = cf.snapshot(t, cf.TEST_SNAPSHOT)
    for name, model, log in [("Logistic regression", cf.logistic_model(), True), ("Decision tree", cf.tree_model(), False)]:
        p = model.fit(cf.design(train, log), train.churned).predict_proba(cf.design(test, log))[:, 1]
        top = p >= np.quantile(p, 0.9)
        auc, rec = roc_auc_score(test.churned, p), test.churned[top].sum() / test.churned.sum()
        check(f"{name}: AUC above 0.8 on a later period", auc > 0.8, f"{auc:.3f}")
        check(f"{name}: top 10% holds over half of leavers", rec > 0.5, f"{100 * rec:.0f}%")
    # No leakage: features must be the same when the data after the snapshot is removed.
    end = pd.Period(cf.TEST_SNAPSHOT, "M").end_time.normalize()
    cut = {k: v.copy() for k, v in t.items()}
    cut["monthly_usage"] = u[u.month <= cf.TEST_SNAPSHOT]
    c = t["complaints"]
    cut["complaints"] = c[c.complaint_date <= end].assign(resolved_date=c.resolved_date.where(c.resolved_date <= end))
    cut["subscribers"] = s.assign(churn_date=s.churn_date.where(s.churn_date <= end))
    a, b = cf.design(test), cf.design(cf.snapshot(cut, cf.TEST_SNAPSHOT))
    check("No leakage: features only use what was known on the snapshot date", a.reset_index(drop=True).equals(b.reset_index(drop=True)))
    print(f"\n{'All checks passed.' if not failures else f'{failures} check(s) failed.'}")
    sys.exit(failures > 0)


if __name__ == "__main__":
    main()
