-- ============================================================================
-- Oracle Database Load & Validation Script
-- Project: Credit Card Transaction and Fraud Pattern Analysis
-- ============================================================================
-- NOTE: In Oracle Database, bulk CSV loading from data/clean/*.csv is executed
-- using SQL*Loader (sqlldr) or Oracle External Tables / SQLcl `LOAD` command.
-- Below are the exact SQLcl LOAD commands, SQL*Loader control templates, and
-- post-load reconciliation checks.

-- ----------------------------------------------------------------------------
-- Option A: Oracle SQLcl Direct CSV Load (Recommended for local/dev Oracle)
-- Run from the project root directory: sql user/pass@db @sql/oracle_load.sql
-- ----------------------------------------------------------------------------
SET DEFINE OFF;
SET SQLFORMAT CSV;

LOAD DIM_CARDHOLDERS data/clean/dim_cardholders.csv
LOAD DIM_CARDS       data/clean/dim_cards.csv
LOAD DIM_MERCHANTS   data/clean/dim_merchants.csv
LOAD DIM_CHANNELS    data/clean/dim_channels.csv
LOAD DIM_DATE        data/clean/dim_date.csv
LOAD FACT_TRANSACTIONS data/clean/fact_transactions.csv
LOAD FACT_FRAUD_ALERTS data/clean/fact_fraud_alerts.csv

-- ----------------------------------------------------------------------------
-- Option B: SQL*Loader Control File Reference (for FACT_TRANSACTIONS)
-- Save as fact_transactions.ctl and invoke:
--   sqlldr userid=user/pass@db control=fact_transactions.ctl log=txn_load.log
-- ----------------------------------------------------------------------------
/*
OPTIONS (SKIP=1, DIRECT=TRUE)
LOAD DATA
INFILE 'data/clean/fact_transactions.csv'
INTO TABLE FACT_TRANSACTIONS
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    transaction_id,
    card_id,
    cardholder_id,
    merchant_id,
    channel_id,
    transaction_timestamp TIMESTAMP "YYYY-MM-DD HH24:MI:SS",
    transaction_date      DATE "YYYY-MM-DD",
    amount,
    currency,
    is_international,
    distance_from_home_km,
    transaction_status,
    is_fraud,
    fraud_type,
    dispute_amount,
    settlement_date       DATE "YYYY-MM-DD"
)
*/

-- ----------------------------------------------------------------------------
-- Option C: Post-Load Row Count & Referential Integrity Reconciliation
-- ----------------------------------------------------------------------------
SELECT 'DIM_CARDHOLDERS'   AS table_name, COUNT(*) AS row_count FROM DIM_CARDHOLDERS
UNION ALL
SELECT 'DIM_CARDS'         AS table_name, COUNT(*) AS row_count FROM DIM_CARDS
UNION ALL
SELECT 'DIM_MERCHANTS'     AS table_name, COUNT(*) AS row_count FROM DIM_MERCHANTS
UNION ALL
SELECT 'DIM_CHANNELS'      AS table_name, COUNT(*) AS row_count FROM DIM_CHANNELS
UNION ALL
SELECT 'DIM_DATE'          AS table_name, COUNT(*) AS row_count FROM DIM_DATE
UNION ALL
SELECT 'FACT_TRANSACTIONS' AS table_name, COUNT(*) AS row_count FROM FACT_TRANSACTIONS
UNION ALL
SELECT 'FACT_FRAUD_ALERTS' AS table_name, COUNT(*) AS row_count FROM FACT_FRAUD_ALERTS;

-- Verify zero orphan foreign keys
SELECT COUNT(*) AS orphan_txn_cards
FROM FACT_TRANSACTIONS t
LEFT JOIN DIM_CARDS c ON t.card_id = c.card_id
WHERE c.card_id IS NULL;

SELECT COUNT(*) AS orphan_alerts
FROM FACT_FRAUD_ALERTS a
LEFT JOIN FACT_TRANSACTIONS t ON a.transaction_id = t.transaction_id
WHERE t.transaction_id IS NULL;
