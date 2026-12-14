# Star Schema & Relational Database Design

## 1. Architecture Overview
The analytical warehouse follows a **Kimball Star Schema** implemented in Oracle Database SQL ([oracle_schema.sql](file:///c:/Users/amanc/Favorites/Downloads/CreditCardProject/Credit-Card-Transaction-and-Fraud-Pattern-Analysis/sql/oracle_schema.sql)) with two fact tables at complementary grains and five conformed dimension tables. The ER/Star relationship diagram is defined in [er_diagram.mmd](file:///c:/Users/amanc/Favorites/Downloads/CreditCardProject/Credit-Card-Transaction-and-Fraud-Pattern-Analysis/docs/er_diagram.mmd).

---

## 2. Fact Tables and Grain
1. **`FACT_TRANSACTIONS` (Main Fact Table):**
   - **Grain:** One row per credit card authorization event (`transaction_id`).
   - **Measures:** `amount` (USD), `distance_from_home_km`, `is_fraud` (0/1 additive fraud counter), `dispute_amount` (nullable for non-fraud/pending).
   - **Foreign Keys:** `card_id`, `cardholder_id`, `merchant_id`, `channel_id`, `transaction_date`, and `settlement_date` (nullable).
2. **`FACT_FRAUD_ALERTS` (Secondary Event Fact Table):**
   - **Grain:** One row per triggered fraud investigation alert (`alert_id`).
   - **Measures:** `risk_score` (0–100), `recovery_amount` (nullable until resolved as confirmed fraud).
   - **Foreign Keys:** `transaction_id` referencing `FACT_TRANSACTIONS`.

---

## 3. Dimension Tables & Role-Playing Date Design
| Dimension | Key | Attributes & Purpose |
|---|---|---|
| `DIM_CARDHOLDERS` | `cardholder_id` | Portfolio segment, credit score band, credit limit, home region/city, KYC flag, plus demographic attributes (`age_group`, `gender`) strictly for fairness monitoring. |
| `DIM_CARDS` | `card_id` | Card network (`Visa`, `Mastercard`, `Amex`, `Unknown`), tier (`Classic`–`Business`), `Physical`/`Virtual`, `card_status`, and FK to `DIM_CARDHOLDERS`. |
| `DIM_MERCHANTS` | `merchant_id` | Merchant name, 10 standardized categories, 4-digit `mcc_code`, domestic/cross-border geography, `merchant_risk_tier`, `is_online_merchant`. |
| `DIM_CHANNELS` | `channel_id` | 7 payment channels, `entry_mode`, `is_card_present` (CP vs. CNP), and `auth_method`. |
| `DIM_DATE` | `date_key` (`YYYYMMDD`) / `full_date` | Calendar hierarchy (`year`, `quarter`, `month_num`, `month_name`, `year_month`, `day_of_week`, `is_weekend`). Used as a **role-playing dimension** joined on `FACT_TRANSACTIONS.transaction_date` (primary active relationship) and `FACT_TRANSACTIONS.settlement_date` (inactive/secondary role). |

---

## 4. Fact-to-Dimension Relationships
- `DIM_CARDHOLDERS (1) ---> (N) DIM_CARDS` via `cardholder_id`
- `DIM_CARDHOLDERS (1) ---> (N) FACT_TRANSACTIONS` via `cardholder_id`
- `DIM_CARDS (1) ---> (N) FACT_TRANSACTIONS` via `card_id`
- `DIM_MERCHANTS (1) ---> (N) FACT_TRANSACTIONS` via `merchant_id`
- `DIM_CHANNELS (1) ---> (N) FACT_TRANSACTIONS` via `channel_id`
- `DIM_DATE (1) ---> (N) FACT_TRANSACTIONS` via `full_date = transaction_date` (active) and `full_date = settlement_date` (role-playing)
- `FACT_TRANSACTIONS (1) ---> (0..1) FACT_FRAUD_ALERTS` via `transaction_id`

---

## 5. Creating the Diagram in draw.io (diagrams.net)
1. Open [app.diagrams.net](https://app.diagrams.net/) and choose **Blank Diagram**.
2. Option A (Fastest): Click **Arrange -> Insert -> Advanced -> Mermaid...**, paste the entire contents of `docs/er_diagram.mmd`, and click **Insert**.
3. Option B (Manual Star Layout):
   - Enable the **Entity Relation** shape library on the left sidebar.
   - Place `FACT_TRANSACTIONS` in the center (`#1F4E78` header) and `FACT_FRAUD_ALERTS` to the right.
   - Arrange `DIM_CARDHOLDERS`, `DIM_CARDS`, `DIM_MERCHANTS`, `DIM_CHANNELS`, and `DIM_DATE` radially around `FACT_TRANSACTIONS`.
   - Connect PK -> FK using crow's-foot `1` to `0..N` connectors; mark `settlement_date` connector dashed to denote role-playing relationship.
   - Export as PNG/SVG (`docs/star_schema_diagram.png`) for presentations and README embedding.
