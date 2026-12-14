-- ============================================================================
-- Oracle Analytical SQL Queries (12 Business & Fraud Detection Queries)
-- Project: Credit Card Transaction and Fraud Pattern Analysis
-- Demonstrates: SELECT, WHERE, ORDER BY, GROUP BY, HAVING, JOIN, LEFT JOIN,
--   CASE WHEN, aggregates (MEDIAN/AVG/SUM), subqueries, CTEs, RANK,
--   ROW_NUMBER, LAG, and sliding-window velocity checks across midnight.
-- ============================================================================

-- ----------------------------------------------------------------------------
-- QUERY 1: Transaction Volume & Fraud Exposure by Merchant Category
-- Business Question: How do transaction volume, spend, fraud count, and fraud
--   rate vary across the 10 merchant categories?
-- Explanation: Joins FACT_TRANSACTIONS with DIM_MERCHANTS, aggregates volume
--   and fraud counts using CASE WHEN, and guards against zero denominators.
-- Expected Output Columns:
--   merchant_category, total_txns, total_amount_usd, fraud_count, fraud_amount_usd, fraud_rate_pct
-- ----------------------------------------------------------------------------
SELECT
    m.merchant_category,
    COUNT(t.transaction_id) AS total_txns,
    ROUND(SUM(t.amount), 2) AS total_amount_usd,
    SUM(CASE WHEN t.is_fraud = 1 THEN 1 ELSE 0 END) AS fraud_count,
    ROUND(SUM(CASE WHEN t.is_fraud = 1 THEN t.amount ELSE 0 END), 2) AS fraud_amount_usd,
    ROUND(
        SUM(CASE WHEN t.is_fraud = 1 THEN 1 ELSE 0 END) * 100.0
        / NULLIF(COUNT(t.transaction_id), 0),
        3
    ) AS fraud_rate_pct
FROM FACT_TRANSACTIONS t
JOIN DIM_MERCHANTS m ON t.merchant_id = m.merchant_id
GROUP BY m.merchant_category
ORDER BY fraud_rate_pct DESC, fraud_amount_usd DESC;


-- ----------------------------------------------------------------------------
-- QUERY 2: Average and Median Transaction Ticket by Customer Segment & Fraud
-- Business Question: How do average and median spend differ across customer
--   segments for legitimate versus fraudulent transactions?
-- Explanation: Uses Oracle's native MEDIAN() and AVG() grouped by segment and
--   is_fraud outcome to illustrate skew from high-value fraud outliers.
-- Expected Output Columns:
--   customer_segment, outcome_label, txn_count, avg_amount_usd, median_amount_usd
-- ----------------------------------------------------------------------------
SELECT
    ch.customer_segment,
    CASE WHEN t.is_fraud = 1 THEN 'Fraud' ELSE 'Legitimate' END AS outcome_label,
    COUNT(t.transaction_id) AS txn_count,
    ROUND(AVG(t.amount), 2) AS avg_amount_usd,
    ROUND(MEDIAN(t.amount), 2) AS median_amount_usd
FROM FACT_TRANSACTIONS t
JOIN DIM_CARDHOLDERS ch ON t.cardholder_id = ch.cardholder_id
GROUP BY ch.customer_segment, CASE WHEN t.is_fraud = 1 THEN 'Fraud' ELSE 'Legitimate' END
ORDER BY ch.customer_segment, outcome_label;


-- ----------------------------------------------------------------------------
-- QUERY 3: Fraud Rate by Payment Channel & Authentication Method
-- Business Question: Which payment channels (Card-Present vs. CNP) carry the
--   highest fraud rate and fraud value share?
-- Explanation: Joins DIM_CHANNELS and uses conditional aggregation (CASE WHEN)
--   to compare fraud rate and fraud value rate across channels.
-- Expected Output Columns:
--   channel_name, entry_mode, auth_method, is_card_present, total_txns, fraud_count, fraud_rate_pct, fraud_value_rate_pct
-- ----------------------------------------------------------------------------
SELECT
    cn.channel_name,
    cn.entry_mode,
    cn.auth_method,
    cn.is_card_present,
    COUNT(t.transaction_id) AS total_txns,
    SUM(CASE WHEN t.is_fraud = 1 THEN 1 ELSE 0 END) AS fraud_count,
    ROUND(
        SUM(CASE WHEN t.is_fraud = 1 THEN 1 ELSE 0 END) * 100.0
        / NULLIF(COUNT(t.transaction_id), 0),
        3
    ) AS fraud_rate_pct,
    ROUND(
        SUM(CASE WHEN t.is_fraud = 1 THEN t.amount ELSE 0 END) * 100.0
        / NULLIF(SUM(t.amount), 0),
        3
    ) AS fraud_value_rate_pct
FROM FACT_TRANSACTIONS t
JOIN DIM_CHANNELS cn ON t.channel_id = cn.channel_id
GROUP BY cn.channel_name, cn.entry_mode, cn.auth_method, cn.is_card_present
ORDER BY fraud_rate_pct DESC;


-- ----------------------------------------------------------------------------
-- QUERY 4: Monthly Trend & Month-over-Month (MoM) Fraud Growth Using LAG()
-- Business Question: What is the monthly trajectory of transaction volume,
--   fraud count, and MoM percentage growth across 2024-2025?
-- Explanation: Uses a monthly CTE joined to DIM_DATE and applies LAG() over
--   year_month to compute prior-month fraud count and MoM growth %.
-- Expected Output Columns:
--   year_month, total_txns, fraud_count, prev_month_fraud, mom_fraud_growth_pct, fraud_rate_pct
-- ----------------------------------------------------------------------------
WITH monthly_metrics AS (
    SELECT
        d.year_month,
        COUNT(t.transaction_id) AS total_txns,
        SUM(CASE WHEN t.is_fraud = 1 THEN 1 ELSE 0 END) AS fraud_count,
        ROUND(
            SUM(CASE WHEN t.is_fraud = 1 THEN 1 ELSE 0 END) * 100.0
            / NULLIF(COUNT(t.transaction_id), 0),
            3
        ) AS fraud_rate_pct
    FROM FACT_TRANSACTIONS t
    JOIN DIM_DATE d ON t.transaction_date = d.full_date
    GROUP BY d.year_month
)
SELECT
    year_month,
    total_txns,
    fraud_count,
    LAG(fraud_count) OVER (ORDER BY year_month) AS prev_month_fraud,
    ROUND(
        (fraud_count - LAG(fraud_count) OVER (ORDER BY year_month)) * 100.0
        / NULLIF(LAG(fraud_count) OVER (ORDER BY year_month), 0),
        2
    ) AS mom_fraud_growth_pct,
    fraud_rate_pct
FROM monthly_metrics
ORDER BY year_month;


-- ----------------------------------------------------------------------------
-- QUERY 5: Card Velocity Burst Detection & Midnight Rollover Edge Cases
-- Business Question: Which cards exhibit rapid multi-transaction bursts within
--   10-30 minutes, including midnight date rollovers (23:50 to 00:10)?
-- Explanation: Uses LAG() to measure exact elapsed minutes between consecutive
--   transactions on the same card_id and RANGE BETWEEN INTERVAL '30' MINUTE
--   PRECEDING to count sliding-window velocity regardless of midnight date change.
-- Expected Output Columns:
--   transaction_id, card_id, prev_timestamp, transaction_timestamp, mins_since_prev, txns_in_30m, midnight_rollover_flag, is_fraud
-- ----------------------------------------------------------------------------
WITH card_velocity AS (
    SELECT
        t.transaction_id,
        t.card_id,
        t.transaction_timestamp,
        t.amount,
        t.is_fraud,
        LAG(t.transaction_timestamp) OVER (
            PARTITION BY t.card_id
            ORDER BY t.transaction_timestamp
        ) AS prev_timestamp,
        ROUND(
            (CAST(t.transaction_timestamp AS DATE)
             - CAST(LAG(t.transaction_timestamp) OVER (PARTITION BY t.card_id ORDER BY t.transaction_timestamp) AS DATE)) * 1440,
            2
        ) AS mins_since_prev,
        COUNT(*) OVER (
            PARTITION BY t.card_id
            ORDER BY t.transaction_timestamp
            RANGE BETWEEN INTERVAL '30' MINUTE PRECEDING AND CURRENT ROW
        ) AS txns_in_30m
    FROM FACT_TRANSACTIONS t
)
SELECT
    transaction_id,
    card_id,
    prev_timestamp,
    transaction_timestamp,
    mins_since_prev,
    txns_in_30m,
    CASE
        WHEN prev_timestamp IS NOT NULL
         AND TRUNC(transaction_timestamp) > TRUNC(prev_timestamp)
         AND mins_since_prev <= 30
        THEN 1 ELSE 0
    END AS midnight_rollover_flag,
    is_fraud
FROM card_velocity
WHERE txns_in_30m >= 3 OR (mins_since_prev IS NOT NULL AND mins_since_prev <= 10)
ORDER BY txns_in_30m DESC, mins_since_prev ASC;


-- ----------------------------------------------------------------------------
-- QUERY 6: Top 5 and Bottom 5 Merchants by Fraud Rate (Minimum 25 Txns)
-- Business Question: Which individual merchants rank highest and lowest in
--   fraud rate among active merchants with statistically meaningful volume?
-- Explanation: Uses HAVING COUNT(*) >= 25 to exclude tiny-denominator noise,
--   then applies RANK() ascending and descending inside a CTE.
-- Expected Output Columns:
--   rank_group, rank_pos, merchant_id, merchant_name, merchant_category, total_txns, fraud_count, fraud_rate_pct
-- ----------------------------------------------------------------------------
WITH merchant_stats AS (
    SELECT
        m.merchant_id,
        m.merchant_name,
        m.merchant_category,
        COUNT(t.transaction_id) AS total_txns,
        SUM(CASE WHEN t.is_fraud = 1 THEN 1 ELSE 0 END) AS fraud_count,
        ROUND(
            SUM(CASE WHEN t.is_fraud = 1 THEN 1 ELSE 0 END) * 100.0
            / NULLIF(COUNT(t.transaction_id), 0),
            2
        ) AS fraud_rate_pct
    FROM FACT_TRANSACTIONS t
    JOIN DIM_MERCHANTS m ON t.merchant_id = m.merchant_id
    GROUP BY m.merchant_id, m.merchant_name, m.merchant_category
    HAVING COUNT(t.transaction_id) >= 25
),
ranked_merchants AS (
    SELECT
        merchant_id,
        merchant_name,
        merchant_category,
        total_txns,
        fraud_count,
        fraud_rate_pct,
        RANK() OVER (ORDER BY fraud_rate_pct DESC, fraud_count DESC) AS high_risk_rank,
        RANK() OVER (ORDER BY fraud_rate_pct ASC, total_txns DESC)  AS low_risk_rank
    FROM merchant_stats
)
SELECT 'Top 5 Highest Risk' AS rank_group, high_risk_rank AS rank_pos,
       merchant_id, merchant_name, merchant_category, total_txns, fraud_count, fraud_rate_pct
FROM ranked_merchants
WHERE high_risk_rank <= 5
UNION ALL
SELECT 'Bottom 5 Lowest Risk' AS rank_group, low_risk_rank AS rank_pos,
       merchant_id, merchant_name, merchant_category, total_txns, fraud_count, fraud_rate_pct
FROM ranked_merchants
WHERE low_risk_rank <= 5
ORDER BY rank_group DESC, rank_pos ASC;


-- ----------------------------------------------------------------------------
-- QUERY 7: Top Merchant Category per Region Using ROW_NUMBER()
-- Business Question: What is the highest fraud-exposure merchant category
--   within each merchant region (including Cross-Border)?
-- Explanation: Aggregates fraud dollar exposure by region and category, then
--   partitions ROW_NUMBER() by merchant_region to pick the #1 category per region.
-- Expected Output Columns:
--   merchant_region, merchant_category, total_txns, fraud_count, fraud_amount_usd
-- ----------------------------------------------------------------------------
WITH regional_cat AS (
    SELECT
        m.merchant_region,
        m.merchant_category,
        COUNT(t.transaction_id) AS total_txns,
        SUM(CASE WHEN t.is_fraud = 1 THEN 1 ELSE 0 END) AS fraud_count,
        ROUND(SUM(CASE WHEN t.is_fraud = 1 THEN t.amount ELSE 0 END), 2) AS fraud_amount_usd,
        ROW_NUMBER() OVER (
            PARTITION BY m.merchant_region
            ORDER BY SUM(CASE WHEN t.is_fraud = 1 THEN t.amount ELSE 0 END) DESC
        ) AS rn
    FROM FACT_TRANSACTIONS t
    JOIN DIM_MERCHANTS m ON t.merchant_id = m.merchant_id
    GROUP BY m.merchant_region, m.merchant_category
)
SELECT merchant_region, merchant_category, total_txns, fraud_count, fraud_amount_usd
FROM regional_cat
WHERE rn = 1
ORDER BY fraud_amount_usd DESC;


-- ----------------------------------------------------------------------------
-- QUERY 8: Operational Exception & Unsettled Transaction Audit (LEFT JOIN)
-- Business Question: How do transaction statuses and open fraud alert
--   investigations distribute across fraud vs. legitimate transactions?
-- Explanation: LEFT JOINs FACT_FRAUD_ALERTS onto FACT_TRANSACTIONS to analyze
--   Pending/Declined authorizations and Under_Investigation alert backlogs.
-- Expected Output Columns:
--   transaction_status, alert_status_group, txn_count, fraud_count, avg_risk_score
-- ----------------------------------------------------------------------------
SELECT
    t.transaction_status,
    COALESCE(a.alert_status, 'No_Alert_Raised') AS alert_status_group,
    COUNT(t.transaction_id) AS txn_count,
    SUM(CASE WHEN t.is_fraud = 1 THEN 1 ELSE 0 END) AS fraud_count,
    ROUND(AVG(a.risk_score), 2) AS avg_risk_score
FROM FACT_TRANSACTIONS t
LEFT JOIN FACT_FRAUD_ALERTS a ON t.transaction_id = a.transaction_id
GROUP BY t.transaction_status, COALESCE(a.alert_status, 'No_Alert_Raised')
ORDER BY txn_count DESC;


-- ----------------------------------------------------------------------------
-- QUERY 9: Rule Precision, Recall & False Positive Comparison vs. Labelled Fraud
-- Business Question: How accurately does the combined multi-rule fraud engine
--   detect labelled fraud compared to ground-truth is_fraud?
-- Explanation: Queries VW_TRANSACTIONS_ENRICHED to compute TP, FP, FN, TN,
--   Precision %, Recall %, and False Positive Rate % with NULLIF guards.
-- Expected Output Columns:
--   total_txns, actual_fraud, flagged_txns, true_positives, false_positives, precision_pct, recall_pct, fpr_pct
-- ----------------------------------------------------------------------------
WITH flagged AS (
    SELECT
        transaction_id,
        is_fraud,
        CASE
            WHEN rule_high_amount_outlier = 1
              OR rule_velocity_burst = 1
              OR rule_midnight_cnp_crossborder = 1
              OR rule_high_risk_utilization = 1
            THEN 1 ELSE 0
        END AS any_rule_flagged
    FROM VW_TRANSACTIONS_ENRICHED
)
SELECT
    COUNT(*) AS total_txns,
    SUM(is_fraud) AS actual_fraud,
    SUM(any_rule_flagged) AS flagged_txns,
    SUM(CASE WHEN any_rule_flagged = 1 AND is_fraud = 1 THEN 1 ELSE 0 END) AS true_positives,
    SUM(CASE WHEN any_rule_flagged = 1 AND is_fraud = 0 THEN 1 ELSE 0 END) AS false_positives,
    ROUND(
        SUM(CASE WHEN any_rule_flagged = 1 AND is_fraud = 1 THEN 1 ELSE 0 END) * 100.0
        / NULLIF(SUM(any_rule_flagged), 0),
        2
    ) AS precision_pct,
    ROUND(
        SUM(CASE WHEN any_rule_flagged = 1 AND is_fraud = 1 THEN 1 ELSE 0 END) * 100.0
        / NULLIF(SUM(is_fraud), 0),
        2
    ) AS recall_pct,
    ROUND(
        SUM(CASE WHEN any_rule_flagged = 1 AND is_fraud = 0 THEN 1 ELSE 0 END) * 100.0
        / NULLIF(SUM(CASE WHEN is_fraud = 0 THEN 1 ELSE 0 END), 0),
        2
    ) AS fpr_pct
FROM flagged;


-- ----------------------------------------------------------------------------
-- QUERY 10: Fraud Concentration Analysis (Top 20% Cards Share of Total Fraud)
-- Business Question: What percentage of total fraud losses is concentrated in
--   the top 20% highest-fraud cards (Pareto / repeat-target concentration)?
-- Explanation: Uses NTILE(5) inside a CTE over cards with >= 1 fraud event
--   to calculate the share of fraud value in the top quintile.
-- Expected Output Columns:
--   card_quintile, card_count, fraud_txns, fraud_loss_usd, share_of_fraud_loss_pct
-- ----------------------------------------------------------------------------
WITH card_fraud AS (
    SELECT
        card_id,
        COUNT(*) AS fraud_txns,
        SUM(amount) AS fraud_loss_usd
    FROM FACT_TRANSACTIONS
    WHERE is_fraud = 1
    GROUP BY card_id
),
quintiled AS (
    SELECT
        card_id,
        fraud_txns,
        fraud_loss_usd,
        NTILE(5) OVER (ORDER BY fraud_loss_usd DESC) AS card_quintile
    FROM card_fraud
)
SELECT
    card_quintile,
    COUNT(card_id) AS card_count,
    SUM(fraud_txns) AS fraud_txns,
    ROUND(SUM(fraud_loss_usd), 2) AS fraud_loss_usd,
    ROUND(
        SUM(fraud_loss_usd) * 100.0
        / NULLIF(SUM(SUM(fraud_loss_usd)) OVER (), 0),
        2
    ) AS share_of_fraud_loss_pct
FROM quintiled
GROUP BY card_quintile
ORDER BY card_quintile;


-- ----------------------------------------------------------------------------
-- QUERY 11: Above-Average Fraud Rate Segments (Subquery Comparison)
-- Business Question: Which combinations of customer segment and credit score
--   band exceed the portfolio's overall fraud rate?
-- Explanation: Uses a scalar subquery in the HAVING clause to compare each
--   segment's fraud rate against the global portfolio average fraud rate.
-- Expected Output Columns:
--   customer_segment, credit_score_band, total_txns, fraud_count, segment_fraud_rate_pct
-- ----------------------------------------------------------------------------
SELECT
    ch.customer_segment,
    ch.credit_score_band,
    COUNT(t.transaction_id) AS total_txns,
    SUM(CASE WHEN t.is_fraud = 1 THEN 1 ELSE 0 END) AS fraud_count,
    ROUND(
        SUM(CASE WHEN t.is_fraud = 1 THEN 1 ELSE 0 END) * 100.0
        / NULLIF(COUNT(t.transaction_id), 0),
        3
    ) AS segment_fraud_rate_pct
FROM FACT_TRANSACTIONS t
JOIN DIM_CARDHOLDERS ch ON t.cardholder_id = ch.cardholder_id
GROUP BY ch.customer_segment, ch.credit_score_band
HAVING (
    SUM(CASE WHEN t.is_fraud = 1 THEN 1 ELSE 0 END) * 100.0
    / NULLIF(COUNT(t.transaction_id), 0)
) > (
    SELECT SUM(CASE WHEN is_fraud = 1 THEN 1 ELSE 0 END) * 100.0 / NULLIF(COUNT(*), 0)
    FROM FACT_TRANSACTIONS
)
ORDER BY segment_fraud_rate_pct DESC;


-- ----------------------------------------------------------------------------
-- QUERY 12: Cardholder Account-Tenure Cohort Fraud Lifecycle Analysis
-- Business Question: Does fraud vulnerability differ by cardholder account
--   tenure cohort (account open year) and international usage?
-- Explanation: Groups cardholders into account_open_year cohorts and evaluates
--   domestic vs. cross-border fraud rate over the cardholder lifecycle.
-- Expected Output Columns:
--   account_open_year, is_international, total_txns, fraud_count, fraud_rate_pct, avg_amount_usd
-- ----------------------------------------------------------------------------
SELECT
    EXTRACT(YEAR FROM ch.account_open_date) AS account_open_year,
    t.is_international,
    COUNT(t.transaction_id) AS total_txns,
    SUM(CASE WHEN t.is_fraud = 1 THEN 1 ELSE 0 END) AS fraud_count,
    ROUND(
        SUM(CASE WHEN t.is_fraud = 1 THEN 1 ELSE 0 END) * 100.0
        / NULLIF(COUNT(t.transaction_id), 0),
        3
    ) AS fraud_rate_pct,
    ROUND(AVG(t.amount), 2) AS avg_amount_usd
FROM FACT_TRANSACTIONS t
JOIN DIM_CARDHOLDERS ch ON t.cardholder_id = ch.cardholder_id
GROUP BY EXTRACT(YEAR FROM ch.account_open_date), t.is_international
ORDER BY account_open_year, t.is_international;
