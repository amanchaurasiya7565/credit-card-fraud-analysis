# Software Requirements Specification (SRS)

**Project:** Credit Card Transaction and Fraud Pattern Analysis (`Credit-Card-Transaction-and-Fraud-Pattern-Analysis`)  
**Version:** 1.0  
**Date:** December 2026

---

## 1. Introduction

### 1.1 Purpose
This Software Requirements Specification (SRS) defines the functional, non-functional, data, and acceptance requirements for an end-to-end credit card transaction and fraud pattern analytics system built for **ApexPay Card Services**.

### 1.2 Scope
The system covers deterministic synthetic data generation with controlled data-quality defects, automated Python data cleaning and audit logging, Oracle Database star-schema design and analytical SQL queries, Python KPI computation and rule-based fraud flagging, exploratory Jupyter Notebook documentation, Power BI dashboard specifications, and an interactive Streamlit web dashboard.

### 1.3 Objectives
- Standardize raw multi-table transaction data while preserving legitimately empty operational fields.
- Model transactions and fraud alerts in an Oracle-compatible star schema supporting velocity window analysis.
- Implement >= 3 rule-based fraud detectors and measure Precision, Recall, and F1-Score against labelled fraud.
- Provide dynamic self-service filtering and reproducible insights via Jupyter, Power BI, and Streamlit.

### 1.4 Intended Audience
- B.Tech Data Analytics Academic Evaluators / Faculty Reviewers
- Junior/Senior Fraud & Risk Data Analysts
- Risk Operations Managers & Business Stakeholders

---

## 2. Overall Description

### 2.1 User Roles
| Role | Responsibilities & Needs |
|---|---|
| **Data Analyst** | Runs generation, cleaning, SQL queries, Python rule evaluation, and Jupyter analysis; inspects data-quality logs and fraud driver correlations. |
| **Risk / Fraud Operations Manager (Domain Decision-Maker)** | Uses Power BI and Streamlit dashboards to monitor monthly fraud trends, high-risk merchant categories, channel risk, and rule precision/recall trade-offs. |
| **Academic / Technical Evaluator** | Audits reproducibility, SRS alignment, data-quality manifest reconciliation, Oracle SQL standards, KPI denominator correctness, and documentation completeness. |

### 2.2 System Environment
- **Language & Runtime:** Python 3.10+ (tested on Python 3.13)
- **Libraries:** `pandas`, `numpy`, `matplotlib`, `seaborn`, `plotly`, `streamlit`, `scikit-learn`, `jupyter`, `nbformat`, `nbconvert`
- **Database Target:** Oracle Database 19c / 21c SQL (`VARCHAR2`, `NUMBER`, `DATE`, `TIMESTAMP`, CTEs, analytic window functions)
- **BI & Web Layer:** Microsoft Power BI Desktop (DAX & CSV import) + Streamlit Web App

### 2.3 Assumptions, Dependencies, and Constraints
- **Assumptions:** Raw CSV files follow the schema defined in `docs/data_dictionary.csv`; foreign-currency amounts are pre-converted to USD in `amount` alongside original `currency`.
- **Dependencies:** Relative file paths from repository root; fixed random seed (`42`) for exact reproducibility.
- **Constraints:** Zero real PII or PCI-DSS cardholder data; protected attributes (`gender`, `age_group`) restricted to aggregate fairness checks only; analytical flags are not autonomous credit/blocking actions.

---

## 3. Functional Requirements

| ID | Requirement Description | Priority |
|---|---|---|
| **FR1** | **Data Ingestion & Generation:** Generate 6 interconnected raw CSV tables (`dim_cardholders`, `dim_cards`, `dim_merchants`, `dim_channels`, `fact_transactions`, `fact_fraud_alerts`) spanning 24+ months with a fixed seed and >= 8 injected defect types logged to `reports/injected_issues_manifest.csv`. | High |
| **FR2** | **Automated Data Cleaning:** Read all raw CSVs via `scripts/clean_data.py`, deduplicate records using a deterministic rule, standardize text/flags/dates, validate numeric ranges and foreign keys, retain legitimately NULL operational rows, and write cleaned CSVs to `data/clean/` plus `reports/data_quality_log.csv`. | High |
| **FR3** | **Database Storage (Oracle Star Schema):** Define `FACT_TRANSACTIONS`, `FACT_FRAUD_ALERTS`, `DIM_CARDHOLDERS`, `DIM_CARDS`, `DIM_MERCHANTS`, `DIM_CHANNELS`, and `DIM_DATE` in `sql/oracle_schema.sql` with PKs, FKs, CHECK constraints, and indexes. | High |
| **FR4** | **SQL Analytical Queries & Velocity Checks:** Provide `sql/oracle_load.sql`, `sql/oracle_views.sql`, and >= 10 queries in `sql/oracle_queries.sql` demonstrating joins, `CASE WHEN`, CTEs, `RANK()`, `ROW_NUMBER()`, `LAG()`, and sliding-window velocity checks across midnight boundaries. | High |
| **FR5** | **KPI Calculation:** Compute >= 10 KPIs with zero-division guards in `scripts/analyze_data.py` and persist results to `reports/kpis.json`. | High |
| **FR6** | **Rule-Based Fraud Flagging & Evaluation:** Implement >= 3 (4 implemented) rule-based fraud flags in Python, compare flagged vs. labelled `is_fraud`, and output Precision, Recall, F1-Score, and Confusion Matrix metrics. | High |
| **FR7** | **Static Visualizations:** Generate >= 6 publication-ready charts in `reports/charts/` from cleaned data only (trend, category distribution, segment rate, amount distribution by outcome, top/bottom N ranking, correlation/heatmap, plus rule precision-recall comparison). | High |
| **FR8** | **Reproducible Jupyter Notebook:** Execute `notebooks/Credit_Card_Transaction_and_Fraud_Pattern_Analysis_Analysis.ipynb` end-to-end with 16 structured sections and Markdown narratives preceding every code cell. | Medium |
| **FR9** | **Dashboard Filtering & Interactivity (Streamlit):** Provide `app/streamlit_app.py` with multi-section navigation, sidebar filters (date range + 5 dimensions), dynamic KPI cards, >= 4 Plotly charts, dynamic insights, CSV export, and empty-filter error handling. | High |
| **FR10** | **Power BI Specification & DAX:** Provide Power BI-ready exports, DAX measure definitions (`.dax`), star-schema model instructions, and 3-page layout documentation. | Medium |
| **FR11** | **Stretch ML Baseline:** Train a class-balanced `scikit-learn` baseline classifier reporting Precision, Recall, PR-AUC, and feature importances with explicit synthetic-data disclaimers. | Low |
| **FR12** | **Insights & Reporting:** Compile data-backed findings, recommendations, operational improvements, and limitations in `docs/insights.md` and `README.md`. | High |

---

## 4. Non-Functional Requirements

| ID | Category | Requirement | Measurement Method | Expected Standard |
|---|---|---|---|---|
| **NFR1** | **Performance** | Data generation, cleaning, and KPI analysis scripts must execute promptly on a standard laptop. | Wall-clock execution timing via CLI | Generation + cleaning + analysis < 60 seconds total |
| **NFR2** | **Reliability** | Cleaning and Streamlit apps must never crash on missing values, zero denominators, or empty filter selections. | Edge-case unit checks & empty-filter testing | 0 unhandled exceptions |
| **NFR3** | **Data Accuracy** | Cleaned KPI totals, fraud counts, and quality logs must reconcile exactly with manifest & raw inputs. | Automated cross-check of manifest vs. `data_quality_log.csv` | 100% reconciliation of injected defects |
| **NFR4** | **Maintainability** | Code must use modular functions, consistent snake_case column names across Python/SQL/BI, and inline comments. | Code review of `scripts/`, `sql/`, and `app/` | Zero duplicated business logic; PEP-8 style |
| **NFR5** | **Usability** | Dashboards and charts must feature clear titles, units (`$`, `%`), legends, and accessible color palettes. | Visual inspection of `reports/charts/` and Streamlit UI | 100% labeled axes and readable layouts |
| **NFR6** | **Reproducibility** | Re-running `generate_data.py` -> `clean_data.py` -> `analyze_data.py` must yield identical counts and KPIs. | Two consecutive clean runs diffed on `kpis.json` | Byte-for-byte / exact numeric match (`SEED = 42`) |
| **NFR7** | **Privacy & Ethics** | Dataset must contain zero real personal/card data; demographic fields used solely for fairness checks. | Schema & content audit | 0 real PII fields; explicit ethics disclaimers |

---

## 5. Data Requirements
- **Raw Tables (`data/raw/`):** `dim_cardholders.csv`, `dim_cards.csv`, `dim_merchants.csv`, `dim_channels.csv`, `fact_transactions.csv`, `fact_fraud_alerts.csv`.
- **Clean Tables (`data/clean/`):** All 6 cleaned tables plus `dim_date.csv` and `fact_transactions_enriched.csv` (Power BI / analytics view export with rule flags).
- **Schema Governance:** Complete field-level types, nullability, examples, and validation rules documented in `docs/data_dictionary.md` and `docs/data_dictionary.csv`.

---

## 6. Acceptance Criteria
1. All 6 raw CSVs generated with >= 10,000 main fact rows (target ~20,000) spanning >= 24 months and >= 8 injected issue types recorded in `reports/injected_issues_manifest.csv`.
2. `scripts/clean_data.py` executes cleanly, preserves legitimate NULLs (`settlement_date` on Declined/Pending, `dispute_amount` on legitimate txns, `analyst_decision_date` on `Under_Investigation`), and reconciles all defects in `reports/data_quality_log.csv`.
3. Oracle SQL scripts (`sql/oracle_schema.sql`, `sql/oracle_load.sql`, `sql/oracle_views.sql`, `sql/oracle_queries.sql`) include >= 10 documented queries covering window velocity checks and midnight edge cases.
4. `scripts/analyze_data.py` implements >= 3 (4) fraud rules, outputs Precision and Recall vs. `is_fraud`, generates `reports/kpis.json` (>= 10 KPIs), and saves >= 6 charts to `reports/charts/`.
5. Jupyter Notebook runs from top to bottom without errors and produces all outputs.
6. Streamlit app launches cleanly, handles empty filter selections gracefully, and dynamically recalculates KPIs, charts, and insights.
7. Power BI DAX measures, exports, and step-by-step `.pbix` build instructions are complete and verified.
