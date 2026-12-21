"""What drives churn in the synthetic telecom data.

generate_data.py calls these functions, so the generator itself gives no hints.
"""
import numpy as np

START = "2023-01"           # first month of usage history
MONTHS = 42                 # 2023-01 to 2026-06

BASE_HAZARD = {"Prepaid": 0.026, "Postpaid": 0.007}       # chance of leaving in a month, before any factor
EARLY_LIFE = 1.8            # first 3 months
DEALER_EARLY = 2.4          # extra, for SIMs sold by dealers, first 3 months
LONG_TENURE = 0.7           # after 24 months
CONTRACT_END = (0.07, 0.035)    # postpaid: added in months 12-13 of a contract, first contract / later ones
AGE = {"18-24": 1.3, "25-34": 1.0, "35-44": 0.85, "45+": 0.8}
PLAN = {"PRE-BASIC": 1.5, "PRE-WEEKLY": 1.3, "PRE-DATA5": 1.0, "PRE-DATA10": 0.75,
        "POST-15": 1.1, "POST-25": 1.0, "POST-45": 0.85}
PRICE_RISE = ("PRE-DATA5", 30, 33, 1.9)    # plan, from month index (2025-07), to (2025-10), factor

UNRESOLVED = 7              # a complaint open longer than this many days is "unresolved"
COMPLAINT_FACTOR = {"unresolved": 3.0, "resolved": 1.2}
COMPLAINT_MONTHS = 4        # how long a complaint keeps raising the risk

PRE_CHURN_USAGE = (0.62, 0.38)  # usage in the 2nd-last and last full month before leaving
RANDOM_DIP = 0.05               # share of months anyone uses much less, so a drop is a signal, not proof

# Network: typical download speed (Mbps) by province. Remote provinces are slow.
SPEED = {"Phnom Penh": 30, "Kandal": 20, "Siem Reap": 22, "Battambang": 16, "Kampong Cham": 16, "Preah Sihanouk": 20,
         "Takeo": 14, "Banteay Meanchey": 14, "Kampong Speu": 13, "Prey Veng": 12, "Svay Rieng": 13, "Kampot": 14,
         "Kampong Chhnang": 11, "Kampong Thom": 11, "Pursat": 10, "Tboung Khmum": 12, "Kratie": 8, "Koh Kong": 9,
         "Kep": 12, "Pailin": 8, "Oddar Meanchey": 6, "Preah Vihear": 5, "Stung Treng": 6, "Ratanakiri": 5, "Mondulkiri": 5}
OUTAGE = ("Battambang", 29, 33, 0.38)      # province, from month (2025-06), to (2025-10), speed multiplier


def network(province, m, rng):
    """Download speed, dropped-call % and outage hours for one province and month."""
    base = SPEED[province] * (1 + 0.012 * m)        # the network improves slowly
    hit = province == OUTAGE[0] and OUTAGE[1] <= m <= OUTAGE[2]
    speed = base * (OUTAGE[3] if hit else 1) * rng.normal(1, 0.05)
    dropped = (2.8 / np.sqrt(base) + (2.2 if hit else 0)) * rng.normal(1, 0.08)
    outage = rng.gamma(2, 3 if base > 10 else 6) + (40 if hit else 0)
    return round(speed, 1), round(dropped, 2), round(outage, 1)


def network_factor(speed):
    return np.clip((15 / speed) ** 0.6, 0.8, 2.2)


def complaint_rate(speed):
    """Chance of a complaint in a month: higher where the network is slow."""
    return 0.028 + 0.08 * np.clip((10 - speed) / 10, 0, 1)


def complaint_unresolved_share(category):
    return {"Network coverage": 0.45, "Data speed": 0.40, "Billing": 0.15, "Top-up / balance": 0.12,
            "Customer service": 0.25, "SIM / device": 0.10}[category]


def hazard(m, kind, plan, tenure, channel, age, speed, complaint_mult, contract_no):
    """Monthly chance of leaving, for arrays of subscribers in month m."""
    h = np.where(kind == "Prepaid", BASE_HAZARD["Prepaid"], BASE_HAZARD["Postpaid"])
    early = tenure <= 3
    h = h * np.where(early, EARLY_LIFE, 1) * np.where(early & (channel == "Dealer"), DEALER_EARLY, 1)
    h = h * np.where(tenure > 24, LONG_TENURE, 1)
    h = h * np.vectorize(AGE.get)(age) * np.vectorize(PLAN.get)(plan)
    p, a, b, f = PRICE_RISE
    if a <= m <= b:
        h = h * np.where(plan == p, f, 1)
    h = h * network_factor(speed) * complaint_mult
    at_end = (kind == "Postpaid") & (tenure >= 12) & (tenure % 12 <= 1)
    h = h + np.where(at_end, np.where(contract_no <= 1, CONTRACT_END[0], CONTRACT_END[1]), 0)
    return np.clip(h, 0, 0.6)


def usage_multiplier(months_before_churn, rng):
    """Usage falls before a subscriber leaves. months_before_churn: 1 = last full month, NaN = not leaving soon."""
    m = np.ones(len(months_before_churn))
    m[months_before_churn == 2] = PRE_CHURN_USAGE[0]
    m[months_before_churn == 1] = PRE_CHURN_USAGE[1]
    dip = rng.random(len(m)) < RANDOM_DIP
    return m * np.where(dip, rng.uniform(0.3, 0.7, len(m)), 1)
