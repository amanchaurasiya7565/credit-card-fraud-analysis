-- ============================================================================
-- Oracle Analytical Views for BI & Fraud Operations
-- Project: Credit Card Transaction and Fraud Pattern Analysis
-- ============================================================================

-- 1. Enriched Transaction View with Rule-Based Fraud Flags & Velocity Metrics
CREATE OR REPLACE VIEW VW_TRANSACTIONS_ENRICHED AS
WITH cardholder_stats AS (
    SELECT
        t.cardholder_id,
        AVG(t.amount) AS holder_avg_amount
    FROM FACT_TRANSACTIONS t
    GROUP BY t.cardholder_id
),
velocity_calc AS (
    SELECT
        t.transaction_id,
        t.card_id,
        t.cardholder_id,
        t.merchant_id,
        t.channel_id,
        t.transaction_timestamp,
        t.transaction_date,
        t.amount,
        t.currency,
        t.is_international,
        t.distance_from_home_km,
        t.transaction_status,
        t.is_fraud,
        t.fraud_type,
        t.dispute_amount,
        t.settlement_date,
        EXTRACT(HOUR FROM t.transaction_timestamp) AS txn_hour,
        COUNT(*) OVER (
            PARTITION BY t.card_id
            ORDER BY t.transaction_timestamp
            RANGE BETWEEN INTERVAL '10' MINUTE PRECEDING AND CURRENT ROW
        ) AS txns_in_10m,
        COUNT(*) OVER (
            PARTITION BY t.card_id
            ORDER BY t.transaction_timestamp
            RANGE BETWEEN INTERVAL '30' MINUTE PRECEDING AND CURRENT ROW
        ) AS txns_in_30m,
        ROUND(
            (CAST(t.transaction_timestamp AS DATE)
             - CAST(LAG(t.transaction_timestamp) OVER (PARTITION BY t.card_id ORDER BY t.transaction_timestamp) AS DATE)) * 1440,
            2
        ) AS mins_since_prev_txn
    FROM FACT_TRANSACTIONS t
)
SELECT
    v.transaction_id,
    v.card_id,
    v.cardholder_id,
    v.merchant_id,
    v.channel_id,
    v.transaction_timestamp,
    v.transaction_date,
    d.year_month,
    d.quarter,
    d.day_of_week,
    d.is_weekend,
    v.txn_hour,
    CASE WHEN v.txn_hour BETWEEN 0 AND 4 THEN 1 ELSE 0 END AS is_midnight_window,
    v.amount,
    v.currency,
    v.is_international,
    v.distance_from_home_km,
    v.transaction_status,
    v.is_fraud,
    v.fraud_type,
    v.dispute_amount,
    v.settlement_date,
    ch.customer_segment,
    ch.credit_score_band,
    ch.credit_limit,
    ch.home_region,
    c.card_network,
    c.card_tier,
    c.card_type,
    m.merchant_name,
    m.merchant_category,
    m.merchant_region,
    m.merchant_country,
    m.merchant_risk_tier,
    cn.channel_name,
    cn.entry_mode,
    cn.is_card_present,
    v.txns_in_10m,
    v.txns_in_30m,
    v.mins_since_prev_txn,
    CASE WHEN v.amount > 1200 OR v.amount > 3 * hs.holder_avg_amount THEN 1 ELSE 0 END AS rule_high_amount_outlier,
    CASE WHEN v.txns_in_10m >= 2 OR v.txns_in_30m >= 3 THEN 1 ELSE 0 END AS rule_velocity_burst,
    CASE WHEN v.txn_hour BETWEEN 0 AND 4 AND (cn.is_card_present = 0 OR v.is_international = 1) THEN 1 ELSE 0 END AS rule_midnight_cnp_crossborder,
    CASE WHEN m.merchant_risk_tier = 'High' AND (v.amount / NULLIF(ch.credit_limit, 0)) >= 0.20 THEN 1 ELSE 0 END AS rule_high_risk_utilization
FROM velocity_calc v
JOIN DIM_DATE d           ON v.transaction_date = d.full_date
JOIN DIM_CARDHOLDERS ch   ON v.cardholder_id    = ch.cardholder_id
JOIN DIM_CARDS c          ON v.card_id          = c.card_id
JOIN DIM_MERCHANTS m      ON v.merchant_id      = m.merchant_id
JOIN DIM_CHANNELS cn      ON v.channel_id       = cn.channel_id
JOIN cardholder_stats hs  ON v.cardholder_id    = hs.cardholder_id;

-- 2. Monthly Fraud KPI Summary View
CREATE OR REPLACE VIEW VW_MONTHLY_FRAUD_KPI AS
SELECT
    d.year_month,
    d.year,
    d.quarter,
    COUNT(t.transaction_id) AS total_transactions,
    ROUND(SUM(t.amount), 2) AS total_amount_usd,
    SUM(CASE WHEN t.is_fraud = 1 THEN 1 ELSE 0 END) AS fraud_count,
    ROUND(SUM(CASE WHEN t.is_fraud = 1 THEN t.amount ELSE 0 END), 2) AS fraud_amount_usd,
    ROUND(SUM(CASE WHEN t.is_fraud = 1 THEN 1 ELSE 0 END) * 100.0 / NULLIF(COUNT(t.transaction_id), 0), 3) AS fraud_rate_pct,
    ROUND(AVG(t.amount), 2) AS avg_ticket_usd
FROM FACT_TRANSACTIONS t
JOIN DIM_DATE d ON t.transaction_date = d.full_date
GROUP BY d.year_month, d.year, d.quarter;

-- 3. Fraud Alert Investigation & Recovery Summary View
CREATE OR REPLACE VIEW VW_FRAUD_ALERT_SUMMARY AS
SELECT
    a.alert_status,
    a.rule_triggered,
    COUNT(a.alert_id) AS alert_count,
    ROUND(AVG(a.risk_score), 2) AS avg_risk_score,
    ROUND(SUM(t.dispute_amount), 2) AS total_dispute_usd,
    ROUND(SUM(a.recovery_amount), 2) AS total_recovery_usd,
    ROUND(SUM(a.recovery_amount) * 100.0 / NULLIF(SUM(t.dispute_amount), 0), 2) AS recovery_rate_pct
FROM FACT_FRAUD_ALERTS a
JOIN FACT_TRANSACTIONS t ON a.transaction_id = t.transaction_id
GROUP BY a.alert_status, a.rule_triggered;
