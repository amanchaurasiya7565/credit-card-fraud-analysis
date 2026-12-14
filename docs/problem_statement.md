# Problem Definition

## 1. Problem Statement
ApexPay Card Services processes thousands of monthly retail credit card authorizations across diverse channels, merchant categories, and geographies, where undetected fraudulent transactions—though a small minority (~2.4%) of volume—generate disproportionate financial loss and operational dispute costs. Conversely, overly aggressive static blocking rules create false-positive declines that frustrate legitimate cardholders and erode transaction revenue, especially during peak seasonal shopping periods and cross-border travel. This project builds an end-to-end, reproducible analytics pipeline—spanning data quality remediation, Oracle star-schema modeling, SQL velocity checks, Python rule-based detection, and interactive BI dashboards—to quantify fraud drivers and evaluate detection precision versus recall.

---

## 2. Measurable Project Objectives
1. **Data Quality & Referential Integrity:** Ingest 6 raw relational CSV tables (~20,000 main fact rows over 24 months: Jan 2024–Dec 2025), detect and resolve 100% of injected quality defects (duplicates, malformed dates, negative amounts, orphan foreign keys, inconsistent flags/categories), and reconcile every correction in `reports/data_quality_log.csv`.
2. **Star-Schema & SQL Velocity Engine:** Design and document a 7-table Oracle SQL star schema (`FACT_TRANSACTIONS`, `FACT_FRAUD_ALERTS`, and 5 dimensions including `DIM_DATE`) and implement at least 10 analytical queries using CTEs and window functions (`LAG`, `RANK`, `ROW_NUMBER`, time-range sliding windows) to detect card velocity bursts and midnight edge cases.
3. **Multi-Rule Fraud Detection & Benchmarking:** Implement 4 Python outlier and rule-based fraud flags, benchmark flagged counts against ground-truth `is_fraud` labels, and achieve measurable baseline Precision, Recall, and F1-Score alongside 10+ validated KPIs in `reports/kpis.json`.
4. **Interactive Decision-Support Delivery:** Deliver a reproducible 16-section Jupyter Notebook, Power BI dashboard blueprints with verified DAX measures, and a live multi-filter Streamlit web application where all KPIs, charts, and data-backed insights update dynamically.

---

## 3. Five Important Business Questions
1. **Volume & Trend Over Time:** How do total transaction volume, total dollar spend, confirmed fraud count, and fraud rate (%) evolve month-over-month across the 24-month window (2024–2025), and what seasonal peaks appear in Q4 and summer months?
2. **Rate & Segment Comparison:** How do fraud rate (%) and fraud value rate (%) differ across payment channels (`Online E-Commerce` vs. `POS Chip & PIN`), customer segments, and cardholder credit-score bands?
3. **Drivers & Relationships:** What is the combined impact of late-night hours (`00:00–04:59`), cross-border status (`is_international`), and high-velocity transaction bursts on confirmed fraud probability?
4. **Top & Bottom Performers (Risk Ranking):** Which merchant categories and individual merchants represent the top 10 highest-risk pockets by fraud rate and fraud dollar exposure versus the bottom 10 lowest-risk categories?
5. **Rule Effectiveness (Precision vs. Recall):** How well do individual and combined Python/SQL fraud rules (High-Amount Outlier, Velocity Burst, Midnight Cross-Border CNP, High-Risk Utilization) capture labelled fraud (`Recall`) without overwhelming analysts with false alarms (`Precision` and `False Positive Rate`)?

---

## 4. Project Scope and Limitations
### Scope
- Covers 24 full months (`2024-01-01` to `2025-12-31`) of synthetic credit card authorizations (~20,000 raw transactions), cardholders (~2,500), cards (~3,200), merchants (~450), channels (7), and fraud alert investigations (~1,400).
- Encompasses data generation with controlled defects, automated Pandas cleaning, Oracle SQL DDL/DML/views/queries, Python KPI and visualization generation, scikit-learn stretch modeling, Jupyter Notebook reporting, Power BI design artifacts, and a Streamlit dashboard.

### Limitations
- **Synthetic Data:** Findings reflect engineered causal drivers and noise rather than live proprietary bank behavior.
- **No Live Oracle Database Execution Locally:** Oracle SQL scripts are written and syntax-checked for Oracle Database 19c/21c compatibility, while runtime verification is executed via Python/Pandas (and Power BI setup instructions are provided if Power BI Desktop is unavailable).
- **Single-Currency Normalization:** Foreign-currency transactions store original `currency` codes while `amount` is normalized to USD for consistent aggregation.

---

## 5. Measurable KPIs and Exact Definitions
*(Every rate explicitly guards against division by zero via `NULLIF(denominator, 0)` in SQL and conditional checks in Python/DAX. Counts and rates are always reported separately.)*

1. **Total Transaction Volume (`total_transactions`):**  
   - **Formula:** `COUNT(transaction_id)`  
   - **Numerator / Denominator:** Count of valid cleaned transactions / N/A  
   - **Period:** Full 24 months and monthly
2. **Total Transaction Value (`total_amount_usd`):**  
   - **Formula:** `SUM(amount)`  
   - **Numerator / Denominator:** Sum of cleaned USD transaction amounts / N/A  
   - **Period:** Full 24 months and monthly
3. **Confirmed Fraud Count (`fraud_count`):**  
   - **Formula:** `SUM(CASE WHEN is_fraud = 1 THEN 1 ELSE 0 END)`  
   - **Numerator / Denominator:** Count of labelled fraud transactions / N/A  
   - **Period:** Full 24 months and monthly
4. **Fraud Rate (`fraud_rate_pct`):**  
   - **Formula:** `(Confirmed Fraud Count / NULLIF(Total Transaction Volume, 0)) * 100`  
   - **Numerator:** `SUM(is_fraud)` | **Denominator:** `COUNT(transaction_id)`  
   - **Period:** Monthly, quarterly, and by segment
5. **Fraud Value Exposure (`fraud_amount_usd`) & Fraud Loss Rate (`fraud_value_rate_pct`):**  
   - **Formula:** `(SUM(amount WHERE is_fraud = 1) / NULLIF(SUM(amount), 0)) * 100`  
   - **Numerator:** Sum of fraudulent USD amounts | **Denominator:** Sum of all USD amounts  
   - **Period:** Full 24 months and monthly
6. **Average & Median Transaction Amount (`avg_amount_usd`, `median_amount_usd`):**  
   - **Formula:** `AVG(amount)` and 50th percentile of `amount`  
   - **Numerator / Denominator:** `SUM(amount) / COUNT(transaction_id)` (for mean)  
   - **Period:** Overall and split by `is_fraud` (0 vs. 1)
7. **Rule-Based Flag Rate (`flag_rate_pct`):**  
   - **Formula:** `(COUNT(any_rule_flagged = 1) / NULLIF(Total Transaction Volume, 0)) * 100`  
   - **Numerator:** Transactions flagged by >= 1 rule | **Denominator:** Total cleaned transactions  
   - **Period:** Full 24 months
8. **Fraud Detection Recall (`recall_pct`):**  
   - **Formula:** `(True Positives / NULLIF(Confirmed Fraud Count, 0)) * 100`  
   - **Numerator:** `COUNT(any_rule_flagged = 1 AND is_fraud = 1)` | **Denominator:** `COUNT(is_fraud = 1)`  
   - **Period:** Overall and per rule
9. **Fraud Detection Precision (`precision_pct`):**  
   - **Formula:** `(True Positives / NULLIF(Total Flagged, 0)) * 100`  
   - **Numerator:** `COUNT(any_rule_flagged = 1 AND is_fraud = 1)` | **Denominator:** `COUNT(any_rule_flagged = 1)`  
   - **Period:** Overall and per rule
10. **False Positive Rate (`false_positive_rate_pct`):**  
    - **Formula:** `(False Positives / NULLIF(Legitimate Count, 0)) * 100`  
    - **Numerator:** `COUNT(any_rule_flagged = 1 AND is_fraud = 0)` | **Denominator:** `COUNT(is_fraud = 0)`  
    - **Period:** Overall and per rule
11. **Net Dispute Recovery Rate (`recovery_rate_pct`):**  
    - **Formula:** `(SUM(recovery_amount) / NULLIF(SUM(dispute_amount), 0)) * 100`  
    - **Numerator:** Sum of recovered funds on resolved alerts | **Denominator:** Sum of disputed amounts on settled fraud transactions  
    - **Period:** Full 24 months (excluding legitimately NULL `Pending`/`Under_Investigation` records)
12. **Month-over-Month (MoM) Fraud Rate / Volume Growth (`mom_change_pct`):**  
    - **Formula:** `((Current_Month - Prior_Month) / NULLIF(Prior_Month, 0)) * 100`  
    - **Numerator:** Monthly delta | **Denominator:** Prior month value  
    - **Period:** Monthly series (`2024-02` to `2025-12`)
