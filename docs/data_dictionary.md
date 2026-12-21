# Data dictionary

A fictional Cambodian mobile operator with prepaid and postpaid subscribers. History runs from January 2023 to June 2026. All data is synthetic. Files are in `data/raw/`; the same tables are in `data/telecom.db` (see `sql/schema.sql`). Money is in US dollars unless a column says `khr` (4,100 riel per dollar).

```mermaid
erDiagram
    plans ||--o{ subscribers : "is on"
    subscribers ||--o{ monthly_usage : "uses each month"
    subscribers ||--o{ complaints : "raises"
    network_quality }o--o{ subscribers : "same province"
```

## plans.csv (7 rows)
| Column | Meaning |
|---|---|
| plan_id | PRE-BASIC (pay as you go), PRE-WEEKLY, PRE-DATA5, PRE-DATA10, POST-15, POST-25, POST-45 |
| plan_name, plan_type | Name, and Prepaid or Postpaid |
| monthly_fee_usd, monthly_fee_khr | Current price per month |
| data_gb, voice_min | Included each month. Empty for pay as you go |
| contract_months | 12 for postpaid, 0 for prepaid |

**Price history:** Monthly Data 5 (PRE-DATA5) went from $5.00 to $6.00 on 1 July 2025. All other prices are unchanged.

## subscribers.csv (one row per subscriber)
| Column | Meaning |
|---|---|
| subscriber_id | Key |
| msisdn | Phone number (+855). Fictional: 00 after the prefix |
| gender, age | From the SIM registration |
| province | Home province |
| plan_id | Current plan. Plan changes are not recorded |
| activation_date | SIM activated. Subscribers active on 1 January 2023 may have older dates |
| sales_channel | Own shop, Dealer (independent shops paid a commission per SIM), Online |
| handset_type | Smartphone or Feature phone |
| status | Active or Churned (on 30 June 2026) |
| churn_date | Last day of activity. Prepaid lines are disconnected 90 days later, but this date is when the customer really stopped |
| churn_reason | As recorded by the system. Not reliable for analysis: most prepaid churn is recorded as "No top-up for 90 days" |

## monthly_usage.csv (one row per subscriber per month while active)
| Column | Meaning |
|---|---|
| subscriber_id, month | Key (month as YYYY-MM) |
| data_gb, voice_min, sms | Use in the month |
| topup_count | Prepaid top-ups in the month. Empty for postpaid |
| revenue_usd | Top-ups (prepaid) or the bill (postpaid) |
| active_days | Days with any use |

The first and last months of a subscriber are part months.

## complaints.csv
| Column | Meaning |
|---|---|
| complaint_id | Key |
| subscriber_id, complaint_date | Who and when |
| category | Network coverage, Data speed, Billing, Top-up / balance, Customer service, SIM / device |
| channel | Call centre, Shop, Facebook page, Mobile app |
| status, resolved_date | Resolved with a date, or Open |

## network_quality.csv (one row per province per month)
| Column | Meaning |
|---|---|
| province, month | Key |
| avg_download_mbps | Average download speed measured on the network |
| dropped_call_pct | % of calls dropped |
| outage_hours | Hours with sites out of service |
