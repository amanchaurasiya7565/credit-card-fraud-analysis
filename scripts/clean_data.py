"""
Automated Data Cleaning & Quality Audit Pipeline.
Reads raw CSVs from data/raw/, applies documented cleaning and deduplication rules,
preserves legitimate operational NULLs, enforces referential integrity, writes cleaned
CSVs + dim_date.csv to data/clean/, and produces reports/data_quality_log.csv and
reports/data_quality_summary.json.
"""

import json
from pathlib import Path
import numpy as np
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"
CLEAN_DIR = BASE_DIR / "data" / "clean"
REPORTS_DIR = BASE_DIR / "reports"

VALID_MERCHANT_CATEGORIES = {
    "grocery": "Grocery",
    "fuel & gas": "Fuel & Gas",
    "utilities & telecom": "Utilities & Telecom",
    "healthcare & pharmacy": "Healthcare & Pharmacy",
    "dining & restaurants": "Dining & Restaurants",
    "dining & resturants": "Dining & Restaurants",
    "e-commerce retail": "E-Commerce Retail",
    "travel & airlines": "Travel & Airlines",
    "electronics & gadgets": "Electronics & Gadgets",
    "electroncs & gadgets": "Electronics & Gadgets",
    "gaming & digital goods": "Gaming & Digital Goods",
    "luxury & jewelry": "Luxury & Jewelry",
}

VALID_SEGMENTS = {
    "mass market": "Mass Market",
    "mass_market": "Mass Market",
    "affluent": "Affluent",
    "student": "Student",
    "small business": "Small Business",
    "small_business": "Small Business",
    "premium": "Premium",
}

VALID_TXN_STATUSES = {"Approved", "Declined", "Pending", "Reversed"}
VALID_CARD_NETWORKS = {"Visa", "Mastercard", "Amex"}
MAX_VALID_AMOUNT = 100000.0


def standardize_flag(series: pd.Series):
    """Normalize mixed boolean encodings (Y/N/True/False/yes/no/1/0) to int 0/1."""
    raw_str = series.astype(str).str.strip()
    non_standard_count = int((~raw_str.isin(["0", "1"])).sum())
    true_vals = {"1", "y", "yes", "true", "t"}
    cleaned = raw_str.str.lower().isin(true_vals).astype(int)
    return cleaned, non_standard_count


def parse_flexible_datetime(series: pd.Series):
    """Parse mixed ISO, DD/MM/YYYY, and MM-DD-YYYY timestamps into ISO YYYY-MM-DD HH:MM:SS."""
    raw_str = series.astype(str).str.strip()
    iso_mask = raw_str.str.match(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$", na=False)
    non_iso_count = int((~iso_mask).sum())

    parsed = pd.to_datetime(raw_str, format="%Y-%m-%d %H:%M:%S", errors="coerce")
    if parsed.isna().any():
        for fmt in ("%d/%m/%Y %H:%M:%S", "%m-%d-%Y %H:%M:%S", "%Y-%m-%d"):
            mask = parsed.isna()
            if not mask.any():
                break
            parsed.loc[mask] = pd.to_datetime(raw_str.loc[mask], format=fmt, errors="coerce")
    if parsed.isna().any():
        mask = parsed.isna()
        parsed.loc[mask] = pd.to_datetime(raw_str.loc[mask], errors="coerce")

    return parsed, non_iso_count


def parse_flexible_date(series: pd.Series):
    """Parse mixed YYYY-MM-DD, DD/MM/YYYY, MM-DD-YYYY, DD-Mon-YYYY dates."""
    raw_str = series.astype(str).str.strip()
    iso_mask = raw_str.str.match(r"^\d{4}-\d{2}-\d{2}$", na=False)
    non_iso_count = int((~iso_mask & (raw_str != "") & (raw_str != "nan")).sum())

    parsed = pd.to_datetime(raw_str, format="%Y-%m-%d", errors="coerce")
    for fmt in ("%d/%m/%Y", "%m-%d-%Y", "%d-%b-%Y"):
        mask = parsed.isna() & (raw_str != "") & (raw_str != "nan")
        if not mask.any():
            break
        parsed.loc[mask] = pd.to_datetime(raw_str.loc[mask], format=fmt, errors="coerce")
    return parsed, non_iso_count


def build_dim_date(start_date: str = "2024-01-01", end_date: str = "2025-12-31") -> pd.DataFrame:
    """Create role-playing DIM_DATE table covering the full analytical horizon."""
    dates = pd.date_range(start_date, end_date, freq="D")
    return pd.DataFrame(
        {
            "date_key": dates.strftime("%Y%m%d").astype(int),
            "full_date": dates.strftime("%Y-%m-%d"),
            "year": dates.year,
            "quarter": dates.year.astype(str) + "-Q" + dates.quarter.astype(str),
            "month_num": dates.month,
            "month_name": dates.strftime("%B"),
            "year_month": dates.strftime("%Y-%m"),
            "day_of_week": dates.strftime("%A"),
            "is_weekend": (dates.day_of_week >= 5).astype(int),
        }
    )


def main() -> None:
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Load raw tables
    raw_ch = pd.read_csv(RAW_DIR / "dim_cardholders.csv")
    raw_cards = pd.read_csv(RAW_DIR / "dim_cards.csv")
    raw_merch = pd.read_csv(RAW_DIR / "dim_merchants.csv")
    raw_chan = pd.read_csv(RAW_DIR / "dim_channels.csv")
    raw_txn = pd.read_csv(RAW_DIR / "fact_transactions.csv")
    raw_alerts = pd.read_csv(RAW_DIR / "fact_fraud_alerts.csv")

    raw_counts = {
        "dim_cardholders": len(raw_ch),
        "dim_cards": len(raw_cards),
        "dim_merchants": len(raw_merch),
        "dim_channels": len(raw_chan),
        "fact_transactions": len(raw_txn),
        "fact_fraud_alerts": len(raw_alerts),
    }
    raw_missing_total = int(
        raw_ch.isna().sum().sum()
        + raw_cards.isna().sum().sum()
        + raw_merch.isna().sum().sum()
        + raw_chan.isna().sum().sum()
        + raw_txn.isna().sum().sum()
        + raw_alerts.isna().sum().sum()
    )

    logs = []
    excluded_frames = []

    def log_issue(table_name: str, issue_type: str, rule_applied: str, rows_affected: int, action_taken: str):
        logs.append(
            {
                "table_name": table_name,
                "issue_type": issue_type,
                "rule_applied": rule_applied,
                "rows_affected": int(rows_affected),
                "action_taken": action_taken,
            }
        )

    # --------------------------------------------------------------------------
    # CLEAN DIM_CARDHOLDERS
    # --------------------------------------------------------------------------
    df_ch = raw_ch.copy()
    # Inconsistent customer_segment labels
    seg_clean = df_ch["customer_segment"].astype(str).str.strip().str.lower().map(VALID_SEGMENTS)
    seg_changed = int((seg_clean != df_ch["customer_segment"].astype(str)).sum())
    df_ch["customer_segment"] = seg_clean.fillna("Mass Market")
    log_issue("dim_cardholders", "inconsistent_category_labels", "Normalized customer_segment casing and underscores", seg_changed, "Corrected & Retained")

    # Missing credit_score_band -> 'Unknown' (kept separate from valid scores)
    miss_cs = int(df_ch["credit_score_band"].isna().sum())
    df_ch["credit_score_band"] = df_ch["credit_score_band"].fillna("Unknown")
    log_issue("dim_cardholders", "missing_non_key_values", "Imputed missing credit_score_band to 'Unknown'", miss_cs, "Corrected & Retained")

    # Negative credit_limit -> replace with customer_segment median
    neg_lim_mask = pd.to_numeric(df_ch["credit_limit"], errors="coerce") <= 0
    neg_lim_cnt = int(neg_lim_mask.sum())
    seg_medians = df_ch.loc[~neg_lim_mask].groupby("customer_segment")["credit_limit"].median()
    if neg_lim_cnt > 0:
        df_ch.loc[neg_lim_mask, "credit_limit"] = df_ch.loc[neg_lim_mask, "customer_segment"].map(seg_medians).round(-2)
    log_issue("dim_cardholders", "impossible_numeric_values", "Replaced negative/zero credit_limit with segment median", neg_lim_cnt, "Corrected & Retained")

    # Non-ISO account_open_date
    open_dt, open_non_iso = parse_flexible_date(df_ch["account_open_date"])
    df_ch["account_open_date"] = open_dt.dt.strftime("%Y-%m-%d")
    log_issue("dim_cardholders", "incorrect_date_formats", "Parsed mixed date strings to ISO YYYY-MM-DD", open_non_iso, "Corrected & Retained")

    # Inconsistent kyc_verified_flag
    df_ch["kyc_verified_flag"], kyc_cnt = standardize_flag(df_ch["kyc_verified_flag"])
    log_issue("dim_cardholders", "inconsistent_flag_encodings", "Standardized Y/N/True/False/yes/no to 1/0", kyc_cnt, "Corrected & Retained")

    # --------------------------------------------------------------------------
    # CLEAN DIM_CARDS
    # --------------------------------------------------------------------------
    df_cards = raw_cards.copy()
    inv_net_mask = ~df_cards["card_network"].isin(VALID_CARD_NETWORKS)
    inv_net_cnt = int(inv_net_mask.sum())
    df_cards.loc[inv_net_mask, "card_network"] = "Unknown"
    log_issue("dim_cards", "invalid_categorical_values", "Mapped invalid card_network codes to 'Unknown' to preserve card FK", inv_net_cnt, "Corrected & Retained")

    iss_dt, _ = parse_flexible_date(df_cards["issue_date"])
    exp_dt, _ = parse_flexible_date(df_cards["expiry_date"])
    bad_exp_mask = exp_dt < iss_dt
    bad_exp_cnt = int(bad_exp_mask.sum())
    if bad_exp_cnt > 0:
        exp_dt.loc[bad_exp_mask] = iss_dt.loc[bad_exp_mask] + pd.DateOffset(years=4)
    df_cards["issue_date"] = iss_dt.dt.strftime("%Y-%m-%d")
    df_cards["expiry_date"] = exp_dt.dt.strftime("%Y-%m-%d")
    log_issue("dim_cards", "invalid_date_order", "Corrected expiry_date < issue_date to issue_date + 4 years", bad_exp_cnt, "Corrected & Retained")

    # --------------------------------------------------------------------------
    # CLEAN DIM_MERCHANTS
    # --------------------------------------------------------------------------
    df_merch = raw_merch.copy()
    cat_norm = df_merch["merchant_category"].astype(str).str.strip().str.lower().map(VALID_MERCHANT_CATEGORIES)
    cat_changed = int((cat_norm != df_merch["merchant_category"].astype(str)).sum())
    df_merch["merchant_category"] = cat_norm.fillna("E-Commerce Retail")
    log_issue("dim_merchants", "inconsistent_category_labels", "Trimmed whitespace, fixed typos/casing in merchant_category", cat_changed, "Corrected & Retained")

    df_merch["is_online_merchant"], merch_flag_cnt = standardize_flag(df_merch["is_online_merchant"])
    log_issue("dim_merchants", "inconsistent_flag_encodings", "Standardized is_online_merchant flags to 1/0", merch_flag_cnt, "Corrected & Retained")

    # --------------------------------------------------------------------------
    # CLEAN DIM_CHANNELS
    # --------------------------------------------------------------------------
    df_chan = raw_chan.copy()
    df_chan["is_card_present"] = df_chan["is_card_present"].astype(int)

    # --------------------------------------------------------------------------
    # CLEAN FACT_TRANSACTIONS
    # --------------------------------------------------------------------------
    df_txn = raw_txn.copy()

    # Deduplicate by transaction_id (sort deterministically, keep first)
    df_txn = df_txn.sort_values(["transaction_id", "transaction_timestamp"], kind="mergesort")
    dup_txn_mask = df_txn.duplicated(subset=["transaction_id"], keep="first")
    dup_txn_cnt = int(dup_txn_mask.sum())
    if dup_txn_cnt > 0:
        ex = df_txn.loc[dup_txn_mask, ["transaction_id"]].copy()
        ex["table_name"] = "fact_transactions"
        ex["exclusion_reason"] = "Duplicate transaction_id (kept first chronological occurrence)"
        excluded_frames.append(ex.rename(columns={"transaction_id": "record_id"}))
        df_txn = df_txn.loc[~dup_txn_mask].copy()
    log_issue("fact_transactions", "duplicate_records", "Deduplicated by transaction_id keeping first occurrence", dup_txn_cnt, "Excluded duplicates")

    # Parse mixed timestamps and dates
    parsed_ts, ts_non_iso = parse_flexible_datetime(df_txn["transaction_timestamp"])
    df_txn["transaction_timestamp"] = parsed_ts.dt.strftime("%Y-%m-%d %H:%M:%S")
    df_txn["transaction_date"] = parsed_ts.dt.strftime("%Y-%m-%d")
    log_issue("fact_transactions", "incorrect_date_formats", "Normalized DD/MM/YYYY and MM-DD-YYYY timestamps to ISO", ts_non_iso, "Corrected & Retained")

    # Standardize is_international flag
    df_txn["is_international"], intl_flag_cnt = standardize_flag(df_txn["is_international"])
    log_issue("fact_transactions", "inconsistent_flag_encodings", "Standardized is_international mixed flags to 1/0", intl_flag_cnt, "Corrected & Retained")

    # Missing distance_from_home_km -> impute with group median by is_international (never zero-fill)
    miss_dist_mask = df_txn["distance_from_home_km"].isna()
    miss_dist_cnt = int(miss_dist_mask.sum())
    dist_medians = df_txn.groupby("is_international")["distance_from_home_km"].median()
    if miss_dist_cnt > 0:
        df_txn.loc[miss_dist_mask, "distance_from_home_km"] = (
            df_txn.loc[miss_dist_mask, "is_international"].map(dist_medians).round(1)
        )
    log_issue("fact_transactions", "missing_non_key_values", "Imputed missing distance_from_home_km using is_international median", miss_dist_cnt, "Corrected & Retained")

    # Invalid categorical transaction_status -> map invalid codes to 'Pending' and clear settlement_date
    inv_stat_mask = ~df_txn["transaction_status"].isin(VALID_TXN_STATUSES)
    inv_stat_cnt = int(inv_stat_mask.sum())
    if inv_stat_cnt > 0:
        df_txn.loc[inv_stat_mask, "transaction_status"] = "Pending"
        df_txn.loc[inv_stat_mask, "settlement_date"] = np.nan
    log_issue("fact_transactions", "invalid_categorical_values", "Mapped invalid transaction_status codes to 'Pending'", inv_stat_cnt, "Corrected & Retained")

    # Invalid date order: settlement_date < transaction_date
    tx_dt_only = pd.to_datetime(df_txn["transaction_date"], errors="coerce")
    settle_dt, _ = parse_flexible_date(df_txn["settlement_date"].fillna(""))
    bad_settle_mask = settle_dt.notna() & (settle_dt < tx_dt_only)
    bad_settle_cnt = int(bad_settle_mask.sum())
    if bad_settle_cnt > 0:
        settle_dt.loc[bad_settle_mask] = tx_dt_only.loc[bad_settle_mask] + pd.Timedelta(days=2)
    # Enforce legitimate NULLs for Declined / Pending
    legit_no_settle = df_txn["transaction_status"].isin(["Declined", "Pending"])
    settle_dt.loc[legit_no_settle] = pd.NaT
    df_txn["settlement_date"] = settle_dt.dt.strftime("%Y-%m-%d").fillna("")
    log_issue("fact_transactions", "invalid_date_order", "Fixed settlement_date < transaction_date (+2 days); kept Declined/Pending NULL", bad_settle_cnt, "Corrected & Retained")

    # Impossible numeric values in amount (<= 0 or > MAX_VALID_AMOUNT) -> exclude with reason
    df_txn["amount"] = pd.to_numeric(df_txn["amount"], errors="coerce")
    imp_amt_mask = df_txn["amount"].isna() | (df_txn["amount"] <= 0) | (df_txn["amount"] > MAX_VALID_AMOUNT)
    imp_amt_cnt = int(imp_amt_mask.sum())
    if imp_amt_cnt > 0:
        ex = df_txn.loc[imp_amt_mask, ["transaction_id"]].copy()
        ex["table_name"] = "fact_transactions"
        ex["exclusion_reason"] = "Impossible numeric amount (<= 0 or > $100,000)"
        excluded_frames.append(ex.rename(columns={"transaction_id": "record_id"}))
        df_txn = df_txn.loc[~imp_amt_mask].copy()
    log_issue("fact_transactions", "impossible_numeric_values", "Excluded negative, zero, and >$100k impossible transaction amounts", imp_amt_cnt, "Excluded invalid records")

    # Orphan foreign keys in fact_transactions
    valid_cards = set(df_cards["card_id"])
    valid_holders = set(df_ch["cardholder_id"])
    valid_merchants = set(df_merch["merchant_id"])
    valid_channels = set(df_chan["channel_id"])
    orphan_txn_mask = (
        ~df_txn["card_id"].isin(valid_cards)
        | ~df_txn["cardholder_id"].isin(valid_holders)
        | ~df_txn["merchant_id"].isin(valid_merchants)
        | ~df_txn["channel_id"].isin(valid_channels)
    )
    orphan_txn_cnt = int(orphan_txn_mask.sum())
    if orphan_txn_cnt > 0:
        ex = df_txn.loc[orphan_txn_mask, ["transaction_id"]].copy()
        ex["table_name"] = "fact_transactions"
        ex["exclusion_reason"] = "Orphan foreign key (card_id / merchant_id / cardholder_id / channel_id not found)"
        excluded_frames.append(ex.rename(columns={"transaction_id": "record_id"}))
        df_txn = df_txn.loc[~orphan_txn_mask].copy()
    log_issue("fact_transactions", "orphan_foreign_keys", "Excluded transactions failing dimension FK integrity", orphan_txn_cnt, "Excluded orphans")

    # --------------------------------------------------------------------------
    # CLEAN FACT_FRAUD_ALERTS
    # --------------------------------------------------------------------------
    df_alerts = raw_alerts.copy()
    df_alerts = df_alerts.sort_values(["alert_id", "alert_timestamp"], kind="mergesort")
    dup_alt_mask = df_alerts.duplicated(subset=["alert_id"], keep="first")
    dup_alt_cnt = int(dup_alt_mask.sum())
    if dup_alt_cnt > 0:
        ex = df_alerts.loc[dup_alt_mask, ["alert_id"]].copy()
        ex["table_name"] = "fact_fraud_alerts"
        ex["exclusion_reason"] = "Duplicate alert_id (kept first occurrence)"
        excluded_frames.append(ex.rename(columns={"alert_id": "record_id"}))
        df_alerts = df_alerts.loc[~dup_alt_mask].copy()
    log_issue("fact_fraud_alerts", "duplicate_records", "Deduplicated by alert_id keeping first occurrence", dup_alt_cnt, "Excluded duplicates")

    # Missing risk_score -> impute median by rule_triggered
    miss_risk_mask = df_alerts["risk_score"].isna()
    miss_risk_cnt = int(miss_risk_mask.sum())
    rule_medians = df_alerts.groupby("rule_triggered")["risk_score"].median()
    if miss_risk_cnt > 0:
        df_alerts.loc[miss_risk_mask, "risk_score"] = (
            df_alerts.loc[miss_risk_mask, "rule_triggered"].map(rule_medians).fillna(df_alerts["risk_score"].median()).round(1)
        )
    log_issue("fact_fraud_alerts", "missing_non_key_values", "Imputed missing risk_score with rule_triggered median", miss_risk_cnt, "Corrected & Retained")

    # Orphan alerts referencing missing or excluded transactions
    valid_txns = set(df_txn["transaction_id"])
    orphan_alt_mask = ~df_alerts["transaction_id"].isin(valid_txns)
    orphan_alt_cnt = int(orphan_alt_mask.sum())
    if orphan_alt_cnt > 0:
        ex = df_alerts.loc[orphan_alt_mask, ["alert_id"]].copy()
        ex["table_name"] = "fact_fraud_alerts"
        ex["exclusion_reason"] = "Orphan transaction_id (missing or excluded parent transaction)"
        excluded_frames.append(ex.rename(columns={"alert_id": "record_id"}))
        df_alerts = df_alerts.loc[~orphan_alt_mask].copy()
    log_issue("fact_fraud_alerts", "orphan_foreign_keys", "Removed alerts whose transaction_id is missing or excluded", orphan_alt_cnt, "Excluded orphans")

    # Verify legitimate operational NULLs preserved
    preserved_settle_nulls = int((df_txn["settlement_date"] == "").sum())
    preserved_dispute_nulls = int(df_txn["dispute_amount"].isna().sum())
    preserved_alert_dec_nulls = int(df_alerts["analyst_decision_date"].isna().sum())
    log_issue(
        "fact_transactions,fact_fraud_alerts",
        "legitimate_nulls_preserved",
        "Preserved empty settlement_date (Declined/Pending), dispute_amount (non-fraud/Pending), analyst_decision_date (Under_Investigation)",
        preserved_settle_nulls + preserved_dispute_nulls + preserved_alert_dec_nulls,
        "Retained as NULL",
    )

    # Sort cleaned transactions chronologically
    df_txn = df_txn.sort_values(["transaction_timestamp", "transaction_id"]).reset_index(drop=True)
    df_alerts = df_alerts.sort_values(["alert_timestamp", "alert_id"]).reset_index(drop=True)

    # Build DIM_DATE
    df_date = build_dim_date()

    # Save cleaned tables
    df_ch.to_csv(CLEAN_DIR / "dim_cardholders.csv", index=False)
    df_cards.to_csv(CLEAN_DIR / "dim_cards.csv", index=False)
    df_merch.to_csv(CLEAN_DIR / "dim_merchants.csv", index=False)
    df_chan.to_csv(CLEAN_DIR / "dim_channels.csv", index=False)
    df_date.to_csv(CLEAN_DIR / "dim_date.csv", index=False)
    df_txn.to_csv(CLEAN_DIR / "fact_transactions.csv", index=False)
    df_alerts.to_csv(CLEAN_DIR / "fact_fraud_alerts.csv", index=False)

    if excluded_frames:
        df_excluded = pd.concat(excluded_frames, ignore_index=True)
        df_excluded.to_csv(REPORTS_DIR / "excluded_records_audit.csv", index=False)

    df_log = pd.DataFrame(logs)
    df_log.to_csv(REPORTS_DIR / "data_quality_log.csv", index=False)

    clean_counts = {
        "dim_cardholders": len(df_ch),
        "dim_cards": len(df_cards),
        "dim_merchants": len(df_merch),
        "dim_channels": len(df_chan),
        "dim_date": len(df_date),
        "fact_transactions": len(df_txn),
        "fact_fraud_alerts": len(df_alerts),
    }

    summary = {
        "raw_row_counts": raw_counts,
        "clean_row_counts": clean_counts,
        "raw_missing_cells_total": raw_missing_total,
        "duplicates_removed": dup_txn_cnt + dup_alt_cnt,
        "records_excluded_total": dup_txn_cnt + dup_alt_cnt + imp_amt_cnt + orphan_txn_cnt + orphan_alt_cnt,
        "exclusion_breakdown": {
            "duplicate_transactions": dup_txn_cnt,
            "duplicate_alerts": dup_alt_cnt,
            "impossible_amounts": imp_amt_cnt,
            "orphan_transactions": orphan_txn_cnt,
            "orphan_alerts": orphan_alt_cnt,
        },
        "records_corrected_and_retained": (
            seg_changed + miss_cs + neg_lim_cnt + open_non_iso + kyc_cnt
            + inv_net_cnt + bad_exp_cnt + cat_changed + merch_flag_cnt
            + ts_non_iso + intl_flag_cnt + miss_dist_cnt + inv_stat_cnt
            + bad_settle_cnt + miss_risk_cnt
        ),
        "legitimate_nulls_preserved": {
            "settlement_date_declined_pending": preserved_settle_nulls,
            "dispute_amount_non_fraud_pending": preserved_dispute_nulls,
            "analyst_decision_date_under_investigation": preserved_alert_dec_nulls,
        },
    }
    with open(REPORTS_DIR / "data_quality_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print("Cleaning completed successfully.")
    print(f"  Raw fact_transactions:   {raw_counts['fact_transactions']:,}")
    print(f"  Clean fact_transactions: {clean_counts['fact_transactions']:,}")
    print(f"  Raw fact_fraud_alerts:   {raw_counts['fact_fraud_alerts']:,}")
    print(f"  Clean fact_fraud_alerts: {clean_counts['fact_fraud_alerts']:,}")
    print(f"  Quality log saved to {REPORTS_DIR / 'data_quality_log.csv'}")


if __name__ == "__main__":
    main()
