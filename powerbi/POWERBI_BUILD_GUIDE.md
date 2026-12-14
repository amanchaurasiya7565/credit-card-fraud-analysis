# Power BI Dashboard Build Guide

> **Honest Tooling Note:** Power BI Desktop is not installed/automatable in this headless execution environment, so no `.pbix` binary file is claimed as generated. Instead, all Power BI-ready clean CSV datasets (`data/clean/*.csv`), verified DAX measures (`powerbi/fraud_measures.dax`), star-schema relationship rules, and exact 3-page layout instructions are provided below so you can assemble and save `ApexPay_Fraud_Dashboard.pbix` in ~15 minutes.

---

## 1. Data Import & Star-Schema Model Setup
1. Open **Microsoft Power BI Desktop** -> **Get Data -> Text/CSV**.
2. Import these cleaned CSVs from `data/clean/`:
   - `fact_transactions_enriched.csv` *(Main Fact + Python Rule Flags)*
   - `fact_fraud_alerts.csv` *(Secondary Alert Fact)*
   - `dim_cardholders.csv`
   - `dim_cards.csv`
   - `dim_merchants.csv`
   - `dim_channels.csv`
   - `dim_date.csv` *(Mark as Date Table on `dim_date[full_date]`)*
3. Configure **Model View Relationships** (all `1 : *`, single-direction filtering from Dimension -> Fact):
   - `dim_date[full_date]` (1) -> `fact_transactions_enriched[transaction_date]` (*) *(Active)*
   - `dim_date[full_date]` (1) -> `fact_transactions_enriched[settlement_date]` (*) *(Inactive role-playing)*
   - `dim_cardholders[cardholder_id]` (1) -> `dim_cards[cardholder_id]` (*)
   - `dim_cards[card_id]` (1) -> `fact_transactions_enriched[card_id]` (*)
   - `dim_merchants[merchant_id]` (1) -> `fact_transactions_enriched[merchant_id]` (*)
   - `dim_channels[channel_id]` (1) -> `fact_transactions_enriched[channel_id]` (*)
   - `fact_transactions_enriched[transaction_id]` (1) -> `fact_fraud_alerts[transaction_id]` (0..1)
4. Create **Drill-Down Hierarchies**:
   - **Date Hierarchy (`dim_date`):** `year` -> `quarter` -> `year_month` -> `full_date`
   - **Merchant Hierarchy (`dim_merchants`):** `merchant_risk_tier` -> `merchant_category` -> `merchant_name`
5. Create a dedicated `_Measures` table (**Enter Data**) and copy every DAX formula from `powerbi/fraud_measures.dax`.

---

## 2. Theme & Global Slicers (Synced Across All 3 Pages)
- **Color Palette:** Primary Navy `#1F4E78`, Fraud Crimson `#C0392B`, Safe Teal `#16A085`, Slate Background `#F8FAFC`.
- **Top/Left Slicer Panel (Sync Slicers across Pages 1–3):**
  1. `dim_date[full_date]` (Between Date Slider)
  2. `dim_merchants[merchant_category]` (Dropdown)
  3. `dim_channels[channel_name]` (Dropdown)
  4. `dim_cardholders[customer_segment]` (Dropdown)
  5. `dim_merchants[merchant_region]` (Dropdown)
  6. `dim_cards[card_network]` (Dropdown)

---

## 3. Three-Page Dashboard Layout

### Page 1: Executive Overview
- **Top Row — 4 KPI Cards:** `[Total Transactions]`, `[Confirmed Fraud Count]`, `[Fraud Rate (%)]`, `[Fraud Value Exposure ($)]`.
- **Center Visual (Full/Wide):** **Line and Clustered Column Chart** — X-axis: `dim_date` Hierarchy (`year` > `quarter` > `year_month` drill-down); Column Y-axis: `[Total Transactions]`; Line Y-axis: `[Fraud Rate (%)]`.
- **Bottom Row — 3 Breakdown Charts:**
  1. **Stacked Bar Chart:** `[Fraud Value Exposure ($)]` & `[Confirmed Fraud Count]` by `dim_merchants[merchant_category]` (drill-down to `merchant_name`).
  2. **Horizontal Bar Chart:** `[Fraud Rate (%)]` by `dim_channels[channel_name]`.
  3. **Donut Chart:** Alert Disposition count by `fact_fraud_alerts[alert_status]`.

### Page 2: Performance and Drivers
- **Top KPI Strip:** `[Rule Flag Rate (%)]`, `[Rule Detection Precision (%)]`, `[Rule Detection Recall (%)]`, `[False Positive Rate (%)]`, `[MoM Fraud Growth (%)]`.
- **Visual 1 (Clustered Bar):** Primary `[Fraud Rate (%)]` and `[Average Transaction Amount ($)]` by `dim_cardholders[customer_segment]` and `credit_score_band`.
- **Visual 2 (Matrix / Table):** Top 10 & Bottom 10 `merchant_name` ranked by `[Fraud Rate (%)]` (with visual-level filter `[Total Transactions] >= 25`).
- **Visual 3 (Clustered Column):** Driver Comparison — `[Fraud Rate (%)]` split by `is_midnight_window` (`00:00–04:59` vs. Daytime) and `is_international` (`Cross-Border` vs. `Domestic`).
- **Visual 4 (Funnel / Bar):** Flagged vs. Labelled Fraud — comparing `rule_high_amount_outlier`, `rule_velocity_burst`, `rule_midnight_cnp_crossborder`, and `rule_high_risk_utilization`.

### Page 3: Segments and Details
- **Visual 1 (Filled Map / Bar):** `[Fraud Value Exposure ($)]` & `[Fraud Rate (%)]` by `dim_merchants[merchant_region]` / `merchant_country`.
- **Visual 2 (Clustered Column):** `[Total Transactions]` & `[Fraud Rate (%)]` by `dim_cards[card_tier]` and `card_type` (`Physical` vs. `Virtual`).
- **Visual 3 (Scatter Plot):** `txns_in_30m` vs. `amount` colored by `is_fraud` (highlighting velocity burst outliers).
- **Visual 4 (Detail Table):** `transaction_id`, `transaction_timestamp`, `card_id`, `merchant_name`, `merchant_category`, `channel_name`, `amount`, `is_fraud`, `any_rule_flagged`, `transaction_status`, `dispute_amount`.

---

## 4. Save & Validate
1. Click **File -> Save As -> `powerbi/ApexPay_Fraud_Dashboard.pbix`**.
2. Test every slicer and verify `[Total Transactions]` and `[Confirmed Fraud Count]` match `reports/kpis.json`.
