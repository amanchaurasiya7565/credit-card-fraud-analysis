-- ============================================================================
-- Oracle Database 19c/21c Star Schema DDL
-- Project: Credit Card Transaction and Fraud Pattern Analysis
-- Organization: ApexPay Card Services (Synthetic)
-- ============================================================================

-- Drop child tables first for clean re-runs
BEGIN EXECUTE IMMEDIATE 'DROP TABLE FACT_FRAUD_ALERTS CASCADE CONSTRAINTS'; EXCEPTION WHEN OTHERS THEN NULL; END;
/
BEGIN EXECUTE IMMEDIATE 'DROP TABLE FACT_TRANSACTIONS CASCADE CONSTRAINTS'; EXCEPTION WHEN OTHERS THEN NULL; END;
/
BEGIN EXECUTE IMMEDIATE 'DROP TABLE DIM_CARDS CASCADE CONSTRAINTS'; EXCEPTION WHEN OTHERS THEN NULL; END;
/
BEGIN EXECUTE IMMEDIATE 'DROP TABLE DIM_CARDHOLDERS CASCADE CONSTRAINTS'; EXCEPTION WHEN OTHERS THEN NULL; END;
/
BEGIN EXECUTE IMMEDIATE 'DROP TABLE DIM_MERCHANTS CASCADE CONSTRAINTS'; EXCEPTION WHEN OTHERS THEN NULL; END;
/
BEGIN EXECUTE IMMEDIATE 'DROP TABLE DIM_CHANNELS CASCADE CONSTRAINTS'; EXCEPTION WHEN OTHERS THEN NULL; END;
/
BEGIN EXECUTE IMMEDIATE 'DROP TABLE DIM_DATE CASCADE CONSTRAINTS'; EXCEPTION WHEN OTHERS THEN NULL; END;
/

-- ----------------------------------------------------------------------------
-- 1. DIM_CARDHOLDERS
-- ----------------------------------------------------------------------------
CREATE TABLE DIM_CARDHOLDERS (
    cardholder_id      VARCHAR2(20)  NOT NULL,
    customer_segment   VARCHAR2(30)  NOT NULL,
    age_group          VARCHAR2(10)  NOT NULL,
    gender             VARCHAR2(10)  NOT NULL,
    home_region        VARCHAR2(20)  NOT NULL,
    home_city          VARCHAR2(40)  NOT NULL,
    credit_score_band  VARCHAR2(20)  NOT NULL,
    credit_limit       NUMBER(12, 2) NOT NULL,
    account_open_date  DATE          NOT NULL,
    kyc_verified_flag  NUMBER(1)     NOT NULL,
    CONSTRAINT pk_dim_cardholders PRIMARY KEY (cardholder_id),
    CONSTRAINT chk_ch_limit CHECK (credit_limit > 0),
    CONSTRAINT chk_ch_kyc   CHECK (kyc_verified_flag IN (0, 1))
);

-- ----------------------------------------------------------------------------
-- 2. DIM_CARDS
-- ----------------------------------------------------------------------------
CREATE TABLE DIM_CARDS (
    card_id        VARCHAR2(20) NOT NULL,
    cardholder_id  VARCHAR2(20) NOT NULL,
    card_network   VARCHAR2(20) NOT NULL,
    card_tier      VARCHAR2(20) NOT NULL,
    card_type      VARCHAR2(15) NOT NULL,
    issue_date     DATE         NOT NULL,
    expiry_date    DATE         NOT NULL,
    card_status    VARCHAR2(15) NOT NULL,
    CONSTRAINT pk_dim_cards PRIMARY KEY (card_id),
    CONSTRAINT fk_cards_holder FOREIGN KEY (cardholder_id)
        REFERENCES DIM_CARDHOLDERS (cardholder_id),
    CONSTRAINT chk_cards_dates CHECK (expiry_date >= issue_date),
    CONSTRAINT chk_cards_status CHECK (card_status IN ('Active', 'Blocked', 'Expired', 'Closed'))
);

-- ----------------------------------------------------------------------------
-- 3. DIM_MERCHANTS
-- ----------------------------------------------------------------------------
CREATE TABLE DIM_MERCHANTS (
    merchant_id         VARCHAR2(20) NOT NULL,
    merchant_name       VARCHAR2(80) NOT NULL,
    merchant_category   VARCHAR2(40) NOT NULL,
    mcc_code            VARCHAR2(4)  NOT NULL,
    merchant_region     VARCHAR2(20) NOT NULL,
    merchant_country    VARCHAR2(30) NOT NULL,
    merchant_risk_tier  VARCHAR2(10) NOT NULL,
    is_online_merchant  NUMBER(1)    NOT NULL,
    CONSTRAINT pk_dim_merchants PRIMARY KEY (merchant_id),
    CONSTRAINT chk_merch_risk   CHECK (merchant_risk_tier IN ('Low', 'Medium', 'High')),
    CONSTRAINT chk_merch_online CHECK (is_online_merchant IN (0, 1))
);

-- ----------------------------------------------------------------------------
-- 4. DIM_CHANNELS
-- ----------------------------------------------------------------------------
CREATE TABLE DIM_CHANNELS (
    channel_id       VARCHAR2(10) NOT NULL,
    channel_name     VARCHAR2(30) NOT NULL,
    entry_mode       VARCHAR2(25) NOT NULL,
    is_card_present  NUMBER(1)    NOT NULL,
    auth_method      VARCHAR2(20) NOT NULL,
    CONSTRAINT pk_dim_channels PRIMARY KEY (channel_id),
    CONSTRAINT chk_chan_cp CHECK (is_card_present IN (0, 1))
);

-- ----------------------------------------------------------------------------
-- 5. DIM_DATE (Role-Playing Date Dimension)
-- ----------------------------------------------------------------------------
CREATE TABLE DIM_DATE (
    date_key     NUMBER(8)    NOT NULL,
    full_date    DATE         NOT NULL,
    year         NUMBER(4)    NOT NULL,
    quarter      VARCHAR2(6)  NOT NULL,
    month_num    NUMBER(2)    NOT NULL,
    month_name   VARCHAR2(15) NOT NULL,
    year_month   VARCHAR2(7)  NOT NULL,
    day_of_week  VARCHAR2(10) NOT NULL,
    is_weekend   NUMBER(1)    NOT NULL,
    CONSTRAINT pk_dim_date PRIMARY KEY (date_key),
    CONSTRAINT uq_dim_date_full UNIQUE (full_date),
    CONSTRAINT chk_date_month   CHECK (month_num BETWEEN 1 AND 12),
    CONSTRAINT chk_date_weekend CHECK (is_weekend IN (0, 1))
);

-- ----------------------------------------------------------------------------
-- 6. FACT_TRANSACTIONS (Main Fact Table)
-- ----------------------------------------------------------------------------
CREATE TABLE FACT_TRANSACTIONS (
    transaction_id         VARCHAR2(20)  NOT NULL,
    card_id                VARCHAR2(20)  NOT NULL,
    cardholder_id          VARCHAR2(20)  NOT NULL,
    merchant_id            VARCHAR2(20)  NOT NULL,
    channel_id             VARCHAR2(10)  NOT NULL,
    transaction_timestamp  TIMESTAMP(0)  NOT NULL,
    transaction_date       DATE          NOT NULL,
    amount                 NUMBER(12, 2) NOT NULL,
    currency               VARCHAR2(5)   NOT NULL,
    is_international       NUMBER(1)     NOT NULL,
    distance_from_home_km  NUMBER(10, 1),
    transaction_status     VARCHAR2(20)  NOT NULL,
    is_fraud               NUMBER(1)     NOT NULL,
    fraud_type             VARCHAR2(30)  NOT NULL,
    dispute_amount         NUMBER(12, 2),
    settlement_date        DATE,
    CONSTRAINT pk_fact_transactions PRIMARY KEY (transaction_id),
    CONSTRAINT fk_txn_card       FOREIGN KEY (card_id)       REFERENCES DIM_CARDS (card_id),
    CONSTRAINT fk_txn_holder     FOREIGN KEY (cardholder_id) REFERENCES DIM_CARDHOLDERS (cardholder_id),
    CONSTRAINT fk_txn_merchant   FOREIGN KEY (merchant_id)   REFERENCES DIM_MERCHANTS (merchant_id),
    CONSTRAINT fk_txn_channel    FOREIGN KEY (channel_id)    REFERENCES DIM_CHANNELS (channel_id),
    CONSTRAINT fk_txn_date       FOREIGN KEY (transaction_date) REFERENCES DIM_DATE (full_date),
    CONSTRAINT fk_txn_settle_dt  FOREIGN KEY (settlement_date)  REFERENCES DIM_DATE (full_date),
    CONSTRAINT chk_txn_amt       CHECK (amount > 0 AND amount <= 100000),
    CONSTRAINT chk_txn_intl      CHECK (is_international IN (0, 1)),
    CONSTRAINT chk_txn_fraud     CHECK (is_fraud IN (0, 1)),
    CONSTRAINT chk_txn_status    CHECK (transaction_status IN ('Approved', 'Declined', 'Pending', 'Reversed')),
    CONSTRAINT chk_txn_settle    CHECK (settlement_date IS NULL OR settlement_date >= transaction_date)
);

-- ----------------------------------------------------------------------------
-- 7. FACT_FRAUD_ALERTS (Secondary Event Fact Table)
-- ----------------------------------------------------------------------------
CREATE TABLE FACT_FRAUD_ALERTS (
    alert_id               VARCHAR2(20)  NOT NULL,
    transaction_id         VARCHAR2(20)  NOT NULL,
    alert_timestamp        TIMESTAMP(0)  NOT NULL,
    rule_triggered         VARCHAR2(40)  NOT NULL,
    risk_score             NUMBER(5, 2),
    alert_status           VARCHAR2(25)  NOT NULL,
    analyst_decision_date  DATE,
    recovery_amount        NUMBER(12, 2),
    CONSTRAINT pk_fact_fraud_alerts PRIMARY KEY (alert_id),
    CONSTRAINT fk_alert_txn FOREIGN KEY (transaction_id)
        REFERENCES FACT_TRANSACTIONS (transaction_id),
    CONSTRAINT chk_alert_score  CHECK (risk_score IS NULL OR (risk_score BETWEEN 0 AND 100)),
    CONSTRAINT chk_alert_status CHECK (alert_status IN ('Confirmed_Fraud', 'False_Positive', 'Under_Investigation', 'Escalated')),
    CONSTRAINT chk_alert_recov  CHECK (recovery_amount IS NULL OR recovery_amount >= 0)
);

-- ----------------------------------------------------------------------------
-- Analytical Indexes for Join & Velocity Window Performance
-- ----------------------------------------------------------------------------
CREATE INDEX idx_txn_card_ts       ON FACT_TRANSACTIONS (card_id, transaction_timestamp);
CREATE INDEX idx_txn_date          ON FACT_TRANSACTIONS (transaction_date);
CREATE INDEX idx_txn_merchant      ON FACT_TRANSACTIONS (merchant_id);
CREATE INDEX idx_txn_channel       ON FACT_TRANSACTIONS (channel_id);
CREATE INDEX idx_txn_fraud_flag    ON FACT_TRANSACTIONS (is_fraud);
CREATE INDEX idx_alert_txn         ON FACT_FRAUD_ALERTS (transaction_id);
CREATE INDEX idx_alert_status      ON FACT_FRAUD_ALERTS (alert_status);
