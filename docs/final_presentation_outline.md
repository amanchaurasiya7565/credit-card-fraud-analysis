# Final Presentation Deck Outline (10 Slides)
**Title:** Credit Card Transaction and Fraud Pattern Analysis — *ApexPay Card Services*  
**Presenter:** B.Tech 2nd-Year Data Analytics Project

---

## Slide 1: Title & Project Scope
- **Title:** Credit Card Transaction & Fraud Pattern Analysis
- **Subtitle:** End-to-End Risk Analytics Pipeline (Python, Oracle SQL, Power BI, Streamlit)
- **Context:** ApexPay Card Services (Synthetic 24-Month Portfolio, Jan 2024 – Dec 2025)

## Slide 2: Business Problem & Objectives
- **The Fraud vs. Friction Dilemma:** Fraud represents only **2.125%** of transactions (423 / 19,905) yet accounts for **19.075%** of dollar spend (**\$709,974.63**).
- **4 Objectives:** Automated data quality remediation, Oracle star-schema velocity checks, multi-rule precision/recall benchmarking, and interactive BI delivery.

## Slide 3: Star-Schema Architecture & Data Model
- **Visual:** Embed `docs/er_diagram.mmd` (rendered via draw.io).
- **7 Tables:** `FACT_TRANSACTIONS` (19,905 clean rows), `FACT_FRAUD_ALERTS` (1,069 clean rows), `DIM_CARDHOLDERS` (2,500), `DIM_CARDS` (3,200), `DIM_MERCHANTS` (450), `DIM_CHANNELS` (7), and role-playing `DIM_DATE` (731 days).

## Slide 4: Data Cleaning & Quality Audit
- **10 Injected Defect Types Caught:** 75 duplicates removed, 70 impossible amounts & 41 orphan FKs excluded, 616 format/category/flag/missing/date-order defects repaired.
- **Zero-Loss Integrity:** 20,883 legitimate operational NULLs (`Declined`/`Pending` settlement dates, non-fraud dispute amounts, open investigations) preserved cleanly.

## Slide 5: Portfolio KPIs & 24-Month Seasonality
- **KPIs:** 19,905 txns | \$3.72M total spend | 423 frauds (2.125%) | \$710K fraud exposure | 64.46% net dispute recovery.
- **Visual:** `reports/charts/01_monthly_volume_and_fraud_rate_trend.png` (showing Q4 Nov–Dec >1,030 txns/month and July 2024 peak of 29 frauds).

## Slide 6: Where Fraud Strikes — Categories & Channels
- **Category Extremes:** `Luxury & Jewelry` (**5.66%**) & `Gaming & Digital Goods` (**5.50%**) lead rates; `E-Commerce Retail` drives **25.25%** of total fraud dollars (\$179.3K).
- **Channel Gap:** CNP channels (`Online E-Commerce` 3.59%, `Recurring Auto-Pay` 3.57%) vs. `POS Chip & PIN` (0.83%).
- **Visuals:** `02_distribution_by_merchant_category.png` & `03_fraud_rate_by_channel_and_segment.png`.

## Slide 7: Key Fraud Drivers — Midnight, Cross-Border & Velocity
- **Midnight × Cross-Border:** **12.50%** fraud rate vs. **1.50%** daytime domestic (**8.3x** lift).
- **Velocity Bursts & Pareto:** Burst transactions show **17.24%** fraud rate; top 20% of compromised cards account for **70.14%** of losses.
- **Visual:** `06_driver_relationship_heatmap.png` + SQL `LAG()` / `RANGE BETWEEN INTERVAL '30' MINUTE` snippet.

## Slide 8: Rule-Based Engine & Stretch ML Benchmark
- **Combined 4-Rule Engine:** Flags 10.99% of volume -> **62.41% Recall**, **12.07% Precision**, **9.87% FPR**.
- **Rule Highlights:** `Rule 4: High-Risk Utilization` (25.40% Precision); `Rule 1: High-Amount Outlier` (49.17% Recall).
- **Stretch ML (Synthetic Only):** Random Forest PR-AUC **0.3224**, top features `amount` & `credit_utilization_ratio`.
- **Visuals:** `07_rule_precision_recall_comparison.png` & `08_ml_feature_importance_and_pr_curve.png`.

## Slide 9: Interactive BI Delivery (Power BI & Streamlit)
- **Power BI:** 3-page dashboard blueprint (`Executive Overview`, `Performance & Drivers`, `Segments & Details`) with 23 DAX measures and date/merchant drill-downs.
- **Streamlit App:** 4-section live web dashboard with 6 dynamic filters, real-time Plotly visuals, computed insights, and CSV export.

## Slide 10: Recommendations, Ethics & Conclusion
- **Action Plan:** Step-up 3DS-OTP for Midnight CNP/Intl, continuous epoch velocity windows, multi-rule triage, and fairness parity monitoring (FPR ~8.55%–10.95% across groups).
- **Ethics Disclaimer:** 100% synthetic data; analytical flags support human review and never automate individual credit/enforcement decisions.
