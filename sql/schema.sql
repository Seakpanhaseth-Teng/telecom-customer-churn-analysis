-- SQLite schema for the telecom churn data. generate_data.py creates data/telecom.db with it.
-- Dates are ISO text (YYYY-MM-DD). Months are text (YYYY-MM). Money is in US dollars unless the column says khr.

CREATE TABLE plans (
    plan_id         TEXT PRIMARY KEY,
    plan_name       TEXT NOT NULL,
    plan_type       TEXT NOT NULL CHECK (plan_type IN ('Prepaid', 'Postpaid')),
    monthly_fee_usd REAL NOT NULL,      -- current price
    monthly_fee_khr INTEGER NOT NULL,   -- at 4,100 riel per dollar
    data_gb         INTEGER,            -- included each month; NULL = pay as you go
    voice_min       INTEGER,
    contract_months INTEGER NOT NULL    -- 0 = no contract
);

CREATE TABLE subscribers (
    subscriber_id   TEXT PRIMARY KEY,
    msisdn          TEXT NOT NULL UNIQUE,
    gender          TEXT,
    age             INTEGER,
    province        TEXT NOT NULL,
    plan_id         TEXT NOT NULL REFERENCES plans (plan_id),
    activation_date TEXT NOT NULL,
    sales_channel   TEXT NOT NULL,      -- Own shop, Dealer, Online
    handset_type    TEXT,               -- Smartphone, Feature phone
    status          TEXT NOT NULL CHECK (status IN ('Active', 'Churned')),
    churn_date      TEXT,               -- last day of activity; NULL while active
    churn_reason    TEXT
);

CREATE TABLE monthly_usage (
    subscriber_id   TEXT NOT NULL REFERENCES subscribers (subscriber_id),
    month           TEXT NOT NULL,
    data_gb         REAL NOT NULL,
    voice_min       INTEGER NOT NULL,
    sms             INTEGER NOT NULL,
    topup_count     INTEGER,            -- prepaid only
    revenue_usd     REAL NOT NULL,      -- top-ups (prepaid) or the bill (postpaid)
    active_days     INTEGER NOT NULL,
    PRIMARY KEY (subscriber_id, month)
);

CREATE TABLE complaints (
    complaint_id    TEXT PRIMARY KEY,
    subscriber_id   TEXT NOT NULL REFERENCES subscribers (subscriber_id),
    complaint_date  TEXT NOT NULL,
    category        TEXT NOT NULL,
    channel         TEXT NOT NULL,
    status          TEXT NOT NULL CHECK (status IN ('Resolved', 'Open')),
    resolved_date   TEXT
);

CREATE TABLE network_quality (
    province          TEXT NOT NULL,
    month             TEXT NOT NULL,
    avg_download_mbps REAL NOT NULL,
    dropped_call_pct  REAL NOT NULL,
    outage_hours      REAL NOT NULL,
    PRIMARY KEY (province, month)
);

CREATE INDEX ix_usage_month ON monthly_usage (month);
CREATE INDEX ix_complaints_subscriber ON complaints (subscriber_id);
