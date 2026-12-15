# Comprehensive Project Report: Credit Card Transaction and Fraud Pattern Analysis

**Organization Context:** ApexPay Card Services *(Fictional Retail Credit Card Issuer — 100% Synthetic Data)*  
**Domain:** Banking and Finance (Problem No. 7)  
**Academic Level:** B.Tech 2nd Year — Data Analytics Specialization  
**Analytical Horizon:** January 1, 2024 – December 31, 2025 (24 Complete Months, `SEED = 42`)

---

## 1. Project Links & Live Artifacts

| Deliverable | Link |
|---|---|
| **Live Deployed Dashboard (Vercel)** | https://credit-card-fraud-analysis-seven.vercel.app |
| **GitHub Repository** | https://github.com/amanchaurasiya7565/credit-card-fraud-analysis.git |
| **Project Demo Video** | https://drive.google.com/file/d/1gSBMNKwzSn-dqDMjK0aV_hecqWp4ZFip/view?usp=sharing |
| **Jupyter Notebook** | [Credit_Card_Transaction_and_Fraud_Pattern_Analysis_Analysis.ipynb](../notebooks/Credit_Card_Transaction_and_Fraud_Pattern_Analysis_Analysis.ipynb) |
| **Oracle SQL Scripts** | [sql/](../sql/) (`oracle_schema.sql`, `oracle_load.sql`, `oracle_views.sql`, `oracle_queries.sql`) |
| **Streamlit Web App (Local)** | [app/streamlit_app.py](../app/streamlit_app.py) |
| **Power BI Guide & DAX** | [powerbi/POWERBI_BUILD_GUIDE.md](../powerbi/POWERBI_BUILD_GUIDE.md) & [powerbi/fraud_measures.dax](../powerbi/fraud_measures.dax) |

---

## 2. Executive Summary & Problem Statement
ApexPay Card Services processes thousands of monthly retail credit card authorizations across diverse channels, merchant categories, and geographies, where undetected fraudulent transactions—though a small minority (**2.125%** of transaction volume)—generate disproportionate financial loss (**19.075%** of total dollar spend) and operational dispute costs. Conversely, overly aggressive static blocking rules create false-positive declines that frustrate legitimate cardholders and erode transaction revenue, especially during peak seasonal shopping periods and cross-border travel. This project builds an end-to-end, reproducible analytics pipeline—spanning data quality remediation, Oracle star-schema modeling, SQL velocity checks, Python rule-based detection, and interactive BI dashboards—to quantify fraud drivers and evaluate detection precision versus recall.

---

## 3. System Architecture & Technology Stack
- **Data Engineering & Analytics:** Python 3.13 (`pandas`, `numpy`, `scikit-learn`)
- **Static & Interactive Visualizations:** `matplotlib`, `seaborn`, `plotly`, Streamlit, Plotly.js (Vercel web frontend)
- **Database Modeling & Querying:** Oracle Database 19c/21c SQL (Kimball Star Schema, `LAG()`, `RANK()`, `ROW_NUMBER()`, `NTILE(5)`, CTEs, `RANGE BETWEEN INTERVAL '30' MINUTE` sliding windows)
- **Business Intelligence:** Power BI Desktop specification (3-page report + 23 DAX measures)
- **Cloud Hosting:** Vercel Static Edge Deployment (`vercel.json`, `public/`)

### Star Schema Summary (7 Interconnected Tables)
| Table Name | Role | Clean Row Count | Key Relationships |
|---|---|---|---|
| `DIM_CARDHOLDERS` | Dimension | 2,500 | PK: `cardholder_id` |
| `DIM_CARDS` | Dimension | 3,200 | PK: `card_id`, FK: `cardholder_id` |
| `DIM_MERCHANTS` | Dimension | 450 | PK: `merchant_id` |
| `DIM_CHANNELS` | Dimension | 7 | PK: `channel_id` |
| `DIM_DATE` | Role-Playing Dim | 731 | PK: `date_key` (`2024-01-01`–`2025-12-31`) |
| `FACT_TRANSACTIONS` | Main Fact | 19,905 | PK: `transaction_id`; FKs to all 5 dimensions |
| `FACT_FRAUD_ALERTS` | Secondary Event Fact | 1,069 | PK: `alert_id`, FK: `transaction_id` |

---

## 4. Data Generation & Data Cleaning Outputs
To rigorously test real-world ETL hygiene, 10 controlled data-quality defect categories were injected into `data/raw/` (`reports/injected_issues_manifest.csv`) and remediated by `scripts/clean_data.py` (`reports/data_quality_log.csv`, `reports/data_quality_summary.json`):

| Metric / Audit Item | Count | Resolution Applied |
|---|---|---|
| Raw `fact_transactions` rows | **20,060** | Ingested from `data/raw/fact_transactions.csv` |
| Clean `fact_transactions` rows | **19,905** | 155 invalid/duplicate/orphan records excluded with audit trail |
| Raw `fact_fraud_alerts` rows | **1,100** | Ingested from `data/raw/fact_fraud_alerts.csv` |
| Clean `fact_fraud_alerts` rows | **1,069** | 15 duplicate alerts + 16 orphan alerts excluded |
| Duplicates removed | **75** | 60 `transaction_id` + 15 `alert_id` (kept first occurrence) |
| Impossible numeric amounts excluded | **70** | 35 negative + 20 zero + 15 `>$100,000` spikes excluded |
| Orphan foreign keys excluded | **41** | 25 transactions (`MER_9999`/`CRD_99999`) + 16 alerts |
| Defects corrected & retained | **616** | Mixed dates (95), mixed flags (180), missing non-keys (165), category labels (56), invalid categories (50), invalid date order (50), negative limits (20) |
| Legitimate NULLs preserved | **20,883** | 1,252 `settlement_date` (`Declined`/`Pending`), 19,512 `dispute_amount` (non-fraud/`Pending`), 119 `analyst_decision_date` (`Under_Investigation`) |

---

## 5. Verified Analytical Outputs & KPIs (`reports/kpis.json`)

### 5.1 Core Portfolio KPIs
| KPI | Computed Output | Formula / Basis |
|---|---|---|
| **Total Clean Transactions** | **19,905** | `COUNT(transaction_id)` |
| **Total Transaction Spend** | **\$3,721,997.15** | `SUM(amount)` |
| **Confirmed Fraud Count** | **423** | `SUM(is_fraud)` |
| **Fraud Rate (%)** | **2.125%** | `423 / 19,905 * 100` |
| **Fraud Value Exposure** | **\$709,974.63** | `SUM(amount WHERE is_fraud = 1)` |
| **Fraud Value Rate (%)** | **19.075%** | `\$709,974.63 / \$3,721,997.15 * 100` |
| **Average Ticket (Overall / Fraud / Legit)** | **\$186.99 / \$1,678.43 / \$154.61** | Arithmetic mean (`AVG(amount)`) |
| **Median Ticket (Overall / Fraud / Legit)** | **\$73.54 / \$527.57 / \$72.27** | 50th percentile (`MEDIAN(amount)`) |
| **Top Volume & Loss Category** | **E-Commerce Retail** | 19.10% of txns; **25.25%** of fraud dollars (\$179,286.97) |
| **Peak Fraud Month** | **2024-07 (29 frauds)** | Monthly aggregation (3.082% fraud rate) |
| **Latest Month MoM Change (`2025-12`)** | **+1.45% txns / -25.00% fraud** | Compared to `2025-11` |
| **Net Dispute Recovery Rate (%)** | **64.46%** | `\$309,058.81` recovered / `\$479,478.77` confirmed disputes |

### 5.2 Fraud Breakdown by Key Dimensions
- **By Merchant Category (Top Risk Rates vs. Lowest):**
  - Highest rates: `Luxury & Jewelry` (**5.66%**, 31/548), `Gaming & Digital Goods` (**5.50%**, 47/855), `Travel & Airlines` (**4.65%**, 74/1,592), `Electronics & Gadgets` (**4.16%**, 79/1,897).
  - Lowest rates: `Fuel & Gas` (**0.61%**, 15/2,466), `Dining & Restaurants` (**0.81%**, 21/2,587), `Grocery` (**1.06%**, 28/2,639).
- **By Payment Channel:**
  - Card-Not-Present channels drive **75.89%** of fraud incidents (321/423): `Online E-Commerce` (**3.59%**, 246 frauds, \$433,541.81), `Recurring Auto-Pay` (**3.57%**, 52 frauds), `MOTO Phone Order` (**3.04%**, 23 frauds).
  - Card-Present channels remain low: `Mobile Wallet` (**1.24%**), `POS Contactless` (**0.90%**), `POS Chip & PIN` (**0.83%**), `ATM Cash Advance` (**0.72%**).
- **By Geography & Midnight Driver Interaction:**
  - `Cross-Border` transactions carry a **4.14%** fraud rate (147/3,553; \$262,739.76 loss) vs. **1.34%–1.88%** across domestic US regions.
  - Compounding risk: Daytime Domestic = **1.50%** (231/15,390); Daytime Cross-Border = **3.70%** (125/3,377); Domestic Midnight (`00:00–04:59`) = **4.68%** (45/962); **Midnight × Cross-Border = 12.50%** (22/176 — **8.3x** lift).
  - **28** midnight-rollover velocity transitions (`<=30m` across `00:00`) were captured.
- **Velocity Burst & Card Concentration (Pareto):**
  - Velocity-burst transactions (`txns_in_10m >= 2` or `txns_in_30m >= 3`) record a **17.24%** fraud rate (40/232) vs. **1.95%** (383/19,673) for normal transactions.
  - The **top 20% of compromised cards (78 of 386 cards)** account for **70.14%** of total fraud dollar losses.

### 5.3 Rule-Based Fraud Engine vs. Labelled Fraud
| Detection Rule / Engine | Flagged | True Positives | False Positives | Precision (%) | Recall (%) | F1-Score (%) | FPR (%) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Rule 1: High-Amount Outlier** | 1,362 | 208 | 1,154 | 15.27% | **49.17%** | 23.31% | 5.92% |
| **Rule 2: Velocity Burst** | 232 | 40 | 192 | 17.24% | 9.46% | 12.21% | **0.99%** |
| **Rule 3: Midnight CNP / Intl** | 628 | 56 | 572 | 8.92% | 13.24% | 10.66% | 2.94% |
| **Rule 4: High-Risk Utilization** | 374 | 95 | 279 | **25.40%** | 22.46% | **23.84%** | 1.43% |
| **Combined Multi-Rule Engine** | **2,187** | **264** | **1,923** | **12.07%** | **62.41%** | **20.23%** | **9.87%** |

### 5.4 Fairness Parity Audit & Stretch ML Baseline
- **Demographic Fairness Audit:** False-positive rates stayed tightly clustered across `gender` (`F`: 9.71%, `M`: 9.96%, `Other`: 10.95%) and `age_group` (8.55%–10.29%), showing no severe disparate friction.
- **Stretch ML Baseline (Synthetic Associations Only):**
  - *Logistic Regression (`class_weight='balanced'`):* Precision **8.37%**, Recall **66.98%**, ROC-AUC **0.8579**, PR-AUC **0.3283**.
  - *Random Forest (`class_weight='balanced_subsample'`):* Precision **22.44%**, Recall **43.40%**, F1 **29.58%**, ROC-AUC **0.8306**, PR-AUC **0.3224**; top predictors: `amount` (0.2299), `credit_utilization_ratio` (0.2208), `distance_from_home_km` (0.0688), `is_card_present` (0.0627).

---

## 6. Generated Visual Charts (`reports/charts/`)
1. `01_monthly_volume_and_fraud_rate_trend.png` — Dual-axis 24-month transaction volume and fraud rate seasonality.
2. `02_distribution_by_merchant_category.png` — Category volume vs. fraud rate footprint.
3. `03_fraud_rate_by_channel_and_segment.png` — Payment channel and customer segment fraud rates.
4. `04_amount_distribution_by_outcome.png` — Log-scale spend density and boxplot split by fraud label.
5. `05_top_bottom_merchants_ranking.png` — Top 10 highest-risk vs. bottom 10 lowest-risk merchants (`>=25` txns).
6. `06_driver_relationship_heatmap.png` — Hour window × geography/channel fraud heatmap and correlation matrix.
7. `07_rule_precision_recall_comparison.png` — Flagged vs. labelled Precision, Recall, and F1 comparison.
8. `08_ml_feature_importance_and_pr_curve.png` — Imbalanced Precision-Recall curve and Random Forest feature importances.

---

## 7. Recommendations, Limitations & Ethics
- **Recommendations:** Enforce step-up 3DS-OTP/biometric verification on `Midnight CNP/Intl` alerts rather than hard declines; run continuous UTC sliding-window velocity checks across midnight boundaries; triage `rule_trigger_count >= 2` alerts first; tighten high-risk MCC credit-utilization limits during Q4/Summer peaks; and enable rapid virtual-card lock on repeat-target cards.
- **Limitations:** Synthetic relationships (`SEED = 42`), static dollar thresholds, and offline Oracle SQL syntax validation (no local Oracle instance).
- **Ethics & Privacy:** 100% synthetic data with zero real PII or card numbers; demographic fields are strictly for aggregate fairness auditing and never for individual scoring or automated enforcement decisions.
