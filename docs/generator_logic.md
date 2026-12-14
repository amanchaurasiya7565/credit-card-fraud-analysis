# Synthetic Data Generator Logic (`scripts/generate_data.py`)

## 1. Configuration and Reproducibility
- **Random Seed:** `SEED = 42` applied across `numpy.random.default_rng(SEED)` and Python's `random.seed(SEED)`.
- **Date Range:** `2024-01-01` through `2025-12-31` (**24 complete months**, 731 calendar days including leap day 2024-02-29).
- **Scale:**
  - `DIM_CARDHOLDERS`: 2,500 rows
  - `DIM_CARDS`: 3,200 rows (each cardholder owns 1–2 cards)
  - `DIM_MERCHANTS`: 450 rows across 10 MCC categories and 6 regions
  - `DIM_CHANNELS`: 7 payment authorization channels
  - `FACT_TRANSACTIONS`: 20,000 base transactions (+ injected duplicates/orphans before cleaning)
  - `FACT_FRAUD_ALERTS`: ~1,300–1,500 alert records generated from risky/flagged/fraudulent transactions

---

## 2. Seasonality and Temporal Dynamics
1. **Monthly Seasonality Multipliers:**
   - **Q4 Holiday Peak (Nov–Dec):** `1.28x`–`1.35x` transaction volume and `+25%` fraud attempt intensity.
   - **Summer Travel Peak (Jun–Jul):** `1.15x`–`1.20x` volume, particularly in `Travel & Airlines` and `Cross-Border`.
   - **Post-Holiday Trough (Jan–Feb):** `0.85x`–`0.90x` volume.
   - **Weekend Uplift:** Friday–Sunday transactions occur at `1.15x` daily frequency compared to weekdays.
2. **Hour-of-Day Profiles:**
   - **Legitimate Transactions:** Follow a diurnal retail curve peaking between `10:00` and `21:00`, with minimal activity between `00:00` and `05:00`.
   - **Midnight Edge-Case Clusters:** 40 explicit **midnight rollover clusters** are generated between `23:52` and `00:08` across consecutive calendar days so SQL `LAG()` and sliding-window velocity checks across date rollovers are rigorously tested.

---

## 3. Causal Fraud Drivers & Logistic Scoring
Base transaction attributes are generated per cardholder segment and merchant category, then a **logistic fraud propensity model** combines six realistic drivers plus Gaussian noise (`N(0, 0.45)`):

$$\text{logit}(p_{\text{fraud}}) = \beta_0 + \beta_1 \cdot \text{CNP} + \beta_2 \cdot \text{Midnight} + \beta_3 \cdot \text{Intl} + \beta_4 \cdot \text{HighRiskMCC} + \beta_5 \cdot \text{HighUtil} + \beta_6 \cdot \text{VelocityBurst} + \epsilon$$

- **Card-Not-Present (CNP) Channel (`Online E-Commerce`, `MOTO Phone Order`):** Increases log-odds by `+1.35` (~3.8x odds).
- **Midnight Window (`00:00–04:59`):** Increases log-odds by `+1.10` (~3.0x odds).
- **Cross-Border / High Distance (`is_international = 1` or `distance_from_home_km > 500`):** Increases log-odds by `+1.15`.
- **High-Risk Merchant Category (`Luxury & Jewelry`, `Gaming & Digital Goods`, `Electronics & Gadgets`, `Travel & Airlines`):** Increases log-odds by `+0.95`.
- **High Credit Utilization (`amount / credit_limit >= 0.20`):** Increases log-odds by `+1.25`.
- **Velocity Burst Clusters:** ~120 multi-transaction card bursts (2–5 authorizations within 5–25 minutes) are injected; ~55% represent malicious `Velocity Burst` attacks while ~45% represent legitimate rapid checkouts (ensuring realistic false-positive trade-offs).
- **Calibration:** $\beta_0$ is calibrated so overall `is_fraud` prevalence remains realistically imbalanced at **~2.3%–2.6%**.

---

## 4. Operational Statuses & Legitimate Nulls
- `transaction_status`: `Approved` (~91%), `Declined` (~4.5%, elevated on fraud), `Pending` (~2.5%), `Reversed` (~2%).
- **Legitimately Empty Values:**
  - `settlement_date` is intentionally left `NULL`/empty when `transaction_status` is `Declined` or `Pending`.
  - `dispute_amount` is intentionally left `NULL`/empty when `is_fraud = 0` or `transaction_status = 'Pending'`.
  - `analyst_decision_date` and `recovery_amount` in `fact_fraud_alerts` are intentionally `NULL`/empty when `alert_status = 'Under_Investigation'`.

---

## 5. Controlled Data-Quality Defects Injected
Exactly **10 defect categories** (plus legitimate NULLs tracked for preservation verification) are injected deterministically and written to `reports/injected_issues_manifest.csv`:
1. Exact duplicate rows (`fact_transactions`, `fact_fraud_alerts`)
2. Missing values in non-key columns (`distance_from_home_km`, `credit_score_band`, `risk_score`)
3. Inconsistent category casing/whitespace/typos (`merchant_category`, `customer_segment`)
4. Invalid categorical codes (`transaction_status`, `card_network`)
5. Mixed/non-ISO date formats (`DD/MM/YYYY HH:MM:SS`, `MM-DD-YYYY`, `DD-Mon-YYYY`)
6. End date earlier than start date (`settlement_date < transaction_date`, `expiry_date < issue_date`)
7. Impossible numeric values (negative amounts, zero approved amounts, >$500k impossible spikes, negative credit limits)
8. Orphan foreign keys (`MER_9999`, `CRD_99999`, `TXN_999999`)
9. Inconsistent boolean flag encodings (`Y`/`N`/`True`/`False`/`yes`/`1`/`0`)
10. Legitimate operational NULLs (tracked in manifest to verify zero improper deletion/imputation)
