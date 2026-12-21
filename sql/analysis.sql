-- =====================================================================
-- Analysis queries (SQLite). Each block answers one business question.
-- Run and check everything:  python src/run_checks.py --show
-- =====================================================================

-- @setup ---------------------------------------------------------------
-- One row per subscriber per active month, with a flag for the month they left.
-- Why: every churn rate below is "left in the month / active in the month", so define it once.
CREATE TEMP VIEW base AS
SELECT u.subscriber_id, u.month, u.data_gb, u.revenue_usd, s.province, s.plan_id, p.plan_type,
       CASE WHEN substr(s.churn_date, 1, 7) = u.month THEN 1 ELSE 0 END AS left_now
FROM monthly_usage u
JOIN subscribers s USING (subscriber_id)
JOIN plans p USING (plan_id);

-- Month number (months since 2000-01), so months can be subtracted.
CREATE TEMP VIEW subs AS
SELECT s.*, p.plan_type,
       CAST(substr(activation_date, 1, 4) AS INT) * 12 + CAST(substr(activation_date, 6, 2) AS INT) AS act_n,
       CAST(substr(churn_date, 1, 4) AS INT) * 12 + CAST(substr(churn_date, 6, 2) AS INT) AS churn_n
FROM subscribers s JOIN plans p USING (plan_id);

-- @Q01 Subscribers by plan type ---------------------------------------------
SELECT plan_type, COUNT(*) AS subscribers, SUM(status = 'Active') AS active, SUM(status = 'Churned') AS churned,
       ROUND(100.0 * AVG(status = 'Churned'), 1) AS churned_pct
FROM subs GROUP BY plan_type
UNION ALL
SELECT 'Total', COUNT(*), SUM(status = 'Active'), SUM(status = 'Churned'), ROUND(100.0 * AVG(status = 'Churned'), 1) FROM subs;

-- @Q02 Monthly churn rate ---------------------------------------------------------
-- Why: "48% have left" mixes 3.5 years of history. A monthly rate can be compared across time and segments.
SELECT month,
       ROUND(100.0 * SUM(left_now) / COUNT(*), 2) AS churn_pct,
       ROUND(100.0 * SUM(CASE WHEN plan_type = 'Prepaid' THEN left_now END) / SUM(plan_type = 'Prepaid'), 2) AS prepaid_pct,
       ROUND(100.0 * SUM(CASE WHEN plan_type = 'Postpaid' THEN left_now END) / SUM(plan_type = 'Postpaid'), 2) AS postpaid_pct,
       COUNT(*) AS active
FROM base GROUP BY month ORDER BY month;

-- @Q03 Churn and ARPU by plan, 2025 -------------------------------------------------
SELECT plan_id, plan_type, COUNT(DISTINCT subscriber_id) AS subscribers,
       ROUND(100.0 * SUM(left_now) / COUNT(*), 2) AS monthly_churn_pct,
       ROUND(AVG(revenue_usd), 2) AS arpu_usd
FROM base WHERE month BETWEEN '2025-01' AND '2025-12'
GROUP BY plan_id, plan_type ORDER BY monthly_churn_pct DESC;

-- @Q04 Early-life churn by sales channel --------------------------------------------
-- Why: a SIM that leaves within 3 months never paid back the cost of selling it.
SELECT plan_type, sales_channel, COUNT(*) AS activated,
       ROUND(100.0 * AVG(churn_n IS NOT NULL AND churn_n - act_n <= 2), 1) AS left_within_3_months_pct
FROM subs WHERE activation_date BETWEEN '2023-01-01' AND '2026-03-31'
GROUP BY plan_type, sales_channel ORDER BY plan_type, left_within_3_months_pct DESC;

-- @Q05 Cohort retention -----------------------------------------------------------------
-- Why: a cohort is only counted at month N if it is old enough (data ends 2026-06), so no cohort looks better than it is.
WITH c AS (
    SELECT substr(activation_date, 1, 4) || '-Q' || ((CAST(substr(activation_date, 6, 2) AS INT) + 2) / 3) AS cohort,
           act_n, churn_n FROM subs WHERE activation_date BETWEEN '2023-01-01' AND '2025-12-31')
SELECT cohort, COUNT(*) AS activated,
       ROUND(100.0 * AVG(churn_n IS NULL OR churn_n - act_n >= 3), 1) AS active_3m,
       ROUND(100.0 * AVG(churn_n IS NULL OR churn_n - act_n >= 6), 1) AS active_6m,
       CASE WHEN MAX(act_n) + 12 <= 2026 * 12 + 6 THEN ROUND(100.0 * AVG(churn_n IS NULL OR churn_n - act_n >= 12), 1) END AS active_12m
FROM c GROUP BY cohort ORDER BY cohort;

-- @Q06 Postpaid churn by tenure ------------------------------------------------------------
-- Why: tenure month 12 is the last month of the 12-month contract. Customers leave when the contract lets them.
SELECT (CAST(substr(b.month, 1, 4) AS INT) * 12 + CAST(substr(b.month, 6, 2) AS INT)) - s.act_n + 1 AS tenure_month,
       COUNT(*) AS active, ROUND(100.0 * AVG(b.left_now), 2) AS churn_pct
FROM base b JOIN subs s USING (subscriber_id)
WHERE b.plan_type = 'Postpaid'
GROUP BY tenure_month HAVING tenure_month BETWEEN 1 AND 36 ORDER BY tenure_month;

-- @Q07 Churn by province, 2025 ------------------------------------------------------------------
SELECT b.province, COUNT(DISTINCT b.subscriber_id) AS subscribers,
       ROUND(100.0 * SUM(b.left_now) / COUNT(*), 2) AS monthly_churn_pct,
       (SELECT ROUND(AVG(avg_download_mbps), 1) FROM network_quality n
         WHERE n.province = b.province AND n.month BETWEEN '2025-01' AND '2025-12') AS download_mbps
FROM base b WHERE b.month BETWEEN '2025-01' AND '2025-12'
GROUP BY b.province ORDER BY monthly_churn_pct DESC;

-- @Q08 Battambang, month by month ------------------------------------------------------------------
-- How to find it: the province with the largest gap between its best and worst month in 2025 (Battambang).
-- Why: churn rose in the same months that speed fell and outages jumped. That points to the network, not to price.
SELECT b.month, ROUND(100.0 * AVG(b.left_now), 2) AS churn_pct,
       n.avg_download_mbps, n.dropped_call_pct, n.outage_hours
FROM base b JOIN network_quality n ON n.province = b.province AND n.month = b.month
WHERE b.province = 'Battambang' AND b.month BETWEEN '2025-01' AND '2025-12'
GROUP BY b.month ORDER BY b.month;

-- @Q09 Complaints: resolution and churn afterwards -----------------------------------------------------
-- Why: a slow resolution, not the complaint itself, is what drives people away. Complaints after March 2026
-- are left out because 90 days have not passed yet. COALESCE counts subscribers who never left as 0:
-- without it, AVG would skip them (their churn_date is NULL) and only count people who left.
WITH c AS (
    SELECT c.*, s.churn_date,
           (c.resolved_date IS NULL OR julianday(c.resolved_date) - julianday(c.complaint_date) > 7) AS slow
    FROM complaints c JOIN subscribers s USING (subscriber_id)
    WHERE c.complaint_date <= '2026-03-31')
SELECT category, COUNT(*) AS complaints, ROUND(100.0 * AVG(NOT slow), 1) AS resolved_in_7_days_pct,
       ROUND(100.0 * AVG(CASE WHEN NOT slow THEN COALESCE(churn_date > complaint_date AND julianday(churn_date) - julianday(complaint_date) <= 90, 0) END), 1) AS left_90d_if_fast_pct,
       ROUND(100.0 * AVG(CASE WHEN slow THEN COALESCE(churn_date > complaint_date AND julianday(churn_date) - julianday(complaint_date) <= 90, 0) END), 1) AS left_90d_if_slow_pct
FROM c GROUP BY category
UNION ALL
SELECT 'All', COUNT(*), ROUND(100.0 * AVG(NOT slow), 1),
       ROUND(100.0 * AVG(CASE WHEN NOT slow THEN COALESCE(churn_date > complaint_date AND julianday(churn_date) - julianday(complaint_date) <= 90, 0) END), 1),
       ROUND(100.0 * AVG(CASE WHEN slow THEN COALESCE(churn_date > complaint_date AND julianday(churn_date) - julianday(complaint_date) <= 90, 0) END), 1)
FROM c;

-- @Q10 Usage before leaving -----------------------------------------------------------------------------
-- Why: if usage falls before people leave, the drop is an early warning the company can act on.
SELECT s.churn_n - ((CAST(substr(u.month, 1, 4) AS INT) * 12 + CAST(substr(u.month, 6, 2) AS INT))) AS months_before_leaving,
       COUNT(*) AS subscribers, ROUND(AVG(u.data_gb), 2) AS avg_data_gb, ROUND(AVG(u.revenue_usd), 2) AS avg_revenue_usd,
       ROUND(AVG(u.active_days), 1) AS avg_active_days
FROM monthly_usage u JOIN subs s USING (subscriber_id)
WHERE s.status = 'Churned'
GROUP BY months_before_leaving HAVING months_before_leaving BETWEEN 1 AND 6
ORDER BY months_before_leaving DESC;

-- @Q11 The price change on Monthly Data 5 ---------------------------------------------------------------
SELECT month,
       ROUND(100.0 * SUM(CASE WHEN plan_id = 'PRE-DATA5' THEN left_now END) / SUM(plan_id = 'PRE-DATA5'), 2) AS data5_churn_pct,
       ROUND(100.0 * SUM(CASE WHEN plan_id <> 'PRE-DATA5' THEN left_now END) / SUM(plan_id <> 'PRE-DATA5'), 2) AS other_prepaid_churn_pct
FROM base WHERE plan_type = 'Prepaid' AND month BETWEEN '2025-01' AND '2025-12'
GROUP BY month ORDER BY month;

-- @Q12 Monthly revenue lost through churn in 2025 -------------------------------------------------------
-- Why: revenue per leaver is taken before usage fell, so the loss is not understated.
WITH lost AS (
    SELECT s.subscriber_id, s.plan_type,
           (SELECT AVG(u.revenue_usd) FROM monthly_usage u WHERE u.subscriber_id = s.subscriber_id
              AND (CAST(substr(u.month, 1, 4) AS INT) * 12 + CAST(substr(u.month, 6, 2) AS INT)) BETWEEN s.churn_n - 3 AND s.churn_n - 1) AS monthly_revenue
    FROM subs s WHERE s.churn_date BETWEEN '2025-01-01' AND '2025-12-31')
SELECT plan_type, COUNT(*) AS leavers, ROUND(AVG(monthly_revenue), 2) AS avg_monthly_revenue,
       ROUND(SUM(monthly_revenue), 0) AS monthly_revenue_lost_usd, ROUND(12 * SUM(monthly_revenue), 0) AS yearly_revenue_lost_usd
FROM lost GROUP BY plan_type
UNION ALL
SELECT 'Total', COUNT(*), ROUND(AVG(monthly_revenue), 2), ROUND(SUM(monthly_revenue), 0), ROUND(12 * SUM(monthly_revenue), 0) FROM lost;
