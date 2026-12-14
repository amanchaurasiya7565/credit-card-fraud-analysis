"""
Synthetic Relational Data Generator for Credit Card Transaction and Fraud Pattern Analysis.
Organization: ApexPay Card Services (Fictional)
Generates 6 interconnected raw CSV tables with realistic drivers, seasonality,
midnight edge cases, velocity bursts, and controlled data-quality defects.
"""

from pathlib import Path
import random
import numpy as np
import pandas as pd

# ==============================================================================
# CONFIGURATION
# ==============================================================================
SEED = 42
N_CARDHOLDERS = 2500
N_CARDS = 3200
N_MERCHANTS = 450
N_BASE_TRANSACTIONS = 20000
START_DATE = "2024-01-01"
END_DATE = "2025-12-31"  # 24 full months

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"
REPORTS_DIR = BASE_DIR / "reports"


def set_seeds(seed: int) -> np.random.Generator:
    """Initialize deterministic random number generators."""
    random.seed(seed)
    return np.random.default_rng(seed)


def generate_dim_cardholders(rng: np.random.Generator) -> pd.DataFrame:
    """Generate DIM_CARDHOLDERS synthetic dimension table."""
    segments = ["Mass Market", "Affluent", "Student", "Small Business", "Premium"]
    seg_probs = [0.48, 0.22, 0.12, 0.10, 0.08]

    age_groups = ["18-25", "26-35", "36-45", "46-60", "60+"]
    genders = ["F", "M", "Other"]
    gender_probs = [0.48, 0.49, 0.03]

    region_cities = {
        "Northeast": ["New York", "Boston", "Philadelphia"],
        "Southeast": ["Atlanta", "Miami", "Charlotte"],
        "Midwest": ["Chicago", "Detroit", "Minneapolis"],
        "Southwest": ["Dallas", "Houston", "Phoenix"],
        "West": ["San Francisco", "Los Angeles", "Seattle"],
    }
    regions = list(region_cities.keys())
    reg_probs = [0.24, 0.20, 0.18, 0.18, 0.20]

    score_bands = ["Subprime", "Near-Prime", "Prime", "Super-Prime"]
    score_probs = [0.12, 0.23, 0.42, 0.23]

    ch_ids = [f"CH_{i:05d}" for i in range(1, N_CARDHOLDERS + 1)]
    chosen_segs = rng.choice(segments, size=N_CARDHOLDERS, p=seg_probs)
    chosen_ages = []
    for s in chosen_segs:
        if s == "Student":
            chosen_ages.append(rng.choice(age_groups, p=[0.78, 0.18, 0.03, 0.01, 0.00]))
        elif s == "Premium":
            chosen_ages.append(rng.choice(age_groups, p=[0.02, 0.18, 0.35, 0.32, 0.13]))
        else:
            chosen_ages.append(rng.choice(age_groups, p=[0.14, 0.29, 0.26, 0.21, 0.10]))

    chosen_genders = rng.choice(genders, size=N_CARDHOLDERS, p=gender_probs)
    chosen_regions = rng.choice(regions, size=N_CARDHOLDERS, p=reg_probs)
    chosen_cities = [rng.choice(region_cities[r]) for r in chosen_regions]
    chosen_scores = rng.choice(score_bands, size=N_CARDHOLDERS, p=score_probs)

    seg_base_limit = {
        "Student": 1800,
        "Mass Market": 5500,
        "Small Business": 14000,
        "Affluent": 16000,
        "Premium": 28000,
    }
    score_mult = {
        "Subprime": 0.55,
        "Near-Prime": 0.80,
        "Prime": 1.15,
        "Super-Prime": 1.45,
    }
    limits = [
        round(
            max(
                800.0,
                seg_base_limit[s] * score_mult[sc] * float(rng.uniform(0.8, 1.25)),
            ),
            -2,
        )
        for s, sc in zip(chosen_segs, chosen_scores)
    ]

    open_start = pd.Timestamp("2016-01-01")
    open_days = (pd.Timestamp("2023-12-15") - open_start).days
    open_offsets = rng.integers(0, open_days, size=N_CARDHOLDERS)
    open_dates = [(open_start + pd.Timedelta(days=int(d))).strftime("%Y-%m-%d") for d in open_offsets]
    kyc_flags = rng.choice(["1", "0"], size=N_CARDHOLDERS, p=[0.97, 0.03])

    return pd.DataFrame(
        {
            "cardholder_id": ch_ids,
            "customer_segment": chosen_segs,
            "age_group": chosen_ages,
            "gender": chosen_genders,
            "home_region": chosen_regions,
            "home_city": chosen_cities,
            "credit_score_band": chosen_scores,
            "credit_limit": limits,
            "account_open_date": open_dates,
            "kyc_verified_flag": kyc_flags,
        }
    )


def generate_dim_cards(rng: np.random.Generator, df_ch: pd.DataFrame) -> pd.DataFrame:
    """Generate DIM_CARDS ensuring every cardholder has at least 1 card."""
    ch_ids = df_ch["cardholder_id"].tolist()
    extra_count = N_CARDS - N_CARDHOLDERS
    extra_holders = rng.choice(ch_ids, size=extra_count, replace=False).tolist()
    assigned_holders = ch_ids + extra_holders
    rng.shuffle(assigned_holders)

    seg_map = dict(zip(df_ch["cardholder_id"], df_ch["customer_segment"]))
    networks = rng.choice(["Visa", "Mastercard", "Amex"], size=N_CARDS, p=[0.52, 0.36, 0.12])
    card_types = rng.choice(["Physical", "Virtual"], size=N_CARDS, p=[0.78, 0.22])
    statuses = rng.choice(["Active", "Blocked", "Expired", "Closed"], size=N_CARDS, p=[0.88, 0.05, 0.04, 0.03])

    tiers = []
    for h in assigned_holders:
        seg = seg_map[h]
        if seg == "Small Business":
            tiers.append("Business")
        elif seg == "Premium":
            tiers.append(rng.choice(["Platinum", "Gold"], p=[0.75, 0.25]))
        elif seg == "Affluent":
            tiers.append(rng.choice(["Gold", "Platinum", "Classic"], p=[0.55, 0.30, 0.15]))
        else:
            tiers.append(rng.choice(["Classic", "Gold"], p=[0.80, 0.20]))

    issue_start = pd.Timestamp("2020-01-01")
    issue_days = (pd.Timestamp("2024-06-30") - issue_start).days
    offsets = rng.integers(0, issue_days, size=N_CARDS)
    issue_dates = [issue_start + pd.Timedelta(days=int(d)) for d in offsets]
    expiry_dates = [(dt + pd.DateOffset(years=4)).strftime("%Y-%m-%d") for dt in issue_dates]
    issue_strs = [dt.strftime("%Y-%m-%d") for dt in issue_dates]

    return pd.DataFrame(
        {
            "card_id": [f"CRD_{i:05d}" for i in range(1, N_CARDS + 1)],
            "cardholder_id": assigned_holders,
            "card_network": networks,
            "card_tier": tiers,
            "card_type": card_types,
            "issue_date": issue_strs,
            "expiry_date": expiry_dates,
            "card_status": statuses,
        }
    )


def generate_dim_merchants(rng: np.random.Generator) -> pd.DataFrame:
    """Generate DIM_MERCHANTS across 10 MCC categories and domestic/cross-border regions."""
    cat_specs = [
        ("Grocery", "5411", "Low", 0.08, ["FreshMart", "GreenGrocer", "CityMarket", "DailyBasket"]),
        ("Fuel & Gas", "5541", "Low", 0.02, ["AeroFuel", "HighwayGas", "PetroStop", "MetroFuel"]),
        ("Utilities & Telecom", "4814", "Low", 0.85, ["ClearTel", "GridPower", "FiberNet", "AquaUtility"]),
        ("Healthcare & Pharmacy", "5912", "Low", 0.18, ["MedCare", "VitaPharm", "CarePlus", "HealthHub"]),
        ("Dining & Restaurants", "5812", "Medium", 0.15, ["UrbanBistro", "SpiceRoute", "HarborGrill", "CafeNova"]),
        ("E-Commerce Retail", "5999", "Medium", 0.92, ["ClickShop", "PrimeCart", "OmniStore", "SwiftBuy"]),
        ("Travel & Airlines", "4511", "High", 0.78, ["SkyJet Air", "GlobalStay", "HorizonFlights", "VoyageHub"]),
        ("Electronics & Gadgets", "5732", "High", 0.62, ["VoltTech", "PixelWorld", "ByteZone", "NovaElectro"]),
        ("Gaming & Digital Goods", "5816", "High", 0.98, ["ArcadeCloud", "PlayForge", "PixelVault", "StreamKey"]),
        ("Luxury & Jewelry", "5944", "High", 0.35, ["CrownJewels", "LuxeAtelier", "VelvetWatch", "AurumHouse"]),
    ]
    cat_probs = [0.16, 0.11, 0.08, 0.09, 0.15, 0.16, 0.08, 0.08, 0.05, 0.04]
    cat_indices = rng.choice(len(cat_specs), size=N_MERCHANTS, p=cat_probs)

    dom_regions = ["Northeast", "Southeast", "Midwest", "Southwest", "West"]
    intl_countries = ["UK", "Canada", "Germany", "Singapore", "UAE", "Japan"]

    rows = []
    for i, cidx in enumerate(cat_indices, start=1):
        cat, mcc, risk, online_prob, prefixes = cat_specs[cidx]
        is_intl = rng.random() < 0.14
        if is_intl:
            m_reg = "Cross-Border"
            m_country = str(rng.choice(intl_countries))
        else:
            m_reg = str(rng.choice(dom_regions))
            m_country = "USA"

        is_online = "1" if rng.random() < online_prob else "0"
        m_name = f"{rng.choice(prefixes)} #{i:03d}"
        rows.append(
            {
                "merchant_id": f"MER_{i:04d}",
                "merchant_name": m_name,
                "merchant_category": cat,
                "mcc_code": mcc,
                "merchant_region": m_reg,
                "merchant_country": m_country,
                "merchant_risk_tier": risk,
                "is_online_merchant": is_online,
            }
        )
    return pd.DataFrame(rows)


def generate_dim_channels() -> pd.DataFrame:
    """Generate the 7 static payment channel lookup rows."""
    return pd.DataFrame(
        [
            ("CHN_01", "POS Chip & PIN", "Chip", "1", "PIN"),
            ("CHN_02", "POS Contactless", "Tap", "1", "Biometric"),
            ("CHN_03", "Online E-Commerce", "Card-Not-Present", "0", "3DS-OTP"),
            ("CHN_04", "Mobile Wallet", "Tokenized", "1", "Biometric"),
            ("CHN_05", "Recurring Auto-Pay", "Card-Not-Present", "0", "Tokenized"),
            ("CHN_06", "ATM Cash Advance", "Chip", "1", "PIN"),
            ("CHN_07", "MOTO Phone Order", "Card-Not-Present", "0", "CVV-Only"),
        ],
        columns=["channel_id", "channel_name", "entry_mode", "is_card_present", "auth_method"],
    )


def _sample_transaction_timestamps(rng: np.random.Generator, n: int) -> pd.DatetimeIndex:
    """Sample realistic timestamps across 24 months with seasonality and diurnal patterns."""
    all_days = pd.date_range(START_DATE, END_DATE, freq="D")
    month_weights = {
        1: 0.86, 2: 0.88, 3: 0.96, 4: 0.98, 5: 1.02, 6: 1.15,
        7: 1.18, 8: 1.04, 9: 0.98, 10: 1.03, 11: 1.28, 12: 1.36,
    }
    day_weights = np.array(
        [
            month_weights[d.month] * (1.15 if d.day_of_week >= 4 else 1.0)
            for d in all_days
        ],
        dtype=float,
    )
    day_probs = day_weights / day_weights.sum()
    chosen_days = rng.choice(all_days, size=n, p=day_probs)

    # Diurnal hour weights (with ~7% off-hour night activity)
    hour_weights = np.array(
        [
            0.015, 0.012, 0.010, 0.010, 0.012, 0.018,
            0.028, 0.042, 0.055, 0.064, 0.068, 0.072,
            0.074, 0.070, 0.066, 0.062, 0.064, 0.068,
            0.070, 0.064, 0.052, 0.040, 0.028, 0.016,
        ]
    )
    hour_probs = hour_weights / hour_weights.sum()
    hours = rng.choice(np.arange(24), size=n, p=hour_probs)
    mins = rng.integers(0, 60, size=n)
    secs = rng.integers(0, 60, size=n)

    ts = pd.to_datetime(chosen_days) + pd.to_timedelta(hours, unit="h") + pd.to_timedelta(mins, unit="m") + pd.to_timedelta(secs, unit="s")
    return pd.DatetimeIndex(ts)


def generate_transactions_and_alerts(
    rng: np.random.Generator,
    df_ch: pd.DataFrame,
    df_cards: pd.DataFrame,
    df_merch: pd.DataFrame,
    df_chan: pd.DataFrame,
):
    """Generate clean base FACT_TRANSACTIONS and FACT_FRAUD_ALERTS before defect injection."""
    ch_lookup = df_ch.set_index("cardholder_id").to_dict("index")
    merch_lookup = df_merch.set_index("merchant_id").to_dict("index")
    chan_lookup = df_chan.set_index("channel_id").to_dict("index")

    active_cards = df_cards[df_cards["card_status"] == "Active"]
    card_ids = active_cards["card_id"].values
    card_to_holder = dict(zip(df_cards["card_id"], df_cards["cardholder_id"]))
    merch_ids = df_merch["merchant_id"].values

    # Reserve ~350 transactions for velocity burst episodes (including 40 midnight rollover bursts)
    n_burst_episodes = 120
    burst_sizes = rng.integers(2, 5, size=n_burst_episodes)
    n_burst_txns = int(burst_sizes.sum())
    n_regular = N_BASE_TRANSACTIONS - n_burst_txns

    reg_cards = rng.choice(card_ids, size=n_regular)
    reg_ts = _sample_transaction_timestamps(rng, n_regular)
    reg_is_burst = np.zeros(n_regular, dtype=int)

    burst_cards_list = []
    burst_ts_list = []
    rollover_days = pd.date_range("2024-01-15", "2025-12-20", freq="D")

    for ep_idx, b_size in enumerate(burst_sizes):
        c_id = str(rng.choice(card_ids))
        if ep_idx < 40:
            # Explicit midnight rollover edge cases (23:53 to 00:07)
            base_day = pd.Timestamp(rng.choice(rollover_days))
            anchor = base_day + pd.Timedelta(hours=23, minutes=int(rng.integers(52, 59)), seconds=int(rng.integers(0, 60)))
        else:
            anchor = pd.Timestamp(_sample_transaction_timestamps(rng, 1)[0])
        for step in range(int(b_size)):
            offset_sec = step * int(rng.integers(45, 420))
            burst_cards_list.append(c_id)
            burst_ts_list.append(anchor + pd.Timedelta(seconds=offset_sec))

    all_cards = np.concatenate([reg_cards, np.array(burst_cards_list)])
    all_ts = pd.DatetimeIndex(list(reg_ts) + burst_ts_list)
    all_is_burst = np.concatenate([reg_is_burst, np.ones(n_burst_txns, dtype=int)])

    # Sort chronologically and assign transaction IDs
    order = np.argsort(all_ts.values)
    all_cards = all_cards[order]
    all_ts = all_ts[order]
    all_is_burst = all_is_burst[order]

    # Category base spend distributions (log-normal parameters)
    cat_amount_params = {
        "Grocery": (3.85, 0.58),
        "Fuel & Gas": (3.70, 0.42),
        "Utilities & Telecom": (4.45, 0.52),
        "Healthcare & Pharmacy": (4.10, 0.72),
        "Dining & Restaurants": (3.75, 0.62),
        "E-Commerce Retail": (4.35, 0.85),
        "Travel & Airlines": (5.65, 0.75),
        "Electronics & Gadgets": (5.45, 0.82),
        "Gaming & Digital Goods": (3.60, 0.78),
        "Luxury & Jewelry": (6.35, 0.78),
    }

    records = []
    for idx in range(N_BASE_TRANSACTIONS):
        c_id = str(all_cards[idx])
        ch_id = card_to_holder[c_id]
        ch_info = ch_lookup[ch_id]
        ts = all_ts[idx]
        burst_flag = int(all_is_burst[idx])

        m_id = str(rng.choice(merch_ids))
        m_info = merch_lookup[m_id]
        m_cat = m_info["merchant_category"]

        # Channel selection conditioned on online vs physical merchant
        if m_info["is_online_merchant"] == "1":
            chn_id = str(rng.choice(["CHN_03", "CHN_05", "CHN_07", "CHN_04"], p=[0.66, 0.16, 0.08, 0.10]))
        else:
            chn_id = str(rng.choice(["CHN_01", "CHN_02", "CHN_04", "CHN_06", "CHN_03"], p=[0.42, 0.32, 0.14, 0.05, 0.07]))
        chn_info = chan_lookup[chn_id]

        mu, sigma = cat_amount_params[m_cat]
        seg_boost = 0.25 if ch_info["customer_segment"] in ("Premium", "Affluent", "Small Business") else 0.0
        amt = float(np.exp(rng.normal(mu + seg_boost, sigma)))
        amt = round(min(max(amt, 3.50), ch_info["credit_limit"] * 0.92), 2)

        is_intl = 1 if m_info["merchant_region"] == "Cross-Border" else 0
        if is_intl:
            dist_km = round(float(rng.uniform(1200, 9500)), 1)
            currency_map = {"UK": "GBP", "Canada": "CAD", "Germany": "EUR", "Singapore": "SGD", "UAE": "USD", "Japan": "USD"}
            curr = currency_map.get(m_info["merchant_country"], "USD")
        elif m_info["merchant_region"] == ch_info["home_region"]:
            dist_km = round(float(rng.exponential(18.0) + 1.0), 1)
            curr = "USD"
        else:
            dist_km = round(float(rng.uniform(250, 2600)), 1)
            curr = "USD"

        # Fraud driver logistic model
        hour = ts.hour
        is_midnight = 1 if 0 <= hour <= 4 else 0
        is_cnp = 1 if chn_info["is_card_present"] == "0" else 0
        is_high_risk_mcc = 1 if m_info["merchant_risk_tier"] == "High" else 0
        util_ratio = amt / float(ch_info["credit_limit"])
        is_high_util = 1 if util_ratio >= 0.20 else 0
        is_peak_season = 1 if ts.month in (11, 12, 6, 7) else 0

        # Calibrated log-odds (~2.4% overall fraud rate)
        logit = (
            -5.85
            + 1.35 * is_cnp
            + 1.15 * is_midnight
            + 1.20 * is_intl
            + 0.95 * is_high_risk_mcc
            + 1.30 * is_high_util
            + 2.35 * burst_flag
            + 0.30 * is_peak_season
            + float(rng.normal(0, 0.45))
        )
        p_fraud = 1.0 / (1.0 + np.exp(-logit))
        is_fraud = 1 if rng.random() < p_fraud else 0

        # Boost amount realistically for high-value outlier frauds
        if is_fraud == 1 and amt < 250 and rng.random() < 0.55:
            amt = round(min(float(ch_info["credit_limit"]) * rng.uniform(0.22, 0.65), 8500.0), 2)

        if is_fraud == 1:
            if burst_flag == 1:
                f_type = "Velocity Burst"
            elif is_intl == 1 and is_midnight == 1:
                f_type = "Cross-Border Anomaly"
            elif amt >= 1200 or (amt / ch_info["credit_limit"]) >= 0.25:
                f_type = "High-Value Outlier"
            elif is_cnp == 1:
                f_type = "Card-Not-Present"
            else:
                f_type = "Account Takeover"
        else:
            f_type = "None"

        # Transaction status & legitimate nulls
        if is_fraud == 1:
            status = str(rng.choice(["Approved", "Declined", "Reversed", "Pending"], p=[0.62, 0.20, 0.12, 0.06]))
        else:
            status = str(rng.choice(["Approved", "Declined", "Pending", "Reversed"], p=[0.925, 0.035, 0.025, 0.015]))

        if status in ("Declined", "Pending"):
            settle_date = ""
        else:
            settle_date = (ts + pd.Timedelta(days=int(rng.integers(1, 4)))).strftime("%Y-%m-%d")

        if is_fraud == 1 and status != "Pending":
            dispute_amt = round(amt * float(rng.uniform(0.90, 1.0)), 2)
        else:
            dispute_amt = np.nan

        records.append(
            {
                "transaction_id": f"TXN_{idx + 1:06d}",
                "card_id": c_id,
                "cardholder_id": ch_id,
                "merchant_id": m_id,
                "channel_id": chn_id,
                "transaction_timestamp": ts.strftime("%Y-%m-%d %H:%M:%S"),
                "transaction_date": ts.strftime("%Y-%m-%d"),
                "amount": amt,
                "currency": curr,
                "is_international": str(is_intl),
                "distance_from_home_km": dist_km,
                "transaction_status": status,
                "is_fraud": is_fraud,
                "fraud_type": f_type,
                "dispute_amount": dispute_amt,
                "settlement_date": settle_date,
            }
        )

    df_txn = pd.DataFrame(records)

    # Generate FACT_FRAUD_ALERTS on high-risk/fraud/flagged subset
    alert_rows = []
    alert_counter = 1
    for row in df_txn.itertuples(index=False):
        ts = pd.Timestamp(row.transaction_timestamp)
        is_mid = 0 <= ts.hour <= 4
        trig_high_amt = row.amount > 1200
        trig_mid_intl = is_mid and (row.is_international == "1" or row.channel_id in ("CHN_03", "CHN_07"))
        trig_fraud = row.is_fraud == 1

        # Trigger alerts for most frauds + realistic false positives
        should_alert = (
            (trig_fraud and rng.random() < 0.84)
            or (trig_high_amt and rng.random() < 0.45)
            or (trig_mid_intl and rng.random() < 0.55)
            or (rng.random() < 0.018)
        )
        if not should_alert:
            continue

        triggers = []
        if trig_high_amt:
            triggers.append("High_Amount_Outlier")
        if trig_mid_intl:
            triggers.append("Midnight_CrossBorder_CNP")
        if row.fraud_type == "Velocity Burst":
            triggers.append("Velocity_Burst")
        if len(triggers) >= 2:
            rule_name = "Multi_Rule_Trigger"
        elif len(triggers) == 1:
            rule_name = triggers[0]
        else:
            rule_name = "Risk_Score_Threshold"

        if trig_fraud:
            risk_score = int(np.clip(rng.normal(82, 10), 50, 99))
            a_status = str(rng.choice(["Confirmed_Fraud", "Under_Investigation", "Escalated"], p=[0.78, 0.12, 0.10]))
        else:
            risk_score = int(np.clip(rng.normal(63, 12), 35, 92))
            a_status = str(rng.choice(["False_Positive", "Under_Investigation"], p=[0.88, 0.12]))

        if a_status == "Under_Investigation":
            decision_date = ""
            rec_amt = np.nan
        elif a_status == "False_Positive":
            decision_date = (ts + pd.Timedelta(days=int(rng.integers(1, 5)))).strftime("%Y-%m-%d")
            rec_amt = np.nan
        else:
            decision_date = (ts + pd.Timedelta(days=int(rng.integers(2, 14)))).strftime("%Y-%m-%d")
            base_disp = row.dispute_amount if pd.notna(row.dispute_amount) else row.amount
            rec_amt = round(float(base_disp) * float(rng.uniform(0.35, 0.95)), 2)

        alert_rows.append(
            {
                "alert_id": f"ALT_{alert_counter:05d}",
                "transaction_id": row.transaction_id,
                "alert_timestamp": (ts + pd.Timedelta(minutes=int(rng.integers(1, 20)))).strftime("%Y-%m-%d %H:%M:%S"),
                "rule_triggered": rule_name,
                "risk_score": float(risk_score),
                "alert_status": a_status,
                "analyst_decision_date": decision_date,
                "recovery_amount": rec_amt,
            }
        )
        alert_counter += 1

    df_alerts = pd.DataFrame(alert_rows)
    return df_txn, df_alerts


def inject_quality_issues(
    rng: np.random.Generator,
    df_ch: pd.DataFrame,
    df_cards: pd.DataFrame,
    df_merch: pd.DataFrame,
    df_txn: pd.DataFrame,
    df_alerts: pd.DataFrame,
):
    """Inject 10 controlled data-quality issues and return updated frames + manifest."""
    manifest = []

    # Track legitimate operational nulls BEFORE defect injection
    legit_null_settle = int((df_txn["settlement_date"] == "").sum())
    legit_null_dispute = int(df_txn["dispute_amount"].isna().sum())
    legit_null_alert_dec = int((df_alerts["analyst_decision_date"] == "").sum())
    manifest.append(
        {
            "issue_type": "legitimate_nulls_preserved",
            "table_name": "fact_transactions,fact_fraud_alerts",
            "rows_injected": legit_null_settle + legit_null_dispute + legit_null_alert_dec,
            "notes": (
                f"settlement_date empty on Declined/Pending={legit_null_settle}; "
                f"dispute_amount empty on non-fraud/pending={legit_null_dispute}; "
                f"analyst_decision_date empty on Under_Investigation={legit_null_alert_dec}"
            ),
        }
    )

    # 1. Duplicate records (60 in fact_transactions, 15 in fact_fraud_alerts)
    dup_txn_idx = rng.choice(df_txn.index, size=60, replace=False)
    df_txn = pd.concat([df_txn, df_txn.loc[dup_txn_idx]], ignore_index=True)
    dup_alt_idx = rng.choice(df_alerts.index, size=15, replace=False)
    df_alerts = pd.concat([df_alerts, df_alerts.loc[dup_alt_idx]], ignore_index=True)
    manifest.append(
        {
            "issue_type": "duplicate_records",
            "table_name": "fact_transactions,fact_fraud_alerts",
            "rows_injected": 75,
            "notes": "60 exact duplicate transaction_ids + 15 exact duplicate alert_ids",
        }
    )

    # 2. Missing values in non-key fields
    miss_dist_idx = rng.choice(df_txn.index, size=85, replace=False)
    df_txn.loc[miss_dist_idx, "distance_from_home_km"] = np.nan
    miss_score_idx = rng.choice(df_ch.index, size=45, replace=False)
    df_ch.loc[miss_score_idx, "credit_score_band"] = np.nan
    miss_risk_idx = rng.choice(df_alerts.index, size=35, replace=False)
    df_alerts.loc[miss_risk_idx, "risk_score"] = np.nan
    manifest.append(
        {
            "issue_type": "missing_non_key_values",
            "table_name": "fact_transactions,dim_cardholders,fact_fraud_alerts",
            "rows_injected": 165,
            "notes": "85 distance_from_home_km + 45 credit_score_band + 35 risk_score",
        }
    )

    # 3. Inconsistent category labels (case, spaces, spelling typos)
    cat_idx = rng.choice(df_merch.index, size=45, replace=False)
    for k, i in enumerate(cat_idx):
        val = str(df_merch.at[i, "merchant_category"])
        if k % 3 == 0:
            df_merch.at[i, "merchant_category"] = f"  {val.lower()} "
        elif k % 3 == 1:
            df_merch.at[i, "merchant_category"] = val.upper()
        else:
            df_merch.at[i, "merchant_category"] = val.replace("Restaurants", "Resturants").replace("Electronics", "Electroncs")
    seg_idx = rng.choice(df_ch.index, size=30, replace=False)
    for k, i in enumerate(seg_idx):
        val = str(df_ch.at[i, "customer_segment"])
        df_ch.at[i, "customer_segment"] = val.lower() if k % 2 == 0 else val.replace(" ", "_")
    manifest.append(
        {
            "issue_type": "inconsistent_category_labels",
            "table_name": "dim_merchants,dim_cardholders",
            "rows_injected": 75,
            "notes": "45 merchant_category whitespace/case/typo + 30 customer_segment casing/underscore",
        }
    )

    # 4. Invalid categorical values
    inv_stat_idx = rng.choice(df_txn[df_txn["transaction_status"] == "Approved"].index, size=30, replace=False)
    for k, i in enumerate(inv_stat_idx):
        df_txn.at[i, "transaction_status"] = "UNKNOWN" if k % 2 == 0 else "ERROR_99"
    inv_net_idx = rng.choice(df_cards.index, size=20, replace=False)
    for k, i in enumerate(inv_net_idx):
        df_cards.at[i, "card_network"] = "INVALID_NET" if k % 2 == 0 else "TEST_CARD"
    manifest.append(
        {
            "issue_type": "invalid_categorical_values",
            "table_name": "fact_transactions,dim_cards",
            "rows_injected": 50,
            "notes": "30 invalid transaction_status (UNKNOWN/ERROR_99) + 20 invalid card_network",
        }
    )

    # 5. Incorrect date formats
    bad_dt_idx = rng.choice(df_txn.index, size=70, replace=False)
    for k, i in enumerate(bad_dt_idx):
        ts = pd.Timestamp(df_txn.at[i, "transaction_timestamp"])
        if k % 2 == 0:
            df_txn.at[i, "transaction_timestamp"] = ts.strftime("%d/%m/%Y %H:%M:%S")
            df_txn.at[i, "transaction_date"] = ts.strftime("%d/%m/%Y")
        else:
            df_txn.at[i, "transaction_timestamp"] = ts.strftime("%m-%d-%Y %H:%M:%S")
            df_txn.at[i, "transaction_date"] = ts.strftime("%m-%d-%Y")
    bad_open_idx = rng.choice(df_ch.index, size=25, replace=False)
    for i in bad_open_idx:
        dt = pd.Timestamp(df_ch.at[i, "account_open_date"])
        df_ch.at[i, "account_open_date"] = dt.strftime("%d-%b-%Y")
    manifest.append(
        {
            "issue_type": "incorrect_date_formats",
            "table_name": "fact_transactions,dim_cardholders",
            "rows_injected": 95,
            "notes": "70 DD/MM/YYYY or MM-DD-YYYY transaction timestamps + 25 DD-Mon-YYYY open dates",
        }
    )

    # 6. End date earlier than start date (settlement_date < transaction_date; expiry_date < issue_date)
    settled_candidates = df_txn[
        (df_txn["settlement_date"] != "") & (~df_txn.index.isin(bad_dt_idx))
    ].index
    inv_settle_idx = rng.choice(settled_candidates, size=30, replace=False)
    for i in inv_settle_idx:
        tx_dt = pd.Timestamp(df_txn.at[i, "transaction_date"])
        df_txn.at[i, "settlement_date"] = (tx_dt - pd.Timedelta(days=int(rng.integers(2, 10)))).strftime("%Y-%m-%d")

    inv_exp_idx = rng.choice(df_cards.index, size=20, replace=False)
    for i in inv_exp_idx:
        iss_dt = pd.Timestamp(df_cards.at[i, "issue_date"])
        df_cards.at[i, "expiry_date"] = (iss_dt - pd.Timedelta(days=int(rng.integers(30, 200)))).strftime("%Y-%m-%d")
    manifest.append(
        {
            "issue_type": "invalid_date_order",
            "table_name": "fact_transactions,dim_cards",
            "rows_injected": 50,
            "notes": "30 settlement_date < transaction_date + 20 expiry_date < issue_date",
        }
    )

    # 7. Impossible numeric values (negative amounts, invalid zeros, extreme spikes, negative limits)
    num_pool = rng.choice(df_txn.index, size=70, replace=False)
    neg_amt_idx = num_pool[:35]
    zero_amt_idx = num_pool[35:55]
    spike_amt_idx = num_pool[55:70]
    df_txn.loc[neg_amt_idx, "amount"] = -1.0 * df_txn.loc[neg_amt_idx, "amount"].abs()
    df_txn.loc[zero_amt_idx, "amount"] = 0.0
    df_txn.loc[spike_amt_idx, "amount"] = rng.uniform(550000.0, 950000.0, size=15).round(2)

    neg_lim_idx = rng.choice(df_ch.index, size=20, replace=False)
    df_ch.loc[neg_lim_idx, "credit_limit"] = -1.0 * df_ch.loc[neg_lim_idx, "credit_limit"].abs()
    manifest.append(
        {
            "issue_type": "impossible_numeric_values",
            "table_name": "fact_transactions,dim_cardholders",
            "rows_injected": 90,
            "notes": "35 negative amounts + 20 zero amounts + 15 >$500k impossible spikes + 20 negative credit_limit",
        }
    )

    # 8. Orphan foreign keys
    orphan_txn_idx = rng.choice(df_txn.index, size=25, replace=False)
    for k, i in enumerate(orphan_txn_idx):
        if k < 15:
            df_txn.at[i, "merchant_id"] = "MER_9999"
        else:
            df_txn.at[i, "card_id"] = "CRD_99999"
    orphan_alt_idx = rng.choice(df_alerts.index, size=15, replace=False)
    df_alerts.loc[orphan_alt_idx, "transaction_id"] = "TXN_999999"
    manifest.append(
        {
            "issue_type": "orphan_foreign_keys",
            "table_name": "fact_transactions,fact_fraud_alerts",
            "rows_injected": 40,
            "notes": "15 MER_9999 + 10 CRD_99999 in fact_transactions + 15 TXN_999999 in fact_fraud_alerts",
        }
    )

    # 9. Inconsistent flag encodings (Y/N/True/False/yes/1/0)
    flag_ch_idx = rng.choice(df_ch.index, size=60, replace=False)
    for i in flag_ch_idx:
        val = str(df_ch.at[i, "kyc_verified_flag"])
        df_ch.at[i, "kyc_verified_flag"] = rng.choice(["Y", "True", "yes"]) if val == "1" else rng.choice(["N", "False", "no"])

    flag_m_idx = rng.choice(df_merch.index, size=40, replace=False)
    for i in flag_m_idx:
        val = str(df_merch.at[i, "is_online_merchant"])
        df_merch.at[i, "is_online_merchant"] = rng.choice(["Y", "True"]) if val == "1" else rng.choice(["N", "False"])

    flag_tx_idx = rng.choice(df_txn.index, size=80, replace=False)
    for i in flag_tx_idx:
        val = str(df_txn.at[i, "is_international"])
        df_txn.at[i, "is_international"] = rng.choice(["Y", "True", "yes"]) if val == "1" else rng.choice(["N", "False", "no"])
    manifest.append(
        {
            "issue_type": "inconsistent_flag_encodings",
            "table_name": "dim_cardholders,dim_merchants,fact_transactions",
            "rows_injected": 180,
            "notes": "60 kyc_verified_flag + 40 is_online_merchant + 80 is_international mixed Y/N/True/False/yes/no",
        }
    )

    df_manifest = pd.DataFrame(manifest)
    return df_ch, df_cards, df_merch, df_txn, df_alerts, df_manifest


def main() -> None:
    """Orchestrate generation of all raw tables and manifest."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    rng = set_seeds(SEED)
    print(f"Generating synthetic dataset with SEED={SEED}...")

    df_ch = generate_dim_cardholders(rng)
    df_cards = generate_dim_cards(rng, df_ch)
    df_merch = generate_dim_merchants(rng)
    df_chan = generate_dim_channels()
    df_txn, df_alerts = generate_transactions_and_alerts(rng, df_ch, df_cards, df_merch, df_chan)

    df_ch, df_cards, df_merch, df_txn, df_alerts, df_manifest = inject_quality_issues(
        rng, df_ch, df_cards, df_merch, df_txn, df_alerts
    )

    df_ch.to_csv(RAW_DIR / "dim_cardholders.csv", index=False)
    df_cards.to_csv(RAW_DIR / "dim_cards.csv", index=False)
    df_merch.to_csv(RAW_DIR / "dim_merchants.csv", index=False)
    df_chan.to_csv(RAW_DIR / "dim_channels.csv", index=False)
    df_txn.to_csv(RAW_DIR / "fact_transactions.csv", index=False)
    df_alerts.to_csv(RAW_DIR / "fact_fraud_alerts.csv", index=False)
    df_manifest.to_csv(REPORTS_DIR / "injected_issues_manifest.csv", index=False)

    print("Raw CSVs generated successfully:")
    for name, frame in [
        ("dim_cardholders.csv", df_ch),
        ("dim_cards.csv", df_cards),
        ("dim_merchants.csv", df_merch),
        ("dim_channels.csv", df_chan),
        ("fact_transactions.csv", df_txn),
        ("fact_fraud_alerts.csv", df_alerts),
    ]:
        print(f"  - {name}: {len(frame):,} rows")
    print(f"Manifest saved to {REPORTS_DIR / 'injected_issues_manifest.csv'}")


if __name__ == "__main__":
    main()
