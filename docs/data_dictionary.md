# Data Dictionary

This data dictionary documents every table and column across the raw CSVs (`data/raw/`), cleaned CSVs (`data/clean/`), Oracle star schema (`sql/oracle_schema.sql`), Power BI model, and Streamlit dashboard. Machine-readable metadata is stored in [data_dictionary.csv](file:///c:/Users/amanc/Favorites/Downloads/CreditCardProject/Credit-Card-Transaction-and-Fraud-Pattern-Analysis/docs/data_dictionary.csv).

---

## 1. `dim_cardholders` (`DIM_CARDHOLDERS`)
| Column Name | Data Type | Nullable | Key | Description | Example Value | Validation Rule |
|---|---|---|---|---|---|---|
| `cardholder_id` | `VARCHAR2(20)` | No | PK | Unique synthetic cardholder ID | `CH_00001` | Unique, non-null, `CH_#####` |
| `customer_segment` | `VARCHAR2(30)` | No | — | Portfolio tier | `Mass Market` | `Mass Market`, `Affluent`, `Student`, `Small Business`, `Premium` |
| `age_group` | `VARCHAR2(10)` | No | — | Age bracket (fairness auditing only) | `26-35` | `18-25`, `26-35`, `36-45`, `46-60`, `60+` |
| `gender` | `VARCHAR2(10)` | No | — | Gender (fairness auditing only) | `F` | `F`, `M`, `Other` |
| `home_region` | `VARCHAR2(20)` | No | — | US home region | `Northeast` | 5 US regions |
| `home_city` | `VARCHAR2(40)` | No | — | US home city | `New York` | Non-empty string |
| `credit_score_band` | `VARCHAR2(20)` | Yes (raw) | — | Credit bureau band | `Prime` | Imputed to `Unknown` when missing |
| `credit_limit` | `NUMBER(12,2)` | No | — | Approved USD credit limit | `6500.00` | Must be `> 0` |
| `account_open_date` | `DATE` | No | — | Account open date | `2021-04-12` | Valid ISO `YYYY-MM-DD` |
| `kyc_verified_flag` | `NUMBER(1)` | No | — | KYC verified indicator | `1` | Standardized to `0` or `1` |

---

## 2. `dim_cards` (`DIM_CARDS`)
| Column Name | Data Type | Nullable | Key | Description | Example Value | Validation Rule |
|---|---|---|---|---|---|---|
| `card_id` | `VARCHAR2(20)` | No | PK | Unique surrogate card ID | `CRD_00001` | Unique, non-null |
| `cardholder_id` | `VARCHAR2(20)` | No | FK | Owner cardholder ID | `CH_00001` | Exists in `dim_cardholders` |
| `card_network` | `VARCHAR2(20)` | No | — | Payment network | `Visa` | `Visa`, `Mastercard`, `Amex` |
| `card_tier` | `VARCHAR2(20)` | No | — | Card product tier | `Gold` | `Classic`, `Gold`, `Platinum`, `Business` |
| `card_type` | `VARCHAR2(15)` | No | — | Physical vs. Virtual | `Physical` | `Physical`, `Virtual` |
| `issue_date` | `DATE` | No | — | Card issue date | `2022-03-10` | Valid ISO `YYYY-MM-DD` |
| `expiry_date` | `DATE` | No | — | Card expiry date | `2026-03-10` | Must be `>= issue_date` |
| `card_status` | `VARCHAR2(15)` | No | — | Operational card status | `Active` | `Active`, `Blocked`, `Expired`, `Closed` |

---

## 3. `dim_merchants` (`DIM_MERCHANTS`)
| Column Name | Data Type | Nullable | Key | Description | Example Value | Validation Rule |
|---|---|---|---|---|---|---|
| `merchant_id` | `VARCHAR2(20)` | No | PK | Unique merchant ID | `MER_0001` | Unique, non-null |
| `merchant_name` | `VARCHAR2(80)` | No | — | Synthetic merchant name | `FreshMart #001` | Non-empty string |
| `merchant_category` | `VARCHAR2(40)` | No | — | Standardized category | `Grocery` | One of 10 standard categories |
| `mcc_code` | `VARCHAR2(4)` | No | — | 4-digit MCC code | `5411` | 4-digit string |
| `merchant_region` | `VARCHAR2(20)` | No | — | Region or Cross-Border | `Northeast` | 5 US regions or `Cross-Border` |
| `merchant_country` | `VARCHAR2(30)` | No | — | Country | `USA` | Non-empty string |
| `merchant_risk_tier` | `VARCHAR2(10)` | No | — | Inherent risk tier | `Low` | `Low`, `Medium`, `High` |
| `is_online_merchant` | `NUMBER(1)` | No | — | Online merchant flag | `0` | Standardized to `0` or `1` |

---

## 4. `dim_channels` (`DIM_CHANNELS`)
| Column Name | Data Type | Nullable | Key | Description | Example Value | Validation Rule |
|---|---|---|---|---|---|---|
| `channel_id` | `VARCHAR2(10)` | No | PK | Unique channel ID | `CHN_01` | `CHN_01`..`CHN_07` |
| `channel_name` | `VARCHAR2(30)` | No | — | Channel label | `POS Chip & PIN` | Non-empty string |
| `entry_mode` | `VARCHAR2(25)` | No | — | Card entry mode | `Chip` | `Chip`, `Tap`, `Card-Not-Present`, `Tokenized` |
| `is_card_present` | `NUMBER(1)` | No | — | Card-present flag | `1` | `0` or `1` |
| `auth_method` | `VARCHAR2(20)` | No | — | Authentication protocol | `PIN` | Non-empty string |

---

## 5. `dim_date` (`DIM_DATE` — Generated for Star Schema & BI)
| Column Name | Data Type | Nullable | Key | Description | Example Value | Validation Rule |
|---|---|---|---|---|---|---|
| `date_key` | `NUMBER(8)` | No | PK | Integer `YYYYMMDD` key | `20240101` | Unique integer |
| `full_date` | `DATE` | No | — | Calendar date | `2024-01-01` | `2024-01-01`..`2025-12-31` |
| `year`, `quarter`, `month_num`, `month_name`, `year_month`, `day_of_week`, `is_weekend` | Standard | No | — | Calendar hierarchy attributes | `2024`, `2024-Q1`, `1`, `January`, `2024-01`, `Monday`, `0` | Valid calendar derivations |

---

## 6. `fact_transactions` (`FACT_TRANSACTIONS`)
| Column Name | Data Type | Nullable | Key | Description | Example Value | Validation Rule |
|---|---|---|---|---|---|---|
| `transaction_id` | `VARCHAR2(20)` | No | PK | Unique transaction ID | `TXN_000001` | Deduplicated PK |
| `card_id` | `VARCHAR2(20)` | No | FK | Payment card ID | `CRD_00001` | Exists in `dim_cards` |
| `cardholder_id` | `VARCHAR2(20)` | No | FK | Cardholder ID | `CH_00001` | Exists in `dim_cardholders` |
| `merchant_id` | `VARCHAR2(20)` | No | FK | Merchant ID | `MER_0001` | Exists in `dim_merchants` |
| `channel_id` | `VARCHAR2(10)` | No | FK | Channel ID | `CHN_01` | Exists in `dim_channels` |
| `transaction_timestamp` | `TIMESTAMP` | No | — | Exact timestamp | `2024-06-15 23:54:12` | Valid ISO timestamp |
| `transaction_date` | `DATE` | No | FK | Calendar date | `2024-06-15` | `2024-01-01`..`2025-12-31` |
| `amount` | `NUMBER(12,2)` | No | — | USD amount | `142.50` | `> 0` and `<= 100000` |
| `currency` | `VARCHAR2(5)` | No | — | Original currency | `USD` | `USD`, `EUR`, `GBP`, `CAD`, `SGD` |
| `is_international` | `NUMBER(1)` | No | — | Cross-border flag | `0` | `0` or `1` |
| `distance_from_home_km` | `NUMBER(10,1)` | Yes (raw) | — | Distance from home (km) | `14.2` | `>= 0` (imputed to category/region median if missing) |
| `transaction_status` | `VARCHAR2(20)` | No | — | Authorization status | `Approved` | `Approved`, `Declined`, `Pending`, `Reversed` |
| `is_fraud` | `NUMBER(1)` | No | — | Fraud ground truth | `0` | `0` or `1` |
| `fraud_type` | `VARCHAR2(30)` | No | — | Fraud typology | `None` | `None` if `is_fraud=0` |
| `dispute_amount` | `NUMBER(12,2)` | **Yes (legitimate)** | — | Disputed USD amount | `142.50` | **Must remain NULL** when `is_fraud=0` or `Pending` |
| `settlement_date` | `DATE` | **Yes (legitimate)** | FK | Clearing date | `2024-06-17` | **Must remain NULL** when `Declined`/`Pending`; `>= transaction_date` |

---

## 7. `fact_fraud_alerts` (`FACT_FRAUD_ALERTS`)
| Column Name | Data Type | Nullable | Key | Description | Example Value | Validation Rule |
|---|---|---|---|---|---|---|
| `alert_id` | `VARCHAR2(20)` | No | PK | Unique alert ID | `ALT_00001` | Deduplicated PK |
| `transaction_id` | `VARCHAR2(20)` | No | FK | Linked transaction | `TXN_000001` | Exists in `fact_transactions` |
| `alert_timestamp` | `TIMESTAMP` | No | — | Alert timestamp | `2024-06-15 23:59:12` | Valid ISO timestamp |
| `rule_triggered` | `VARCHAR2(40)` | No | — | Rule name | `Velocity_Burst` | Non-empty string |
| `risk_score` | `NUMBER(5,2)` | Yes (raw) | — | Alert score (0–100) | `84.0` | `0 <= risk_score <= 100` |
| `alert_status` | `VARCHAR2(25)` | No | — | Investigation status | `Confirmed_Fraud` | `Confirmed_Fraud`, `False_Positive`, `Under_Investigation`, `Escalated` |
| `analyst_decision_date` | `DATE` | **Yes (legitimate)** | — | Closure date | `2024-06-18` | **Must remain NULL** if `Under_Investigation` |
| `recovery_amount` | `NUMBER(12,2)` | **Yes (legitimate)** | — | Recovered USD | `95.40` | **Must remain NULL** if `False_Positive` or `Under_Investigation` |
