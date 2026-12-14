# Public Dataset Evaluation & Data Source Decision (Section 3a & 3b)

## 1. Public Datasets Evaluated

| Attribute | Dataset 1: ULB / Worldline Credit Card Fraud Detection | Dataset 2: Sparkov Credit Card Transactions Fraud Detection | Dataset 3: PaySim Synthetic Financial Datasets |
|---|---|---|---|
| **Dataset Name** | Credit Card Fraud Detection (`mlg-ulb/creditcardfraud`) | Credit Card Transactions Fraud Detection (`kartik2112/fraud-detection`) | Synthetic Financial Datasets For Fraud Detection (`ealaxi/paysim1`) |
| **Source** | Kaggle / ULB Machine Learning Group & Worldline | Kaggle (generated via Brandon Harris's Sparkov simulator) | Kaggle / PaySim Research Group |
| **Direct Link** | https://www.kaggle.com/datasets/mlg-ulb/creditcardfraud *(requires Kaggle login/API to download)* | https://www.kaggle.com/datasets/kartik2112/fraud-detection *(requires Kaggle login/API to download)* | https://www.kaggle.com/datasets/ealaxi/paysim1 *(requires Kaggle login/API to download)* |
| **License** | Open Database License (ODbL) | CC0: Public Domain | CC BY-SA 4.0 |
| **Record Count** | **284,807** rows (492 frauds; 0.172%) | Not verified (split into `fraudTrain.csv` and `fraudTest.csv`; not downloaded) | Not verified (not downloaded) |
| **Available Columns** | `Time`, `V1`–`V28` (PCA-transformed), `Amount`, `Class` | `trans_date_trans_time`, `cc_num`, `merchant`, `category`, `amt`, `first`, `last`, `gender`, `street`, `city`, `state`, `zip`, `lat`, `long`, `city_pop`, `job`, `dob`, `trans_num`, `unix_time`, `merch_lat`, `merch_long`, `is_fraud` | `step` (1–744 hrs = 30 days), `type`, `amount`, `nameOrig`, `oldbalanceOrg`, `newbalanceOrig`, `nameDest`, `oldbalanceDest`, `newbalanceDest`, `isFraud`, `isFlaggedFraud` |
| **Suitability Assessment** | **Low for BI/SQL star schema:** PCA features (`V1`–`V28`) hide merchant, channel, geography, and cardholder attributes; spans only 2 days. | **Moderate:** Rich flat transaction schema, but lacks normalized `DIM_CARDS`, `DIM_CHANNELS`, `FACT_FRAUD_ALERTS`, credit limits, and controlled data-quality defects. | **Low for Credit Cards:** Models mobile-money transfers over 30 days rather than 24+ months of credit card merchant/channel/cardholder patterns. |

*Note: Per project rules, Kaggle datasets were inspected via web verification rather than downloaded because Kaggle downloads require API credentials and none of the three public files provides a normalized multi-table relational schema with injected data-quality issues.*

---

## 2. Final Data Source Decision
Per **Section 3b**, a **synthetic multi-table relational dataset** (`scripts/generate_data.py`, fixed `SEED = 42`) is selected because:
1. It produces **6 interconnected raw CSV tables** (`dim_cardholders`, `dim_cards`, `dim_merchants`, `dim_channels`, `fact_transactions`, `fact_fraud_alerts`) plus `dim_date` for true star-schema SQL and Power BI modeling.
2. It spans **24 full months (`2024-01-01` to `2025-12-31`)** with engineered seasonality, midnight edge cases, and card velocity bursts.
3. It injects **10 controlled data-quality defect categories** recorded in `reports/injected_issues_manifest.csv` so cleaning accuracy is 100% verifiable.
4. It eliminates all PII/privacy risks and guarantees deterministic reproducibility.
