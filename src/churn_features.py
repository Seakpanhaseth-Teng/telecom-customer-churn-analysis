"""Build one row per subscriber at a snapshot date, with features from the past and the outcome from the future.

    from churn_features import load, snapshot
    t = load()
    df = snapshot(t, "2025-09")   # features up to 30 Sep 2025, churned = left in Oct-Dec 2025

Why snapshots: a model is used on a date, to predict who leaves next. Its features may only use what was
known on that date. Using anything later (such as usage in the month someone left) makes the model look
better in testing than it will be in real use. This is called leakage.
"""
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier

PROJECT = Path(__file__).resolve().parents[1]
HORIZON = 3     # months ahead we predict


def load(db=PROJECT / "data" / "telecom.db"):
    con = sqlite3.connect(db)
    t = {name: pd.read_sql(f"SELECT * FROM {name}", con) for name in
         ["plans", "subscribers", "monthly_usage", "complaints", "network_quality"]}
    con.close()
    s = t["subscribers"]
    for col in ["activation_date", "churn_date"]:
        s[col] = pd.to_datetime(s[col])
    for col in ["complaint_date", "resolved_date"]:
        t["complaints"][col] = pd.to_datetime(t["complaints"][col])
    t["subscribers"] = s.merge(t["plans"][["plan_id", "plan_type"]], on="plan_id")
    return t


def snapshot(t, month, horizon=HORIZON):
    """Subscribers active at the end of `month` with at least 3 full months of history."""
    m = pd.Period(month, "M")
    end = m.end_time.normalize()
    s = t["subscribers"]
    alive = s.churn_date.isna() | (s.churn_date > end)
    old_enough = s.activation_date <= (m - 3).start_time
    d = s[alive & old_enough].copy()
    d["snapshot"] = str(m)
    d["churned"] = (d.churn_date > end) & (d.churn_date <= (m + horizon).end_time.normalize())
    d["tenure_months"] = (m - d.activation_date.dt.to_period("M")).apply(lambda x: x.n)
    d["age_group"] = pd.cut(d.age, [0, 24, 34, 44, 200], labels=["18-24", "25-34", "35-44", "45+"]).astype(str)
    # Postpaid contracts run 12 months from the activation month. 0 = the contract ends this month.
    d["months_to_contract_end"] = np.where(d.plan_type == "Postpaid", 11 - d.tenure_months % 12, np.nan)

    # usage: last month, last 3 months, and the 3 months before that
    u = t["monthly_usage"]
    months = [str(m - k) for k in range(6)]
    u = u[u.month.isin(months)].pivot_table(index="subscriber_id", columns="month",
                                             values=["data_gb", "revenue_usd", "active_days", "voice_min"], fill_value=0)
    def avg(col, ks):
        return u[col][[months[k] for k in ks if months[k] in u[col]]].mean(axis=1)
    f = pd.DataFrame({
        "data_last": u["data_gb"][months[0]], "data_3m": avg("data_gb", [0, 1, 2]), "data_prev3m": avg("data_gb", [3, 4, 5]),
        "rev_last": u["revenue_usd"][months[0]], "rev_3m": avg("revenue_usd", [0, 1, 2]), "rev_prev3m": avg("revenue_usd", [3, 4, 5]),
        "voice_last": u["voice_min"][months[0]], "voice_prev3m": avg("voice_min", [1, 2, 3]),
        "active_days_last": u["active_days"][months[0]],
        "data_prev": avg("data_gb", [1, 2, 3]), "rev_prev": avg("revenue_usd", [1, 2, 3])})
    # the change: last month compared with the 3 months before it. 1 = no change, 0.5 = half as much.
    f["data_change"] = (f.data_last + 0.05) / (f.data_prev + 0.05)
    f["revenue_change"] = (f.rev_last + 0.05) / (f.rev_prev + 0.05)
    f["voice_change"] = (f.voice_last + 1) / (f.voice_prev3m + 1)
    d = d.merge(f.drop(columns=["data_prev", "rev_prev"]), left_on="subscriber_id", right_index=True, how="left")

    # complaints in the last 90 days, as known on the snapshot date
    c = t["complaints"]
    c = c[(c.complaint_date > end - pd.Timedelta(days=90)) & (c.complaint_date <= end)].copy()
    fixed_by_then = c.resolved_date.notna() & (c.resolved_date <= end)
    c["slow"] = ~fixed_by_then & ((end - c.complaint_date).dt.days > 7) | (fixed_by_then & ((c.resolved_date - c.complaint_date).dt.days > 7))
    c["network"] = c.category.isin(["Network coverage", "Data speed"])
    g = c.groupby("subscriber_id").agg(complaints_90d=("complaint_id", "size"), unresolved_90d=("slow", "sum"),
                                       network_complaints_90d=("network", "sum"))
    d = d.merge(g, left_on="subscriber_id", right_index=True, how="left")
    for col in g.columns:
        d[col] = d[col].fillna(0).astype(int)

    # network quality in the subscriber's province, last 3 months
    n = t["network_quality"]
    n = n[n.month.isin(months[:3])].groupby("province").agg(province_speed_mbps=("avg_download_mbps", "mean"),
                                                           province_dropped_pct=("dropped_call_pct", "mean"))
    d = d.merge(n, left_on="province", right_index=True, how="left")
    return d.reset_index(drop=True)


# ---------------------------------------------------------------- model inputs
NUMERIC = ["tenure_months", "age", "data_3m", "rev_3m", "data_change", "revenue_change", "voice_change", "active_days_last",
           "complaints_90d", "unresolved_90d", "province_speed_mbps", "first_6_months", "contract_ends_soon"]
CATEGORICAL = ["plan_id", "sales_channel", "handset_type", "gender"]      # plan_id already says prepaid or postpaid
TRAIN_SNAPSHOTS = ["2024-12", "2025-03", "2025-06", "2025-09"]
TEST_SNAPSHOT = "2025-12"


def design(d, log=True):
    """The model's inputs. With log=True (for the logistic regression), amounts and ratios are logged, so that halving
    and doubling are equally far from 'no change' and a few heavy users do not dominate. A tree does not need this."""
    x = d[NUMERIC[:-2] + CATEGORICAL].copy()
    for col in ["data_change", "revenue_change", "voice_change"]:
        x[col] = d[col].clip(0.05, 5)
    if log:
        x["data_3m"] = np.log1p(d.data_3m)
        x["rev_3m"] = np.log1p(d.rev_3m)
        for col in ["data_change", "revenue_change", "voice_change"]:
            x[col] = np.log(x[col])
    x["first_6_months"] = (d.tenure_months <= 6).astype(int)
    x["contract_ends_soon"] = (d.months_to_contract_end.fillna(99) <= 3).astype(int)
    return x


def logistic_model():
    """Scaled inputs, so the coefficients can be compared: each is the effect of one standard deviation."""
    prep = ColumnTransformer([("num", StandardScaler(), NUMERIC), ("cat", OneHotEncoder(drop="first"), CATEGORICAL)],
                             verbose_feature_names_out=False)
    return make_pipeline(prep, LogisticRegression(max_iter=2000, class_weight="balanced"))


def tree_model(depth=4):
    """A shallow tree: few enough rules to print and explain to a manager."""
    prep = ColumnTransformer([("num", "passthrough", NUMERIC), ("cat", OneHotEncoder(), CATEGORICAL)],
                             verbose_feature_names_out=False)
    return make_pipeline(prep, DecisionTreeClassifier(max_depth=depth, min_samples_leaf=100, class_weight="balanced",
                                                      random_state=1))


def tree_rules(pipe, x, y):
    """Each leaf of a fitted tree pipeline as a readable rule, with its size and churn rate on the data given."""
    prep, tree = pipe[0], pipe[-1].tree_
    names = prep.get_feature_names_out()
    rules = {}

    def text(path):
        low, high, flags = {}, {}, []
        for f, op, v in path:
            if op == "<=":
                high[f] = min(v, high.get(f, np.inf))
            elif op == ">":
                low[f] = max(v, low.get(f, -np.inf))
            else:
                flags.append(f if op == "yes" else f"not {f}")
        parts = []
        for f in dict.fromkeys(list(low) + list(high)):
            lo, hi = low.get(f), high.get(f)
            parts.append(f"{lo:g} < {f} <= {hi:g}" if lo is not None and hi is not None else
                         f"{f} > {lo:g}" if lo is not None else f"{f} <= {hi:g}")
        return " and ".join(parts + flags) or "everyone"

    def walk(node, path):
        if tree.children_left[node] == -1:
            rules[node] = text(path)
            return
        f, v = names[tree.feature[node]], round(tree.threshold[node], 2)
        binary = f.startswith(tuple(c + "_" for c in CATEGORICAL)) or f in ("first_6_months", "contract_ends_soon")
        walk(tree.children_left[node], path + [(f, "no" if binary else "<=", v)])
        walk(tree.children_right[node], path + [(f, "yes" if binary else ">", v)])
    walk(0, [])
    leaf = pipe[-1].apply(prep.transform(x))
    out = pd.DataFrame({"leaf": leaf, "left": np.asarray(y)}).groupby("leaf").left.agg(subscribers="size", churn_pct="mean")
    out["churn_pct"] = (100 * out.churn_pct).round(1)
    out.insert(0, "rule", out.index.map(rules))
    return out.sort_values("churn_pct", ascending=False).reset_index(drop=True)
