# Analytical Insights & Business Recommendations

> **Synthetic Data Notice:** All findings below describe relationships engineered into and computed from the **ApexPay Card Services synthetic dataset** (`SEED = 42`, `2024-01-01` to `2025-12-31`, `19,905` cleaned transactions), **not** real-world proprietary banking facts.

---

## 1. Key Data-Driven Findings

1. **High Financial Concentration of Fraud Losses vs. Volume:**  
   Out of **19,905** cleaned transactions totaling **\$3,721,997.15**, only **423** transactions (**2.125%**) are confirmed fraud, yet they account for **\$709,974.63** (**19.075%** of total portfolio spend). Confirmed fraudulent transactions average **\$1,678.43** (median **\$527.57**), compared to **\$154.61** (median **\$72.27**) for legitimate transactions—an **10.86x** mean ticket ratio.

2. **Card-Not-Present (CNP) Channels Drive Over 75% of Fraud Incidents:**  
   `Online E-Commerce` (**3.59%** fraud rate; **246** frauds; **\$433,541.81** loss), `Recurring Auto-Pay` (**3.57%**; **52** frauds), and `MOTO Phone Order` (**3.04%**; **23** frauds) exhibit **3.7x–4.3x** higher fraud rates than `POS Chip & PIN` (**0.83%**; **37/4,451**) and `ATM Cash Advance` (**0.72%**; **4/553**). Combined, CNP channels represent **321 of 423** confirmed frauds (**75.89%**).

3. **Compounding Midnight × Cross-Border Risk (8.3x Lift):**  
   Daytime/evening domestic transactions (`05:00–23:59`, domestic) show a **1.50%** fraud rate (**231/15,390**). Risk rises to **3.70%** (**125/3,377**) for daytime cross-border authorizations, **4.68%** (**45/962**) for domestic midnight (`00:00–04:59`) transactions, and surges to **12.50%** (**22/176**) when midnight timing and cross-border geography coincide. Across all **1,138** midnight-window transactions, the aggregate fraud rate is **5.89%**, and **28** consecutive midnight-rollover velocity bursts (`<=30m` across `00:00`) were captured.

4. **Merchant Risk Concentration & Category Extremes:**  
   `Luxury & Jewelry` (**5.66%**, 31/548), `Gaming & Digital Goods` (**5.50%**, 47/855), `Travel & Airlines` (**4.65%**, 74/1,592), and `Electronics & Gadgets` (**4.16%**, 79/1,897) record the highest fraud rates, whereas `Fuel & Gas` (**0.61%**, 15/2,466) and `Dining & Restaurants` (**0.81%**, 21/2,587) are lowest. Because of high transaction volume (**3,801** txns, **19.10%** share), `E-Commerce Retail` carries the largest single dollar loss (**\$179,286.97**, **25.25%** of all fraud dollars).

5. **Velocity Burst & Repeat-Card Pareto Concentration:**  
   Transactions flagged by `Rule 2: Velocity Burst` (`>=2` txns in 10 min or `>=3` in 30 min) experience a **17.24%** fraud rate (**40/232**) versus **1.95%** (**383/19,673**) outside bursts (**8.8x** lift). At the card level, the **top 20% of compromised cards (78 of 386 cards)** account for **70.14%** of total fraud dollar losses.

6. **Rule-Engine Precision vs. Recall Trade-Off:**  
   The combined 4-rule engine flags **2,187** transactions (**10.99%** of volume), capturing **62.41% Recall** (**264/423** frauds) at **12.07% Precision** (**1,923** false positives; **9.87%** FPR). `Rule 4: High-Risk Utilization` achieves the highest individual Precision (**25.40%**, F1 **23.84%**), while `Rule 1: High-Amount Outlier` delivers the highest single-rule Recall (**49.17%**, Precision **15.27%**). By comparison, the stretch Random Forest baseline reaches **22.44% Precision** and **43.40% Recall** (PR-AUC **0.3224**, ROC-AUC **0.8306**), with `amount` (**0.2299**) and `credit_utilization_ratio` (**0.2208**) as top predictors.

7. **Demographic Fairness Audit & Dispute Recovery:**  
   Rule false-positive rates remain balanced across `gender` (`F`: **9.71%**, `M`: **9.96%**, `Other`: **10.95%**) and `age_group` (**8.55%–10.29%**). Across settled fraud alerts (`Confirmed_Fraud` = 294, `Escalated` = 36), **\$309,058.81** was recovered out of **\$479,478.77** in confirmed disputes (**64.46%** net recovery rate), while **119** alerts remain `Under_Investigation`.

---

## 2. Practical Business Recommendations
1. **Replace Static Declines with Risk-Tiered Step-Up Authentication:** Trigger 3DS-OTP or biometric step-up challenges—rather than outright declines—on `Online E-Commerce` and `MOTO` transactions matching `Rule 3 (Midnight CNP/Intl)` (currently **8.92%** precision) to protect legitimate travelers while curbing the **12.50%** midnight cross-border fraud pocket.
2. **Enforce Continuous Epoch-Based Velocity Windows:** Deploy sliding-window rate limits (`>=2` txns in 10 min, `>=3` in 30 min) using continuous UTC timestamps in authorization gateways so attackers cannot evade daily counters across midnight (`23:52`–`00:08`).
3. **Prioritize Multi-Rule Alert Queues for Fraud Analysts:** Route `rule_trigger_count >= 2` alerts and `Rule 4 (High-Risk Utilization)` hits (**25.40%** precision) to Tier-1 rapid-response analysts while clearing low-risk single-rule alerts via automated SMS/push confirmation.
4. **Apply Seasonal & Category-Specific Credit Utilization Guardrails:** During peak months (`2024-07` had **29** frauds; Q4 Nov–Dec averaged >1,030 txns/month), tighten utilization thresholds (`amount / credit_limit >= 0.20`) specifically for `Luxury & Jewelry`, `Gaming & Digital Goods`, `Travel & Airlines`, and `Electronics & Gadgets`.
5. **Target Repeat-Target Card Lockdown:** Because **20% of compromised cards drive 70.14% of losses**, implement instant temporary virtual-card lock after a confirmed velocity burst or high-utilization alert until cardholder verification completes.

---

## 3. Operational Improvements
1. **Upstream Schema & Timestamp Enforcement:** Reject or auto-normalize non-ISO date strings and mixed boolean flags (`Y`/`N`/`True`/`False`) at ingestion APIs to eliminate the **275** format/flag defects observed in raw feeds.
2. **Closed-Loop Alert Disposition Tracking:** Reduce the **119** `Under_Investigation` alert backlog (~11.1% of clean alerts) via SLA escalation timers (>48 hours) and mandatory `recovery_amount` reconciliation upon dispute closure.
3. **Quarterly Fairness & Threshold Drift Audits:** Automate quarterly parity reports on `false_positive_rate_pct` across `age_group` and `gender` (monitoring the current ~1.7 pp spread) alongside Precision/Recall drift tracking.

---

## 4. Limitations
1. **Synthetic Data Assumptions:** Fraud probabilities, seasonal multipliers, and feature correlations reflect simulated generator parameters (`SEED = 42`), not empirical bank data.
2. **Static Rule Thresholds:** Fixed dollar thresholds (`>$1,200`) do not automatically adapt to inflation or evolving cardholder spend behavior without periodic recalibration.
3. **Offline Oracle SQL Execution:** Oracle 19c/21c SQL scripts (`sql/*.sql`) are validated structurally for Oracle syntax, while runtime outputs are verified via Python/Pandas due to the absence of a local Oracle Database instance.
