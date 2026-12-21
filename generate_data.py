"""Generate synthetic data for a Cambodian mobile operator: subscribers, plans, monthly usage, complaints
and network quality by province, January 2023 to June 2026.

    python generate_data.py

Writes CSV files to data/raw/ and loads them into data/telecom.db (schema in sql/schema.sql). Fixed seed.
The operator is fictional. Phone numbers use 00 after the prefix, so they should not belong to real people.
"""
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
RAW, DB = ROOT / "data" / "raw", ROOT / "data" / "telecom.db"
sys.path.insert(0, str(ROOT / "src"))
import scenario as pp  # noqa: E402

rng = np.random.default_rng(20260115)
KHR_PER_USD = 4100
MONTHS = pd.period_range(pp.START, periods=pp.MONTHS, freq="M")
LAST_ACTIVATION = MONTHS.get_loc(pd.Period("2026-03", "M"))

PLANS = pd.DataFrame([
    ("PRE-BASIC", "Pay as you go", "Prepaid", 0.0, None, None, 0),
    ("PRE-WEEKLY", "Weekly Data", "Prepaid", 6.0, 8, 100, 0),
    ("PRE-DATA5", "Monthly Data 5", "Prepaid", 6.0, 20, 200, 0),
    ("PRE-DATA10", "Monthly Data 10", "Prepaid", 10.0, 60, 500, 0),
    ("POST-15", "Postpaid 15", "Postpaid", 15.0, 30, 500, 12),
    ("POST-25", "Postpaid 25", "Postpaid", 25.0, 80, 1000, 12),
    ("POST-45", "Postpaid 45", "Postpaid", 45.0, 200, 3000, 12)],
    columns=["plan_id", "plan_name", "plan_type", "monthly_fee_usd", "data_gb", "voice_min", "contract_months"])
PLANS["monthly_fee_khr"] = (PLANS.monthly_fee_usd * KHR_PER_USD).round(-2).astype(int)
PLAN_MIX = {"Prepaid": (["PRE-BASIC", "PRE-WEEKLY", "PRE-DATA5", "PRE-DATA10"], [0.25, 0.20, 0.35, 0.20]),
            "Postpaid": (["POST-15", "POST-25", "POST-45"], [0.40, 0.40, 0.20])}
DATA_GB = {"PRE-BASIC": 1.5, "PRE-WEEKLY": 6, "PRE-DATA5": 13, "PRE-DATA10": 32, "POST-15": 16, "POST-25": 38, "POST-45": 70}

PROVINCE_WEIGHT = {"Phnom Penh": 22, "Kandal": 8, "Siem Reap": 7, "Battambang": 7, "Kampong Cham": 6, "Preah Sihanouk": 4,
                   "Takeo": 5, "Banteay Meanchey": 4, "Kampong Speu": 5, "Prey Veng": 5, "Svay Rieng": 3, "Kampot": 3,
                   "Kampong Chhnang": 3, "Kampong Thom": 3, "Pursat": 2.5, "Tboung Khmum": 3, "Kratie": 2, "Koh Kong": 1,
                   "Kep": 0.5, "Pailin": 0.5, "Oddar Meanchey": 1.2, "Preah Vihear": 1.2, "Stung Treng": 1, "Ratanakiri": 1.5,
                   "Mondulkiri": 0.8}
PREFIXES = ["10", "11", "12", "15", "16", "17", "31", "60", "61", "66", "67", "68", "69", "70", "71", "76", "77", "78",
            "81", "85", "86", "87", "88", "89", "90", "92", "93", "95", "96", "97", "98", "99"]


def make_subscribers():
    existing = 3400                                             # active on 1 January 2023
    monthly_new = rng.poisson(np.linspace(125, 165, LAST_ACTIVATION + 1))
    act = np.concatenate([-rng.integers(1, 61, existing), np.repeat(np.arange(LAST_ACTIVATION + 1), monthly_new)])
    n = len(act)
    kind = np.where(rng.random(n) < 0.8, "Prepaid", "Postpaid")
    plan = np.array([rng.choice(PLAN_MIX[k][0], p=PLAN_MIX[k][1]) for k in kind])
    age = np.clip(np.round(18 + rng.gamma(2.2, 7.5, n)), 18, 75).astype(int)
    feature = (rng.random(n) < np.where(plan == "PRE-BASIC", 0.35, 0.04)) | (age > 60) & (rng.random(n) < 0.4)
    first = MONTHS[0].start_time
    act_date = [first + pd.DateOffset(months=int(a)) + pd.Timedelta(days=int(rng.integers(0, 28))) for a in act]
    numbers = rng.choice(len(PREFIXES) * 10_000, n, replace=False)
    subs = pd.DataFrame({
        "subscriber_id": [f"S{i:06d}" for i in range(1, n + 1)],
        "msisdn": ["+855" + PREFIXES[x // 10_000] + "00" + f"{x % 10_000:04d}" for x in numbers],
        "gender": rng.choice(["F", "M"], n),
        "age": age,
        "province": rng.choice(list(PROVINCE_WEIGHT), n, p=np.array(list(PROVINCE_WEIGHT.values())) / sum(PROVINCE_WEIGHT.values())),
        "plan_id": plan,
        "activation_date": pd.to_datetime(act_date),
        "sales_channel": rng.choice(["Own shop", "Dealer", "Online"], n, p=[0.35, 0.45, 0.20]),
        "handset_type": np.where(feature, "Feature phone", "Smartphone"),
    })
    subs["kind"] = kind
    subs["act_m"] = act
    return subs.sample(frac=1, random_state=7).reset_index(drop=True).assign(
        subscriber_id=lambda d: [f"S{i:06d}" for i in range(1, len(d) + 1)])


def make_network():
    rows = [(p, str(MONTHS[m]), *pp.network(p, m, rng)) for m in range(len(MONTHS)) for p in pp.SPEED]
    return pd.DataFrame(rows, columns=["province", "month", "avg_download_mbps", "dropped_call_pct", "outage_hours"])


def simulate(subs, net):
    """Walk month by month: complaints happen, some subscribers leave."""
    n = len(subs)
    speed = net.pivot(index="month", columns="province", values="avg_download_mbps")
    kind, plan, channel = subs.kind.to_numpy(), subs.plan_id.to_numpy(), subs.sales_channel.to_numpy()
    agegroup = pd.cut(subs.age, [0, 24, 34, 44, 200], labels=["18-24", "25-34", "35-44", "45+"]).astype(str).to_numpy()
    act = subs.act_m.to_numpy()
    churn_m = np.full(n, -1)
    last_unres, last_res = np.full(n, -99), np.full(n, -99)
    complaints = []
    cats = ["Network coverage", "Data speed", "Billing", "Top-up / balance", "Customer service", "SIM / device"]
    for m in range(len(MONTHS)):
        live = np.flatnonzero((act <= m) & (churn_m < 0))
        sp = speed.loc[str(MONTHS[m]), subs.province.to_numpy()[live]].to_numpy()
        # complaints
        has = rng.random(len(live)) < pp.complaint_rate(sp)
        for s, slow in zip(live[has], sp[has] < 10):
            w = np.array([3, 3, 2, 1.5, 1.5, 1]) * (np.array([3, 3, 1, 1, 1, 1]) if slow else 1)
            cat = rng.choice(cats, p=w / w.sum())
            unresolved = rng.random() < pp.complaint_unresolved_share(cat)
            complaints.append((s, m, cat, unresolved))
            if unresolved:
                last_unres[s] = m
            else:
                last_res[s] = m
        mult = np.where(m - last_unres[live] < pp.COMPLAINT_MONTHS, pp.COMPLAINT_FACTOR["unresolved"],
                        np.where(m - last_res[live] < pp.COMPLAINT_MONTHS, pp.COMPLAINT_FACTOR["resolved"], 1.0))
        tenure = m - act[live] + 1
        h = pp.hazard(m, kind[live], plan[live], tenure, channel[live], agegroup[live], sp, mult, tenure // 12)
        churn_m[live[rng.random(len(live)) < h]] = m
    return churn_m, complaints


def finish_subscribers(subs, churn_m):
    churned = churn_m >= 0
    start = np.array([MONTHS[m].start_time if m >= 0 else pd.NaT for m in churn_m])
    days = np.array([MONTHS[m].days_in_month if m >= 0 else 1 for m in churn_m])
    date = pd.to_datetime(start) + pd.to_timedelta(rng.integers(0, 28, len(subs)) % days, unit="D")
    date = np.where(churned, np.maximum(date, subs.activation_date + pd.Timedelta(days=1)), pd.NaT)
    subs["status"] = np.where(churned, "Churned", "Active")
    subs["churn_date"] = pd.to_datetime(date)
    pre = rng.random(len(subs)) < 0.85
    post = rng.random(len(subs)) < 0.7
    subs["churn_reason"] = np.where(~churned, None, np.where(subs.kind == "Prepaid",
                                    np.where(pre, "No top-up for 90 days", "Customer request"),
                                    np.where(post, "Customer request", "Non-payment")))
    subs["churn_m"] = churn_m
    return subs


def make_usage(subs):
    first = np.maximum(subs.act_m.to_numpy(), 0)
    last = np.where(subs.churn_m >= 0, subs.churn_m, len(MONTHS) - 1)
    count = last - first + 1
    idx = np.repeat(np.arange(len(subs)), count)
    m = np.concatenate([np.arange(a, b + 1) for a, b in zip(first, last)])
    s = subs.iloc[idx].reset_index(drop=True)
    left = np.where(s.churn_m >= 0, s.churn_m - m, np.nan)
    mult = pp.usage_multiplier(left, rng)
    # part months: the month of activation and the month of leaving
    dim = np.array([MONTHS[x].days_in_month for x in m])
    frac = np.ones(len(s))
    a_month = s.act_m.to_numpy() == m
    frac[a_month] = (dim[a_month] - s.activation_date.dt.day.to_numpy()[a_month] + 1) / dim[a_month]
    c_month = left == 0
    frac[c_month] = s.churn_date.dt.day.to_numpy()[c_month] / dim[c_month]
    season = np.where(np.array([MONTHS[x].month for x in m]) == 4, 1.15, 1.0) * (1 + 0.015 * m)
    person = rng.lognormal(0, 0.45, len(subs))[idx]
    feature = s.handset_type.eq("Feature phone").to_numpy()
    data = s.plan_id.map(DATA_GB).to_numpy() * person * season * mult * frac * rng.lognormal(0, 0.2, len(s))
    data = np.where(feature, data * 0.02, data)
    voice = np.where(s.kind == "Postpaid", 260, 120) * person * mult * frac * rng.lognormal(0, 0.25, len(s))
    fee = s.plan_id.map(PLANS.set_index("plan_id").monthly_fee_usd).to_numpy().copy()
    fee[(s.plan_id == "PRE-DATA5").to_numpy() & (m < pp.PRICE_RISE[1])] = 5.0
    prepaid = (s.kind == "Prepaid").to_numpy()
    topups = np.where(prepaid, rng.poisson(np.where(s.plan_id == "PRE-BASIC", 3, 1.3) * mult * frac), 0)
    pre_rev = np.where(s.plan_id == "PRE-BASIC", topups * rng.choice([1, 2, 5], len(s), p=[0.5, 0.35, 0.15]),
                       fee * np.minimum(mult * frac * 1.15, 1) + topups * 0.5)
    post_rev = fee + np.where(rng.random(len(s)) < 0.15, rng.gamma(2, 2.5, len(s)), 0)
    revenue = np.where(prepaid, pre_rev, np.where(c_month, post_rev * frac, post_rev))
    active = np.clip(np.round(dim * frac * np.minimum(1, (0.25 + mult) * rng.normal(1, 0.1, len(s)))), 0, dim)
    return pd.DataFrame({"subscriber_id": s.subscriber_id, "month": [str(MONTHS[x]) for x in m], "data_gb": data.round(2),
                         "voice_min": voice.round().astype(int), "sms": rng.poisson(8 * mult * frac).astype(int),
                         "topup_count": np.where(prepaid, topups, np.nan), "revenue_usd": revenue.round(2),
                         "active_days": active.astype(int)})


def make_complaints(subs, complaints):
    rows = []
    end = MONTHS[-1].end_time.normalize()
    for k, (s, m, cat, unresolved) in enumerate(sorted(complaints, key=lambda c: (c[1], c[0])), start=1):
        sub = subs.iloc[s]
        day = MONTHS[m].start_time + pd.Timedelta(days=int(rng.integers(0, MONTHS[m].days_in_month)))
        day = max(day, sub.activation_date)
        if sub.churn_m == m:
            day = min(day, sub.churn_date)
        wait = int(rng.integers(8, 46)) if unresolved else int(min(rng.geometric(0.4) - 1, pp.UNRESOLVED))
        fixed = day + pd.Timedelta(days=wait)
        still_open = unresolved and (fixed > end or rng.random() < 0.3)
        rows.append((f"C{k:06d}", sub.subscriber_id, day, cat, rng.choice(["Call centre", "Shop", "Facebook page", "Mobile app"],
                     p=[0.5, 0.2, 0.2, 0.1]), "Open" if still_open else "Resolved", None if still_open else fixed))
    return pd.DataFrame(rows, columns=["complaint_id", "subscriber_id", "complaint_date", "category", "channel", "status", "resolved_date"])


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    net = make_network()
    subs = make_subscribers()
    churn_m, complaints = simulate(subs, net)
    subs = finish_subscribers(subs, churn_m)
    usage = make_usage(subs)
    comp = make_complaints(subs, complaints)
    out = subs.drop(columns=["kind", "act_m", "churn_m"])
    for col in ["activation_date", "churn_date"]:
        out[col] = out[col].dt.strftime("%Y-%m-%d")
    for col in ["complaint_date", "resolved_date"]:
        comp[col] = pd.to_datetime(comp[col]).dt.strftime("%Y-%m-%d")
    tables = {"plans": PLANS[["plan_id", "plan_name", "plan_type", "monthly_fee_usd", "monthly_fee_khr", "data_gb", "voice_min",
                              "contract_months"]].astype({"data_gb": "Int64", "voice_min": "Int64"}),
              "subscribers": out, "monthly_usage": usage.astype({"topup_count": "Int64"}), "complaints": comp, "network_quality": net}
    DB.unlink(missing_ok=True)
    con = sqlite3.connect(DB)
    con.executescript((ROOT / "sql" / "schema.sql").read_text(encoding="utf-8"))
    for name, df in tables.items():
        df.to_csv(RAW / f"{name}.csv", index=False)
        df.to_sql(name, con, if_exists="append", index=False)
        print(f"{name:<16}{len(df):>9,} rows")
    con.commit()
    con.close()


if __name__ == "__main__":
    main()
