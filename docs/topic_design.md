# Topic Design: Credit Card Transaction and Fraud Pattern Analysis

**Domain:** Banking and Finance (Retail Credit Card Risk & Fraud Analytics)  
**Project Slug:** `Credit-Card-Transaction-and-Fraud-Pattern-Analysis`  
**Topic Reference:** Problem No. 7 — *Credit Card Transaction and Fraud Pattern Analysis* (from project specification sheet; Appendix A aligned with Row 8 Banking and Finance requirements)

---

## 1. Organizational Context
**ApexPay Card Services** is a fictional mid-sized retail credit card issuer operating across six geographic regions (`Northeast`, `Southeast`, `Midwest`, `Southwest`, `West`, and `Cross-Border`) with a portfolio of consumer and small-business credit cards across Visa, Mastercard, and American Express networks. The Risk & Fraud Operations team monitors card authorizations in near-real time to balance **fraud loss containment** against **customer friction (false-positive declines)**.

---

## 2. Primary Entity and Fact Grain
- **Primary Entity:** Credit Card Transaction (`transaction_id`).
- **Main Fact Grain (`FACT_TRANSACTIONS`):** Exactly **one row per credit card authorization/transaction attempt**, capturing the card, cardholder, merchant, payment channel, timestamp, monetary amount, status, and ground-truth fraud label.
- **Secondary Fact Grain (`FACT_FRAUD_ALERTS`):** Exactly **one row per triggered fraud alert case**, linking 0..1 to flagged transactions in `FACT_TRANSACTIONS` to track rule triggers, risk scores, analyst dispositions, and recovered funds.

---

## 3. Outcomes to Analyze
1. **Primary Outcome (`is_fraud`):** Binary indicator (`1` = confirmed fraudulent transaction, `0` = legitimate transaction), modeled with realistic class imbalance (~2.4% fraud rate).
2. **Rule-Engine Flag Outcome (`any_rule_flagged` & individual rule flags):** Binary alerts computed in Python/SQL so flagged transactions can be benchmarked against labelled fraud using Precision, Recall, and F1-Score.
3. **Operational & Financial Outcomes:** `transaction_status` (`Approved`, `Declined`, `Pending`, `Reversed`), `dispute_amount` (legitimately NULL when not disputed/pending), and `recovery_amount` on confirmed fraud cases.

---

## 4. Interconnected Relational Tables (Star Schema + Secondary Event Table)
All seven tables share consistent keys across CSV, Python, Oracle SQL, Power BI, and Streamlit:

| Table Name | Role | Primary Key | Foreign Keys & Relationships | Approximate Rows |
|---|---|---|---|---|
| `DIM_CARDHOLDERS` | Dimension | `cardholder_id` | Referenced by `DIM_CARDS`, `FACT_TRANSACTIONS` | ~2,500 |
| `DIM_CARDS` | Dimension | `card_id` | `cardholder_id` -> `DIM_CARDHOLDERS` (N:1) | ~3,200 |
| `DIM_MERCHANTS` | Dimension | `merchant_id` | Referenced by `FACT_TRANSACTIONS` | ~450 |
| `DIM_CHANNELS` | Dimension | `channel_id` | Referenced by `FACT_TRANSACTIONS` | 7 |
| `DIM_DATE` | Dimension (Role-Playing) | `date_key` (YYYYMMDD) | Referenced by `transaction_date` & `settlement_date` | 731 (2024–2025) |
| `FACT_TRANSACTIONS` | Main Fact Table | `transaction_id` | `card_id`, `cardholder_id`, `merchant_id`, `channel_id`, `transaction_date` | ~20,000 |
| `FACT_FRAUD_ALERTS` | Secondary Event Fact | `alert_id` | `transaction_id` -> `FACT_TRANSACTIONS` | ~1,400 |

---

## 5. Slicing Dimensions
- **Time:** `transaction_timestamp`, `transaction_date` (Year, Quarter, Month, Day of Week, Hour of Day, Midnight Window `00:00–04:59`, Weekend vs. Weekday).
- **Category:** `merchant_category` (10 categories), `fraud_type` (5 fraud typologies), `card_network`, `card_tier`.
- **Geography & Channel:** `home_region`, `merchant_region`, `merchant_country`, `is_international`, `channel_name`, `entry_mode`, `is_card_present`.
- **Segment:** `customer_segment` (`Mass Market`, `Affluent`, `Premium`, `Student`, `Small Business`), `credit_score_band`, `merchant_risk_tier`, `amount_band`.
- **People (Fairness Auditing Only):** `age_group`, `gender` — strictly restricted to aggregate fairness/disparate-impact monitoring, never used to score or decide on individuals.

---

## 6. Realistic Fraud Drivers, Seasonality, and Noise
1. **Card-Not-Present (CNP) & Weak Auth:** `Online E-Commerce` and `MOTO Phone Order` (especially `CVV-Only`) exhibit ~3.5x higher fraud odds than `POS Chip & PIN`.
2. **Midnight Window (`00:00–04:59`):** Off-hour authorizations carry ~2.6x higher fraud risk, including midnight rollover edge cases (`23:55`–`00:05`).
3. **Cross-Border & Geographic Distance:** `is_international = 1` and `distance_from_home_km > 500` raise fraud odds ~3.0x.
4. **High-Risk Merchant Categories:** `Luxury & Jewelry`, `Gaming & Digital Goods`, `Electronics & Gadgets`, and `Travel & Airlines` have elevated base fraud rates compared to `Grocery` and `Utilities & Telecom`.
5. **Transaction Velocity Bursts:** Multiple authorizations on the same card within 10–30 minutes strongly signal `Velocity Burst` attacks.
6. **Credit Limit Utilization Ratio:** Transactions with `amount / credit_limit > 0.25` or exceeding 3x normal ticket size signal `High-Value Outlier` fraud.
7. **Seasonality & Random Noise:** Transaction volume and fraud attempts peak in **Q4 Holiday Shopping (Nov–Dec)** and **Summer Travel (Jun–Jul)**, with weekend uplift and stochastic logistic noise so no single rule is 100% deterministic.

---

## 7. Core KPIs (Formula, Numerator, Denominator, Period)

| # | KPI Name | Formula | Numerator | Denominator | Period |
|---|---|---|---|---|---|
| 1 | Total Transaction Volume | `COUNT(transaction_id)` | Cleaned transactions | N/A (count) | 24M / Monthly |
| 2 | Total Transaction Value ($) | `SUM(amount)` | Sum of cleaned `amount` | N/A (sum) | 24M / Monthly |
| 3 | Confirmed Fraud Count | `SUM(is_fraud)` | Transactions with `is_fraud = 1` | N/A (count) | 24M / Monthly |
| 4 | Fraud Rate (%) | `(Confirmed Fraud / Total Txns) * 100` | `SUM(is_fraud)` | `COUNT(transaction_id)` | Monthly / Segment |
| 5 | Fraud Value Exposure ($) | `SUM(amount WHERE is_fraud = 1)` | Fraudulent `amount` sum | N/A (sum) | 24M / Monthly |
| 6 | Fraud Value Rate (%) | `(Fraud Value / Total Value) * 100` | Fraudulent `amount` sum | Total `amount` sum | Monthly / Segment |
| 7 | Average & Median Ticket ($) | `AVG(amount)`, `MEDIAN(amount)` | Sum of `amount` / ordered middle | `COUNT(transaction_id)` | Overall / Fraud vs Legit |
| 8 | Rule Flag Rate (%) | `(Flagged Txns / Total Txns) * 100` | `COUNT(any_rule_flagged = 1)` | `COUNT(transaction_id)` | 24M / Monthly |
| 9 | Fraud Detection Recall (%) | `(TP / Actual Fraud) * 100` | `COUNT(flagged=1 AND is_fraud=1)` | `COUNT(is_fraud = 1)` | Overall / Per Rule |
| 10 | Fraud Detection Precision (%) | `(TP / Flagged Txns) * 100` | `COUNT(flagged=1 AND is_fraud=1)` | `COUNT(any_rule_flagged = 1)` | Overall / Per Rule |
| 11 | Net Recovery Rate (%) | `(Recovered / Disputed) * 100` | `SUM(recovery_amount)` (settled fraud) | `SUM(dispute_amount)` (`is_fraud = 1`) | Overall / Alert Status |
| 12 | MoM Fraud Volume Growth (%) | `((Curr - Prev) / Prev) * 100` | `Curr Month Fraud - Prev Month Fraud` | `Prev Month Fraud` (if > 0) | Monthly |

---

## 8. Topic-Specific Required Techniques (Specification Sheet Row 8)
- **Python Outlier & Rule-Based Fraud Flags:** Implement **4 distinct rules** (exceeding the minimum of 3):
  - `rule_high_amount_outlier`: `amount > 1200` OR `amount > 3 * cardholder_avg_amount` (Z-score / IQR outlier check).
  - `rule_velocity_burst`: `>= 2` transactions on the same `card_id` within 10 minutes, OR `>= 3` within 30 minutes.
  - `rule_midnight_cnp_crossborder`: Transaction hour in `00:00–04:59` AND (`is_card_present = 0` OR `is_international = 1`).
  - `rule_high_risk_utilization`: `merchant_risk_tier = 'High'` AND `amount / credit_limit >= 0.20`.
- **Flagged vs. Labelled Comparison:** Evaluate each rule and the composite `any_rule_flagged` engine against `is_fraud` using Confusion Matrix, Precision, Recall, F1-Score, and False Positive Rate.
- **SQL Window Functions for Velocity Checks:** Oracle SQL queries using `LAG()`, `COUNT() OVER (PARTITION BY card_id ORDER BY transaction_timestamp RANGE BETWEEN INTERVAL '30' MINUTE PRECEDING AND CURRENT ROW)`, `ROW_NUMBER()`, and `RANK()`, explicitly testing **midnight rollover edge cases** (`23:55` to `00:05`).
- **Stretch Machine Learning Baseline:** `scikit-learn` Logistic Regression and Random Forest with `class_weight='balanced'`, reporting Precision, Recall, F1, PR-AUC, and feature importances (strictly labeled as synthetic-data association analysis).

---

## 9. Data Source Decision
**Decision:** **Synthetic Multi-Table Relational Dataset** (generated via deterministic `scripts/generate_data.py` with `SEED = 42`).  
**Justification:** After evaluating three public datasets (ULB/Worldline Kaggle, Sparkov Kaggle, and PaySim Kaggle — documented in `docs/public_datasets_evaluation.md`), none provides a multi-table star schema with `DIM_CARDHOLDERS`, `DIM_CARDS`, `DIM_MERCHANTS`, `DIM_CHANNELS`, `FACT_FRAUD_ALERTS`, a 24-month horizon, and controlled data-quality defects required to rigorously test deduplication, referential integrity, and midnight velocity edge cases. Synthetic generation guarantees full reproducibility, zero PII exposure, and exact alignment across Python, Oracle SQL, Power BI, and Streamlit.

---

## 10. Ethics, Privacy, and Governance Notes
- **Zero Real PII or Card Data:** All cardholder IDs, card surrogate IDs, and merchant names are 100% synthetic.
- **Fairness Monitoring Only:** `gender` and `age_group` are included exclusively to verify that rule-based flags do not exhibit unintended disparate false-positive rates across demographic groups.
- **Decision Support Disclaimer:** Analytical outputs, fraud flags, and the optional ML baseline are strictly for educational/analytical evaluation of synthetic patterns and **must never** be used for automated credit, enforcement, or individual cardholder blocking decisions.
