-- PostgreSQL version of the telecom churn schema, with types and constraints.

CREATE TABLE plans (
    plan_id         VARCHAR(12) PRIMARY KEY,
    plan_name       VARCHAR(40) NOT NULL,
    plan_type       VARCHAR(8) NOT NULL CHECK (plan_type IN ('Prepaid', 'Postpaid')),
    monthly_fee_usd NUMERIC(8, 2) NOT NULL CHECK (monthly_fee_usd >= 0),
    monthly_fee_khr INTEGER NOT NULL,
    data_gb         INTEGER,
    voice_min       INTEGER,
    contract_months SMALLINT NOT NULL DEFAULT 0
);

CREATE TABLE subscribers (
    subscriber_id   VARCHAR(8) PRIMARY KEY,
    msisdn          VARCHAR(13) NOT NULL UNIQUE CHECK (msisdn ~ '^\+855[0-9]{8,9}$'),
    gender          CHAR(1) CHECK (gender IN ('F', 'M')),
    age             SMALLINT CHECK (age BETWEEN 15 AND 100),
    province        VARCHAR(40) NOT NULL,
    plan_id         VARCHAR(12) NOT NULL REFERENCES plans (plan_id),
    activation_date DATE NOT NULL,
    sales_channel   VARCHAR(10) NOT NULL CHECK (sales_channel IN ('Own shop', 'Dealer', 'Online')),
    handset_type    VARCHAR(15),
    status          VARCHAR(8) NOT NULL CHECK (status IN ('Active', 'Churned')),
    churn_date      DATE,
    churn_reason    VARCHAR(40),
    CHECK ((status = 'Churned') = (churn_date IS NOT NULL)),
    CHECK (churn_date IS NULL OR churn_date >= activation_date)
);

CREATE TABLE monthly_usage (
    subscriber_id VARCHAR(8) NOT NULL REFERENCES subscribers (subscriber_id),
    month         DATE NOT NULL,              -- first day of the month
    data_gb       NUMERIC(8, 2) NOT NULL,
    voice_min     INTEGER NOT NULL,
    sms           INTEGER NOT NULL,
    topup_count   SMALLINT,
    revenue_usd   NUMERIC(8, 2) NOT NULL,
    active_days   SMALLINT NOT NULL CHECK (active_days BETWEEN 0 AND 31),
    PRIMARY KEY (subscriber_id, month)
);

CREATE TABLE complaints (
    complaint_id   VARCHAR(8) PRIMARY KEY,
    subscriber_id  VARCHAR(8) NOT NULL REFERENCES subscribers (subscriber_id),
    complaint_date DATE NOT NULL,
    category       VARCHAR(30) NOT NULL,
    channel        VARCHAR(20) NOT NULL,
    status         VARCHAR(8) NOT NULL CHECK (status IN ('Resolved', 'Open')),
    resolved_date  DATE,
    CHECK (resolved_date IS NULL OR resolved_date >= complaint_date)
);

CREATE TABLE network_quality (
    province          VARCHAR(40) NOT NULL,
    month             DATE NOT NULL,
    avg_download_mbps NUMERIC(6, 1) NOT NULL,
    dropped_call_pct  NUMERIC(5, 2) NOT NULL,
    outage_hours      NUMERIC(6, 1) NOT NULL,
    PRIMARY KEY (province, month)
);

CREATE INDEX ix_usage_month ON monthly_usage (month);
CREATE INDEX ix_complaints_subscriber ON complaints (subscriber_id);
