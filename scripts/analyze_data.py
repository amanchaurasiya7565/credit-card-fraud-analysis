"""
Python Exploratory Analysis, Rule-Based Fraud Flagging, KPI Computation,
Fairness Audit, Stretch ML Baseline, and Chart Generation.
Reads cleaned CSVs from data/clean/ only.
Outputs:
  - data/clean/fact_transactions_enriched.csv
  - reports/kpis.json
  - reports/charts/*.png (8 publication-ready charts)
"""

import json
from pathlib import Path
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

warnings.filterwarnings("ignore", category=FutureWarning)

BASE_DIR = Path(__file__).resolve().parent.parent
CLEAN_DIR = BASE_DIR / "data" / "clean"
REPORTS_DIR = BASE_DIR / "reports"
CHARTS_DIR = REPORTS_DIR / "charts"

SEED = 42
sns.set_theme(style="whitegrid", context="notebook")
PALETTE_PRIMARY = "#1F4E78"
PALETTE_ACCENT = "#C0392B"
PALETTE_TEAL = "#16A085"
PALETTE_AMBER = "#D68910"


def safe_pct(num: float, den: float) -> float:
    """Compute percentage safely without ZeroDivisionError."""
    if den is None or den == 0:
        return 0.0
    return round(float(num) * 100.0 / float(den), 4)


def compute_sliding_velocity(df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute per-card sliding-window transaction counts (10m and 30m) and
    elapsed minutes since prior transaction across midnight boundaries.
    """
    df = df.sort_values(["card_id", "ts_parsed", "transaction_id"]).reset_index(drop=True)
    prev_ts = df.groupby("card_id")["ts_parsed"].shift(1)
    df["mins_since_prev_txn"] = ((df["ts_parsed"] - prev_ts).dt.total_seconds() / 60.0).round(2)

    # Midnight rollover indicator: consecutive txns on same card within 30m across midnight
    df["is_midnight_rollover"] = (
        prev_ts.notna()
        & (df["ts_parsed"].dt.date > prev_ts.dt.date)
        & (df["mins_since_prev_txn"] <= 30.0)
    ).astype(int)

    # Exact sliding window counts using numpy timestamps (fast & handles midnight seamlessly)
    ts_ns = df["ts_parsed"].values.astype("datetime64[s]").astype(np.int64)
    card_codes = df["card_id"].values
    n = len(df)
    cnt_10m = np.ones(n, dtype=int)
    cnt_30m = np.ones(n, dtype=int)

    start = 0
    while start < n:
        c = card_codes[start]
        end = start + 1
        while end < n and card_codes[end] == c:
            end += 1
        if end - start > 1:
            t_slice = ts_ns[start:end]
            for j in range(end - start):
                t_cur = t_slice[j]
                # Look back while within window
                k = j - 1
                c10 = 1
                c30 = 1
                while k >= 0 and (t_cur - t_slice[k]) <= 1800:
                    c30 += 1
                    if (t_cur - t_slice[k]) <= 600:
                        c10 += 1
                    k -= 1
                cnt_10m[start + j] = c10
                cnt_30m[start + j] = c30
        start = end

    df["txns_in_10m"] = cnt_10m
    df["txns_in_30m"] = cnt_30m
    return df


def apply_fraud_rules(df: pd.DataFrame) -> pd.DataFrame:
    """Apply 4 domain fraud detection rules and composite flagging metrics."""
    holder_avg = df.groupby("cardholder_id")["amount"].transform("mean")
    df["holder_avg_amount"] = holder_avg.round(2)
    df["credit_utilization_ratio"] = (df["amount"] / df["credit_limit"].replace(0, np.nan)).fillna(0.0).round(4)

    # Statistical Z-score outlier check for amount
    amt_mean = df["amount"].mean()
    amt_std = df["amount"].std()
    df["amount_zscore"] = ((df["amount"] - amt_mean) / amt_std).round(3)

    df["txn_hour"] = df["ts_parsed"].dt.hour
    df["is_midnight_window"] = df["txn_hour"].between(0, 4).astype(int)

    # Rule 1: High-Amount Statistical Outlier
    df["rule_high_amount_outlier"] = (
        (df["amount"] > 1200.0) | (df["amount"] > 3.0 * df["holder_avg_amount"])
    ).astype(int)

    # Rule 2: Velocity Burst Check
    df["rule_velocity_burst"] = (
        (df["txns_in_10m"] >= 2) | (df["txns_in_30m"] >= 3)
    ).astype(int)

    # Rule 3: Midnight Window + Card-Not-Present or Cross-Border
    df["rule_midnight_cnp_crossborder"] = (
        (df["is_midnight_window"] == 1)
        & ((df["is_card_present"] == 0) | (df["is_international"] == 1))
    ).astype(int)

    # Rule 4: High-Risk Merchant + High Credit Utilization (>=20%)
    df["rule_high_risk_utilization"] = (
        (df["merchant_risk_tier"] == "High") & (df["credit_utilization_ratio"] >= 0.20)
    ).astype(int)

    rule_cols = [
        "rule_high_amount_outlier",
        "rule_velocity_burst",
        "rule_midnight_cnp_crossborder",
        "rule_high_risk_utilization",
    ]
    df["rule_trigger_count"] = df[rule_cols].sum(axis=1)
    df["any_rule_flagged"] = (df["rule_trigger_count"] >= 1).astype(int)
    return df


def evaluate_binary_rule(y_true: pd.Series, y_pred: pd.Series, label: str) -> dict:
    """Compute confusion matrix, Precision, Recall, F1, and FPR for a flag."""
    tp = int(((y_pred == 1) & (y_true == 1)).sum())
    fp = int(((y_pred == 1) & (y_true == 0)).sum())
    fn = int(((y_pred == 0) & (y_true == 1)).sum())
    tn = int(((y_pred == 0) & (y_true == 0)).sum())
    flagged = tp + fp
    actual_fraud = tp + fn
    actual_legit = tn + fp

    prec = safe_pct(tp, flagged)
    rec = safe_pct(tp, actual_fraud)
    fpr = safe_pct(fp, actual_legit)
    f1 = round((2 * prec * rec) / (prec + rec), 4) if (prec + rec) > 0 else 0.0
    return {
        "rule": label,
        "flagged_count": flagged,
        "true_positives": tp,
        "false_positives": fp,
        "false_negatives": fn,
        "true_negatives": tn,
        "precision_pct": round(prec, 2),
        "recall_pct": round(rec, 2),
        "f1_score_pct": round(f1, 2),
        "false_positive_rate_pct": round(fpr, 2),
    }


def run_ml_baseline(df: pd.DataFrame):
    """
    Stretch Goal: Train class-balanced scikit-learn Logistic Regression and Random Forest
    on transaction features to inspect synthetic-data fraud associations.
    """
    features_num = ["amount", "distance_from_home_km", "credit_limit", "credit_utilization_ratio", "txns_in_30m", "txn_hour", "is_international", "is_card_present", "is_midnight_window"]
    features_cat = ["merchant_category", "merchant_risk_tier", "channel_name", "customer_segment", "card_tier"]

    X = df[features_num + features_cat].copy()
    y = df["is_fraud"].astype(int)

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.25, stratify=y, random_state=SEED
    )

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", StandardScaler(), features_num),
            ("cat", OneHotEncoder(handle_unknown="ignore"), features_cat),
        ]
    )

    lr_pipe = Pipeline([
        ("prep", preprocessor),
        ("clf", LogisticRegression(class_weight="balanced", max_iter=1000, random_state=SEED)),
    ])
    rf_pipe = Pipeline([
        ("prep", preprocessor),
        ("clf", RandomForestClassifier(n_estimators=160, max_depth=10, class_weight="balanced_subsample", random_state=SEED, n_jobs=-1)),
    ])

    lr_pipe.fit(X_train, y_train)
    rf_pipe.fit(X_train, y_train)

    results = {}
    pr_curves = {}
    for name, pipe in [("logistic_regression", lr_pipe), ("random_forest", rf_pipe)]:
        probs = pipe.predict_proba(X_test)[:, 1]
        preds = (probs >= 0.50).astype(int)
        prec_curve, rec_curve, _ = precision_recall_curve(y_test, probs)
        pr_curves[name] = (rec_curve, prec_curve, average_precision_score(y_test, probs))
        results[name] = {
            "precision_pct": round(float(precision_score(y_test, preds, zero_division=0)) * 100, 2),
            "recall_pct": round(float(recall_score(y_test, preds, zero_division=0)) * 100, 2),
            "f1_score_pct": round(float(f1_score(y_test, preds, zero_division=0)) * 100, 2),
            "roc_auc": round(float(roc_auc_score(y_test, probs)), 4),
            "pr_auc": round(float(average_precision_score(y_test, probs)), 4),
        }

    # Extract top feature importances from Random Forest
    ohe_names = rf_pipe.named_steps["prep"].named_transformers_["cat"].get_feature_names_out(features_cat).tolist()
    all_feat_names = features_num + ohe_names
    importances = rf_pipe.named_steps["clf"].feature_importances_
    top_idx = np.argsort(importances)[::-1][:10]
    top_features = [
        {"feature": all_feat_names[i], "importance": round(float(importances[i]), 4)}
        for i in top_idx
    ]
    results["top_10_features_rf"] = top_features
    results["disclaimer"] = (
        "Stretch ML baseline describes patterns in synthetic data only; "
        "it must NOT be used to make automated credit or enforcement decisions about real individuals."
    )
    return results, pr_curves, top_features


def generate_charts(df: pd.DataFrame, rule_evals: list, pr_curves: dict, top_features: list) -> None:
    """Generate 8 analytical charts saved to reports/charts/."""
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Monthly Transaction Volume & Fraud Rate Trend
    monthly = (
        df.groupby("year_month")
        .agg(total_txns=("transaction_id", "count"), fraud_count=("is_fraud", "sum"))
        .reset_index()
        .sort_values("year_month")
    )
    monthly["fraud_rate_pct"] = monthly["fraud_count"] * 100.0 / monthly["total_txns"]

    fig, ax1 = plt.subplots(figsize=(12, 5.2))
    ax1.bar(monthly["year_month"], monthly["total_txns"], color="#B9D0E5", edgecolor=PALETTE_PRIMARY, label="Total Transactions")
    ax1.set_ylabel("Total Transactions", color=PALETTE_PRIMARY, fontweight="bold")
    ax1.tick_params(axis="x", rotation=45)
    ax1.set_xlabel("Month (YYYY-MM)")

    ax2 = ax1.twinx()
    ax2.plot(monthly["year_month"], monthly["fraud_rate_pct"], color=PALETTE_ACCENT, marker="o", linewidth=2.3, label="Fraud Rate (%)")
    ax2.set_ylabel("Fraud Rate (%)", color=PALETTE_ACCENT, fontweight="bold")
    ax2.set_ylim(0, max(monthly["fraud_rate_pct"].max() * 1.25, 4.0))

    plt.title("Monthly Transaction Volume vs. Fraud Rate (%) — 24-Month Horizon (2024–2025)", fontsize=13, fontweight="bold", pad=12)
    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc="upper left")
    plt.tight_layout()
    plt.savefig(CHARTS_DIR / "01_monthly_volume_and_fraud_rate_trend.png", dpi=150)
    plt.close()

    # 2. Distribution by Merchant Category (Volume & Fraud Exposure)
    cat_df = (
        df.groupby("merchant_category")
        .agg(total_txns=("transaction_id", "count"), fraud_count=("is_fraud", "sum"), fraud_usd=("amount", lambda s: s[df.loc[s.index, "is_fraud"] == 1].sum()))
        .reset_index()
    )
    cat_df["fraud_rate_pct"] = cat_df["fraud_count"] * 100.0 / cat_df["total_txns"]
    cat_df = cat_df.sort_values("fraud_rate_pct", ascending=True)

    fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(13, 5.5), sharey=True)
    ax_l.barh(cat_df["merchant_category"], cat_df["total_txns"], color=PALETTE_PRIMARY)
    ax_l.set_title("Transaction Volume by Merchant Category", fontweight="bold")
    ax_l.set_xlabel("Transaction Count")

    ax_r.barh(cat_df["merchant_category"], cat_df["fraud_rate_pct"], color=PALETTE_ACCENT)
    ax_r.set_title("Fraud Rate (%) by Merchant Category", fontweight="bold")
    ax_r.set_xlabel("Fraud Rate (%)")
    for idx, val in enumerate(cat_df["fraud_rate_pct"]):
        ax_r.text(val + 0.08, idx, f"{val:.2f}%", va="center", fontsize=9)
    plt.suptitle("Merchant Category Footprint: Spend Volume vs. Fraud Concentration", fontsize=13, fontweight="bold")
    plt.tight_layout()
    plt.savefig(CHARTS_DIR / "02_distribution_by_merchant_category.png", dpi=150)
    plt.close()

    # 3. Fraud Rate by Payment Channel & Customer Segment
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.2))
    chan_df = df.groupby("channel_name").agg(txns=("transaction_id", "count"), fraud=("is_fraud", "sum")).reset_index()
    chan_df["rate"] = chan_df["fraud"] * 100.0 / chan_df["txns"]
    chan_df = chan_df.sort_values("rate", ascending=False)
    sns.barplot(data=chan_df, x="rate", y="channel_name", ax=ax1, color=PALETTE_ACCENT)
    ax1.set_title("Fraud Rate (%) by Payment Channel", fontweight="bold")
    ax1.set_xlabel("Fraud Rate (%)")
    ax1.set_ylabel("")
    for p in ax1.patches:
        ax1.annotate(f"{p.get_width():.2f}%", (p.get_width() + 0.08, p.get_y() + p.get_height() / 2), va="center", fontsize=9)

    seg_df = df.groupby("customer_segment").agg(txns=("transaction_id", "count"), fraud=("is_fraud", "sum")).reset_index()
    seg_df["rate"] = seg_df["fraud"] * 100.0 / seg_df["txns"]
    seg_df = seg_df.sort_values("rate", ascending=False)
    sns.barplot(data=seg_df, x="rate", y="customer_segment", ax=ax2, color=PALETTE_PRIMARY)
    ax2.set_title("Fraud Rate (%) by Customer Segment", fontweight="bold")
    ax2.set_xlabel("Fraud Rate (%)")
    ax2.set_ylabel("")
    for p in ax2.patches:
        ax2.annotate(f"{p.get_width():.2f}%", (p.get_width() + 0.05, p.get_y() + p.get_height() / 2), va="center", fontsize=9)

    plt.suptitle("Channel & Customer Segment Fraud Rate Breakdown", fontsize=13, fontweight="bold")
    plt.tight_layout()
    plt.savefig(CHARTS_DIR / "03_fraud_rate_by_channel_and_segment.png", dpi=150)
    plt.close()

    # 4. Transaction Amount Distribution Split by Fraud Outcome (Log Scale + Boxplot)
    df["outcome_label"] = np.where(df["is_fraud"] == 1, "Fraud", "Legitimate")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.5, 5))
    sns.histplot(data=df, x="amount", hue="outcome_label", bins=45, log_scale=True, stat="density", common_norm=False, palette={"Legitimate": PALETTE_PRIMARY, "Fraud": PALETTE_ACCENT}, ax=ax1, alpha=0.55)
    ax1.set_title("Log-Scale Spend Density: Fraud vs. Legitimate", fontweight="bold")
    ax1.set_xlabel("Transaction Amount (USD, log scale)")

    sns.boxplot(data=df, x="outcome_label", y="amount", palette={"Legitimate": PALETTE_PRIMARY, "Fraud": PALETTE_ACCENT}, ax=ax2, showfliers=False)
    ax2.set_title("Ticket Size Distribution (Outliers Hidden for Clarity)", fontweight="bold")
    ax2.set_xlabel("Transaction Outcome")
    ax2.set_ylabel("Transaction Amount (USD)")
    plt.suptitle("Monetary Distribution Comparison by Fraud Label", fontsize=13, fontweight="bold")
    plt.tight_layout()
    plt.savefig(CHARTS_DIR / "04_amount_distribution_by_outcome.png", dpi=150)
    plt.close()

    # 5. Top 10 Highest-Risk vs. Bottom 10 Lowest-Risk Merchants (min 25 txns)
    m_stats = (
        df.groupby(["merchant_name", "merchant_category"])
        .agg(txns=("transaction_id", "count"), fraud=("is_fraud", "sum"))
        .reset_index()
    )
    m_stats = m_stats[m_stats["txns"] >= 25].copy()
    m_stats["fraud_rate_pct"] = m_stats["fraud"] * 100.0 / m_stats["txns"]
    top10 = m_stats.sort_values(["fraud_rate_pct", "fraud"], ascending=[False, False]).head(10)
    bot10 = m_stats.sort_values(["fraud_rate_pct", "txns"], ascending=[True, False]).head(10)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.5))
    ax1.barh(top10["merchant_name"][::-1], top10["fraud_rate_pct"][::-1], color=PALETTE_ACCENT)
    ax1.set_title("Top 10 Highest-Risk Merchants (>=25 Txns)", fontweight="bold")
    ax1.set_xlabel("Fraud Rate (%)")
    for idx, val in enumerate(top10["fraud_rate_pct"][::-1]):
        ax1.text(val + 0.15, idx, f"{val:.1f}%", va="center", fontsize=8.5)

    ax2.barh(bot10["merchant_name"][::-1], bot10["fraud_rate_pct"][::-1], color=PALETTE_TEAL)
    ax2.set_title("Bottom 10 Lowest-Risk Merchants (>=25 Txns)", fontweight="bold")
    ax2.set_xlabel("Fraud Rate (%)")
    ax2.set_xlim(0, max(top10["fraud_rate_pct"].max() * 0.4, 2.0))
    for idx, val in enumerate(bot10["fraud_rate_pct"][::-1]):
        ax2.text(val + 0.05, idx, f"{val:.2f}%", va="center", fontsize=8.5)

    plt.suptitle("Merchant-Level Risk Extremes (Minimum 25 Transactions)", fontsize=13, fontweight="bold")
    plt.tight_layout()
    plt.savefig(CHARTS_DIR / "05_top_bottom_merchants_ranking.png", dpi=150)
    plt.close()

    # 6. Two-Dimension Driver Heatmap (Hour Window x Channel/Intl) + Numeric Correlations
    df["hour_band"] = pd.cut(df["txn_hour"], bins=[-1, 4, 11, 17, 23], labels=["Midnight (00-04)", "Morning (05-11)", "Afternoon (12-17)", "Evening (18-23)"])
    df["geo_cp_mode"] = np.where(
        df["is_international"] == 1,
        "Cross-Border",
        np.where(df["is_card_present"] == 1, "Domestic Card-Present", "Domestic Card-Not-Present"),
    )
    heat = df.pivot_table(index="hour_band", columns="geo_cp_mode", values="is_fraud", aggfunc="mean", observed=False) * 100.0

    corr_cols = ["is_fraud", "amount", "is_international", "is_card_present", "is_midnight_window", "credit_utilization_ratio", "txns_in_30m", "distance_from_home_km"]
    corr_mat = df[corr_cols].corr()

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.4))
    sns.heatmap(heat, annot=True, fmt=".2f", cmap="YlOrRd", ax=ax1, cbar_kws={"label": "Fraud Rate (%)"})
    ax1.set_title("Fraud Rate (%) Heatmap: Hour Window vs. Channel/Geo", fontweight="bold")
    ax1.set_xlabel("Geography & Channel Mode")
    ax1.set_ylabel("Time of Day")

    sns.heatmap(corr_mat, annot=True, fmt=".2f", cmap="coolwarm", center=0, ax=ax2)
    ax2.set_title("Feature Correlation Matrix with Fraud Flag", fontweight="bold")
    plt.suptitle("Fraud Driver Interactions & Correlation Structure", fontsize=13, fontweight="bold")
    plt.tight_layout()
    plt.savefig(CHARTS_DIR / "06_driver_relationship_heatmap.png", dpi=150)
    plt.close()

    # 7. Flagged vs. Labelled Fraud: Rule Precision, Recall & F1 Comparison
    eval_df = pd.DataFrame(rule_evals)
    melted = eval_df.melt(id_vars="rule", value_vars=["precision_pct", "recall_pct", "f1_score_pct"], var_name="Metric", value_name="Score (%)")
    metric_map = {"precision_pct": "Precision (%)", "recall_pct": "Recall (%)", "f1_score_pct": "F1-Score (%)"}
    melted["Metric"] = melted["Metric"].map(metric_map)

    fig, ax = plt.subplots(figsize=(11.5, 5.2))
    sns.barplot(data=melted, x="rule", y="Score (%)", hue="Metric", palette=[PALETTE_PRIMARY, PALETTE_ACCENT, PALETTE_TEAL], ax=ax)
    ax.set_title("Rule-Based Fraud Detection Performance vs. Ground-Truth Labels", fontsize=13, fontweight="bold")
    ax.set_xlabel("Fraud Detection Rule / Engine")
    ax.set_ylabel("Percentage (%)")
    ax.tick_params(axis="x", rotation=15)
    for p in ax.patches:
        h = p.get_height()
        if h > 0:
            ax.annotate(f"{h:.1f}%", (p.get_x() + p.get_width() / 2, h + 0.8), ha="center", fontsize=8)
    plt.tight_layout()
    plt.savefig(CHARTS_DIR / "07_rule_precision_recall_comparison.png", dpi=150)
    plt.close()

    # 8. Stretch ML Baseline: Precision-Recall Curve & Top Feature Importances
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5))
    for name, (rec_c, prec_c, ap) in pr_curves.items():
        ax1.plot(rec_c, prec_c, linewidth=2, label=f"{name.replace('_', ' ').title()} (PR-AUC={ap:.3f})")
    ax1.set_title("Precision-Recall Curve (Imbalanced Fraud Test Set)", fontweight="bold")
    ax1.set_xlabel("Recall")
    ax1.set_ylabel("Precision")
    ax1.legend(loc="upper right")

    tf_df = pd.DataFrame(top_features).iloc[::-1]
    ax2.barh(tf_df["feature"], tf_df["importance"], color=PALETTE_AMBER)
    ax2.set_title("Top 10 Random Forest Feature Importances (Synthetic)", fontweight="bold")
    ax2.set_xlabel("Gini Importance")
    plt.suptitle("Stretch ML Baseline Evaluation (Synthetic Data Associations Only)", fontsize=13, fontweight="bold")
    plt.tight_layout()
    plt.savefig(CHARTS_DIR / "08_ml_feature_importance_and_pr_curve.png", dpi=150)
    plt.close()


def main() -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)

    # Load cleaned tables only
    df_ch = pd.read_csv(CLEAN_DIR / "dim_cardholders.csv")
    df_cards = pd.read_csv(CLEAN_DIR / "dim_cards.csv")
    df_merch = pd.read_csv(CLEAN_DIR / "dim_merchants.csv")
    df_chan = pd.read_csv(CLEAN_DIR / "dim_channels.csv")
    df_date = pd.read_csv(CLEAN_DIR / "dim_date.csv")
    df_txn = pd.read_csv(CLEAN_DIR / "fact_transactions.csv")
    df_alerts = pd.read_csv(CLEAN_DIR / "fact_fraud_alerts.csv")

    df_txn["ts_parsed"] = pd.to_datetime(df_txn["transaction_timestamp"])

    # Merge star schema dimensions for unified analytics
    df = (
        df_txn.merge(df_ch, on="cardholder_id", how="left")
        .merge(df_cards[["card_id", "card_network", "card_tier", "card_type", "card_status"]], on="card_id", how="left")
        .merge(df_merch, on="merchant_id", how="left")
        .merge(df_chan, on="channel_id", how="left")
        .merge(df_date, left_on="transaction_date", right_on="full_date", how="left")
    )

    df = compute_sliding_velocity(df)
    df = apply_fraud_rules(df)

    # Save enriched table for Power BI & Streamlit
    drop_helper = ["ts_parsed", "full_date"]
    df.drop(columns=[c for c in drop_helper if c in df.columns]).to_csv(
        CLEAN_DIR / "fact_transactions_enriched.csv", index=False
    )

    # Evaluate rules against labelled fraud
    rule_evals = [
        evaluate_binary_rule(df["is_fraud"], df["rule_high_amount_outlier"], "Rule 1: High-Amount Outlier"),
        evaluate_binary_rule(df["is_fraud"], df["rule_velocity_burst"], "Rule 2: Velocity Burst"),
        evaluate_binary_rule(df["is_fraud"], df["rule_midnight_cnp_crossborder"], "Rule 3: Midnight CNP/Intl"),
        evaluate_binary_rule(df["is_fraud"], df["rule_high_risk_utilization"], "Rule 4: High-Risk Utilization"),
        evaluate_binary_rule(df["is_fraud"], df["any_rule_flagged"], "Combined Multi-Rule Engine"),
    ]

    # Compute Core KPIs with strict denominator checks
    total_txns = int(len(df))
    total_amt = round(float(df["amount"].sum()), 2)
    fraud_cnt = int(df["is_fraud"].sum())
    legit_cnt = total_txns - fraud_cnt
    fraud_amt = round(float(df.loc[df["is_fraud"] == 1, "amount"].sum()), 2)
    avg_amt = round(float(df["amount"].mean()), 2)
    med_amt = round(float(df["amount"].median()), 2)
    avg_fraud_amt = round(float(df.loc[df["is_fraud"] == 1, "amount"].mean()), 2) if fraud_cnt > 0 else 0.0
    avg_legit_amt = round(float(df.loc[df["is_fraud"] == 0, "amount"].mean()), 2) if legit_cnt > 0 else 0.0
    med_fraud_amt = round(float(df.loc[df["is_fraud"] == 1, "amount"].median()), 2) if fraud_cnt > 0 else 0.0
    med_legit_amt = round(float(df.loc[df["is_fraud"] == 0, "amount"].median()), 2) if legit_cnt > 0 else 0.0

    # Share of top merchant category by transaction count and by fraud loss
    cat_counts = df["merchant_category"].value_counts()
    top_cat_name = str(cat_counts.index[0])
    top_cat_share_pct = round(safe_pct(cat_counts.iloc[0], total_txns), 2)

    cat_fraud_usd = df[df["is_fraud"] == 1].groupby("merchant_category")["amount"].sum().sort_values(ascending=False)
    top_fraud_cat_name = str(cat_fraud_usd.index[0])
    top_fraud_cat_share_pct = round(safe_pct(cat_fraud_usd.iloc[0], fraud_amt), 2)

    # Monthly trend & MoM changes
    monthly = (
        df.groupby("year_month")
        .agg(total_txns=("transaction_id", "count"), total_usd=("amount", "sum"), fraud_cnt=("is_fraud", "sum"), fraud_usd=("amount", lambda s: s[df.loc[s.index, "is_fraud"] == 1].sum()))
        .reset_index()
        .sort_values("year_month")
    )
    monthly["fraud_rate_pct"] = (monthly["fraud_cnt"] * 100.0 / monthly["total_txns"]).round(3)
    monthly["mom_txn_change_pct"] = (monthly["total_txns"].pct_change() * 100.0).round(2)
    monthly["mom_fraud_change_pct"] = (monthly["fraud_cnt"].pct_change() * 100.0).round(2)

    latest_row = monthly.iloc[-1]
    peak_fraud_month = monthly.sort_values("fraud_cnt", ascending=False).iloc[0]

    # Alert recovery KPI (excluding legitimately NULL Under_Investigation/False_Positive denominators)
    settled_alerts = df_alerts.merge(df_txn[["transaction_id", "dispute_amount", "is_fraud"]], on="transaction_id", how="left")
    confirmed_alerts = settled_alerts[(settled_alerts["alert_status"].isin(["Confirmed_Fraud", "Escalated"])) & (settled_alerts["dispute_amount"].notna())]
    total_disputed_usd = round(float(confirmed_alerts["dispute_amount"].sum()), 2)
    total_recovered_usd = round(float(confirmed_alerts["recovery_amount"].fillna(0.0).sum()), 2)

    # Midnight rollover edge-case diagnostics
    midnight_rollovers = int(df["is_midnight_rollover"].sum())
    midnight_window_txns = int((df["is_midnight_window"] == 1).sum())
    midnight_window_fraud = int(df.loc[df["is_midnight_window"] == 1, "is_fraud"].sum())

    # Fairness audit across gender and age_group (aggregate parity check only)
    fairness = {}
    for col in ["gender", "age_group"]:
        grp = (
            df.groupby(col)
            .apply(
                lambda g: pd.Series(
                    {
                        "txns": int(len(g)),
                        "actual_fraud_rate_pct": round(safe_pct(g["is_fraud"].sum(), len(g)), 2),
                        "rule_flag_rate_pct": round(safe_pct(g["any_rule_flagged"].sum(), len(g)), 2),
                        "false_positive_rate_pct": round(
                            safe_pct(((g["any_rule_flagged"] == 1) & (g["is_fraud"] == 0)).sum(), (g["is_fraud"] == 0).sum()),
                            2,
                        ),
                    }
                ),
                include_groups=False,
            )
            .reset_index()
        )
        fairness[col] = grp.to_dict(orient="records")

    # Stretch ML Baseline
    ml_results, pr_curves, top_features = run_ml_baseline(df)

    # Generate 8 static charts
    generate_charts(df, rule_evals, pr_curves, top_features)

    combined_eval = rule_evals[-1]
    kpis = {
        "metadata": {
            "organization": "ApexPay Card Services (Synthetic)",
            "period": "2024-01-01 to 2025-12-31 (24 months)",
            "seed": SEED,
        },
        "core_kpis": {
            "total_transactions": total_txns,
            "total_amount_usd": total_amt,
            "confirmed_fraud_count": fraud_cnt,
            "legitimate_count": legit_cnt,
            "fraud_rate_pct": round(safe_pct(fraud_cnt, total_txns), 3),
            "fraud_amount_usd": fraud_amt,
            "fraud_value_rate_pct": round(safe_pct(fraud_amt, total_amt), 3),
            "avg_amount_usd": avg_amt,
            "median_amount_usd": med_amt,
            "avg_amount_fraud_usd": avg_fraud_amt,
            "median_amount_fraud_usd": med_fraud_amt,
            "avg_amount_legit_usd": avg_legit_amt,
            "median_amount_legit_usd": med_legit_amt,
            "top_volume_category": top_cat_name,
            "top_volume_category_share_pct": top_cat_share_pct,
            "top_fraud_loss_category": top_fraud_cat_name,
            "top_fraud_loss_category_share_pct": top_fraud_cat_share_pct,
            "latest_month": str(latest_row["year_month"]),
            "mom_latest_txn_change_pct": float(latest_row["mom_txn_change_pct"]),
            "mom_latest_fraud_change_pct": float(latest_row["mom_fraud_change_pct"]),
            "peak_fraud_month": str(peak_fraud_month["year_month"]),
            "peak_fraud_month_count": int(peak_fraud_month["fraud_cnt"]),
            "rule_flag_rate_pct": round(safe_pct(combined_eval["flagged_count"], total_txns), 2),
            "combined_precision_pct": combined_eval["precision_pct"],
            "combined_recall_pct": combined_eval["recall_pct"],
            "combined_f1_pct": combined_eval["f1_score_pct"],
            "combined_fpr_pct": combined_eval["false_positive_rate_pct"],
            "total_disputed_confirmed_usd": total_disputed_usd,
            "total_recovered_usd": total_recovered_usd,
            "net_recovery_rate_pct": round(safe_pct(total_recovered_usd, total_disputed_usd), 2),
            "midnight_window_txns": midnight_window_txns,
            "midnight_window_fraud_rate_pct": round(safe_pct(midnight_window_fraud, midnight_window_txns), 2),
            "midnight_rollover_burst_events": midnight_rollovers,
        },
        "rule_evaluations": rule_evals,
        "monthly_trend": monthly.fillna(0).to_dict(orient="records"),
        "fairness_audit": fairness,
        "ml_baseline": ml_results,
    }

    with open(REPORTS_DIR / "kpis.json", "w", encoding="utf-8") as f:
        json.dump(kpis, f, indent=2)

    print("Analysis complete!")
    print(f"  Total Clean Transactions: {total_txns:,}")
    print(f"  Confirmed Fraud Count:    {fraud_cnt:,} ({kpis['core_kpis']['fraud_rate_pct']}%)")
    print(f"  Combined Rule Flagged:    {combined_eval['flagged_count']:,} | Precision={combined_eval['precision_pct']}% | Recall={combined_eval['recall_pct']}%")
    print(f"  KPIs saved to {REPORTS_DIR / 'kpis.json'}")
    print(f"  Charts saved to {CHARTS_DIR}")


if __name__ == "__main__":
    main()
