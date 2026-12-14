"""
Interactive Streamlit Web Dashboard:
Credit Card Transaction and Fraud Pattern Analysis (ApexPay Card Services)
Reads cleaned relational CSVs from data/clean/ using relative paths.
"""

from pathlib import Path
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(
    page_title="ApexPay | Credit Card Fraud Analytics",
    page_icon="💳",
    layout="wide",
    initial_sidebar_state="expanded",
)

BASE_DIR = Path(__file__).resolve().parent.parent
CLEAN_DIR = BASE_DIR / "data" / "clean"
REPORTS_DIR = BASE_DIR / "reports"


@st.cache_data
def load_clean_data():
    """Load enriched cleaned transactions and fraud alerts from data/clean/."""
    enriched_path = CLEAN_DIR / "fact_transactions_enriched.csv"
    if enriched_path.exists():
        df = pd.read_csv(enriched_path)
    else:
        # Fallback: assemble directly from normalized clean star-schema CSVs
        txn = pd.read_csv(CLEAN_DIR / "fact_transactions.csv")
        ch = pd.read_csv(CLEAN_DIR / "dim_cardholders.csv")
        cards = pd.read_csv(CLEAN_DIR / "dim_cards.csv")
        merch = pd.read_csv(CLEAN_DIR / "dim_merchants.csv")
        chan = pd.read_csv(CLEAN_DIR / "dim_channels.csv")
        dt = pd.read_csv(CLEAN_DIR / "dim_date.csv")
        df = (
            txn.merge(ch, on="cardholder_id", how="left")
            .merge(cards[["card_id", "card_network", "card_tier", "card_type"]], on="card_id", how="left")
            .merge(merch, on="merchant_id", how="left")
            .merge(chan, on="channel_id", how="left")
            .merge(dt, left_on="transaction_date", right_on="full_date", how="left")
        )
        df["txn_hour"] = pd.to_datetime(df["transaction_timestamp"]).dt.hour
        df["is_midnight_window"] = df["txn_hour"].between(0, 4).astype(int)
        df["any_rule_flagged"] = 0

    df["transaction_date_dt"] = pd.to_datetime(df["transaction_date"])
    alerts = pd.read_csv(CLEAN_DIR / "fact_fraud_alerts.csv")
    dq_log = pd.read_csv(REPORTS_DIR / "data_quality_log.csv") if (REPORTS_DIR / "data_quality_log.csv").exists() else pd.DataFrame()
    return df, alerts, dq_log


def safe_pct(num: float, den: float) -> float:
    return (float(num) * 100.0 / float(den)) if den else 0.0


def build_dynamic_insights(df_f: pd.DataFrame) -> list:
    """Compute data-driven insight strings strictly from the active filtered dataframe."""
    total_n = len(df_f)
    fraud_n = int(df_f["is_fraud"].sum())
    fraud_rate = safe_pct(fraud_n, total_n)
    fraud_val = float(df_f.loc[df_f["is_fraud"] == 1, "amount"].sum())
    total_val = float(df_f["amount"].sum())
    val_rate = safe_pct(fraud_val, total_val)

    insights = [
        f"**Portfolio Exposure:** Across **{total_n:,}** filtered transactions totaling **${total_val:,.2f}**, **{fraud_n:,}** are confirmed fraud (**{fraud_rate:.2f}%** of volume, **${fraud_val:,.2f}** or **{val_rate:.2f}%** of value)."
    ]

    # Top category by fraud rate
    cat_grp = df_f.groupby("merchant_category").agg(n=("transaction_id", "count"), f=("is_fraud", "sum")).reset_index()
    cat_grp["rate"] = cat_grp["f"] * 100.0 / cat_grp["n"].replace(0, np.nan)
    top_cat = cat_grp.sort_values(["rate", "f"], ascending=False).iloc[0]
    insights.append(
        f"**Highest-Risk Category:** **{top_cat['merchant_category']}** leads the current selection with a **{top_cat['rate']:.2f}%** fraud rate ({int(top_cat['f']):,} fraud out of {int(top_cat['n']):,} transactions)."
    )

    # Midnight vs daytime comparison
    mid_df = df_f[df_f["is_midnight_window"] == 1]
    day_df = df_f[df_f["is_midnight_window"] == 0]
    if len(mid_df) > 0 and len(day_df) > 0:
        mid_r = safe_pct(mid_df["is_fraud"].sum(), len(mid_df))
        day_r = safe_pct(day_df["is_fraud"].sum(), len(day_df))
        insights.append(
            f"**Midnight Risk Elevation (00:00–04:59):** Off-hour transactions exhibit a **{mid_r:.2f}%** fraud rate ({len(mid_df):,} txns) compared to **{day_r:.2f}%** during daytime/evening hours."
        )

    # Rule engine precision & recall on filtered slice
    if "any_rule_flagged" in df_f.columns:
        flagged_n = int(df_f["any_rule_flagged"].sum())
        tp = int(((df_f["any_rule_flagged"] == 1) & (df_f["is_fraud"] == 1)).sum())
        prec = safe_pct(tp, flagged_n)
        rec = safe_pct(tp, fraud_n)
        insights.append(
            f"**Rule Engine Benchmark:** Combined detection rules flag **{flagged_n:,}** transactions ({safe_pct(flagged_n, total_n):.2f}% of slice), achieving **{rec:.1f}% Recall** and **{prec:.1f}% Precision** against labelled fraud."
        )

    return insights


def main():
    df, alerts, dq_log = load_clean_data()

    st.title("💳 Credit Card Transaction & Fraud Pattern Analytics")
    st.caption(
        "Data Source: **ApexPay Card Services (100% Synthetic Relational Dataset, 2024–2025)** — "
        "Analytical decision-support tool only; not for automated individual credit or enforcement decisions."
    )

    # ------------------------------------------------------------------
    # Sidebar Navigation & Multi-Dimensional Filters
    # ------------------------------------------------------------------
    st.sidebar.header("Navigation")
    section = st.sidebar.radio(
        "Select View",
        ["Overview", "Fraud Drivers & Rules", "Segments & Geography", "Data Explorer & Quality"],
    )

    st.sidebar.markdown("---")
    st.sidebar.header("Filters")

    min_d = df["transaction_date_dt"].min().date()
    max_d = df["transaction_date_dt"].max().date()
    date_range = st.sidebar.date_input("Transaction Date Range", value=(min_d, max_d), min_value=min_d, max_value=max_d)

    if isinstance(date_range, tuple) and len(date_range) == 2:
        start_dt, end_dt = pd.Timestamp(date_range[0]), pd.Timestamp(date_range[1])
    else:
        start_dt, end_dt = pd.Timestamp(min_d), pd.Timestamp(max_d)

    all_cats = sorted(df["merchant_category"].dropna().unique().tolist())
    sel_cats = st.sidebar.multiselect("Merchant Category", all_cats, default=all_cats)

    all_channels = sorted(df["channel_name"].dropna().unique().tolist())
    sel_channels = st.sidebar.multiselect("Payment Channel", all_channels, default=all_channels)

    all_segments = sorted(df["customer_segment"].dropna().unique().tolist())
    sel_segments = st.sidebar.multiselect("Customer Segment", all_segments, default=all_segments)

    all_regions = sorted(df["merchant_region"].dropna().unique().tolist())
    sel_regions = st.sidebar.multiselect("Merchant Region", all_regions, default=all_regions)

    all_networks = sorted(df["card_network"].dropna().unique().tolist())
    sel_networks = st.sidebar.multiselect("Card Network", all_networks, default=all_networks)

    df_f = df[
        (df["transaction_date_dt"] >= start_dt)
        & (df["transaction_date_dt"] <= end_dt)
        & (df["merchant_category"].isin(sel_cats))
        & (df["channel_name"].isin(sel_channels))
        & (df["customer_segment"].isin(sel_segments))
        & (df["merchant_region"].isin(sel_regions))
        & (df["card_network"].isin(sel_networks))
    ].copy()

    # Empty filter guard
    if df_f.empty:
        st.warning("No transactions match the current filter combination. Please broaden your sidebar selections.")
        st.stop()

    # ------------------------------------------------------------------
    # Top 4 Dynamic KPI Cards (Shown across Overview/Drivers/Segments)
    # ------------------------------------------------------------------
    total_txns = len(df_f)
    total_spend = float(df_f["amount"].sum())
    fraud_cnt = int(df_f["is_fraud"].sum())
    fraud_rate = safe_pct(fraud_cnt, total_txns)
    fraud_amt = float(df_f.loc[df_f["is_fraud"] == 1, "amount"].sum())
    avg_ticket = float(df_f["amount"].mean())

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Transactions", f"{total_txns:,}", f"Spend: ${total_spend:,.0f}")
    c2.metric("Confirmed Fraud Count", f"{fraud_cnt:,}", f"Avg Ticket: ${avg_ticket:,.2f}")
    c3.metric("Fraud Rate (%)", f"{fraud_rate:.2f}%", f"{safe_pct(fraud_amt, total_spend):.2f}% of value")
    c4.metric("Fraud Value Exposure", f"${fraud_amt:,.2f}", f"{int(df_f['any_rule_flagged'].sum()):,} Rule-Flagged")

    # ------------------------------------------------------------------
    # Section 1: Overview
    # ------------------------------------------------------------------
    if section == "Overview":
        st.subheader("Monthly Volume & Fraud Rate Trend")
        monthly = (
            df_f.groupby("year_month")
            .agg(total_txns=("transaction_id", "count"), fraud_cnt=("is_fraud", "sum"), fraud_usd=("amount", lambda s: s[df_f.loc[s.index, "is_fraud"] == 1].sum()))
            .reset_index()
            .sort_values("year_month")
        )
        monthly["fraud_rate_pct"] = monthly["fraud_cnt"] * 100.0 / monthly["total_txns"].replace(0, np.nan)

        fig_trend = go.Figure()
        fig_trend.add_trace(go.Bar(x=monthly["year_month"], y=monthly["total_txns"], name="Total Transactions", marker_color="#9BBBD4", yaxis="y1"))
        fig_trend.add_trace(go.Scatter(x=monthly["year_month"], y=monthly["fraud_rate_pct"], name="Fraud Rate (%)", mode="lines+markers", line=dict(color="#C0392B", width=3), yaxis="y2"))
        fig_trend.update_layout(
            xaxis_title="Month (YYYY-MM)",
            yaxis=dict(title="Transaction Count"),
            yaxis2=dict(title="Fraud Rate (%)", overlaying="y", side="right"),
            legend=dict(orientation="h", y=1.12),
            height=400,
        )
        st.plotly_chart(fig_trend, width="stretch")

        col_a, col_b = st.columns(2)
        with col_a:
            cat_df = df_f.groupby("merchant_category").agg(txns=("transaction_id", "count"), fraud=("is_fraud", "sum")).reset_index()
            cat_df["fraud_rate_pct"] = (cat_df["fraud"] * 100.0 / cat_df["txns"]).round(2)
            cat_df = cat_df.sort_values("fraud_rate_pct", ascending=True)
            fig_cat = px.bar(
                cat_df, x="fraud_rate_pct", y="merchant_category", orientation="h",
                title="Fraud Rate (%) by Merchant Category", color="fraud_rate_pct",
                color_continuous_scale="Reds", labels={"fraud_rate_pct": "Fraud Rate (%)", "merchant_category": ""},
            )
            st.plotly_chart(fig_cat, width="stretch")

        with col_b:
            chan_df = df_f.groupby("channel_name").agg(txns=("transaction_id", "count"), fraud=("is_fraud", "sum")).reset_index()
            chan_df["fraud_rate_pct"] = (chan_df["fraud"] * 100.0 / chan_df["txns"]).round(2)
            chan_df = chan_df.sort_values("fraud_rate_pct", ascending=True)
            fig_chan = px.bar(
                chan_df, x="fraud_rate_pct", y="channel_name", orientation="h",
                title="Fraud Rate (%) by Payment Channel", color="fraud_rate_pct",
                color_continuous_scale="Blues", labels={"fraud_rate_pct": "Fraud Rate (%)", "channel_name": ""},
            )
            st.plotly_chart(fig_chan, width="stretch")

        st.subheader("Dynamic Key Insights (Computed from Filtered Selection)")
        for ins in build_dynamic_insights(df_f):
            st.markdown(f"- {ins}")

    # ------------------------------------------------------------------
    # Section 2: Fraud Drivers & Rules
    # ------------------------------------------------------------------
    elif section == "Fraud Drivers & Rules":
        st.subheader("Rule-Based Fraud Flagging vs. Labelled Fraud")
        rule_cols = {
            "Rule 1: High-Amount Outlier": "rule_high_amount_outlier",
            "Rule 2: Velocity Burst": "rule_velocity_burst",
            "Rule 3: Midnight CNP/Intl": "rule_midnight_cnp_crossborder",
            "Rule 4: High-Risk Utilization": "rule_high_risk_utilization",
            "Combined Multi-Rule Engine": "any_rule_flagged",
        }
        rule_rows = []
        for label, col in rule_cols.items():
            if col not in df_f.columns:
                continue
            pred = df_f[col]
            tp = int(((pred == 1) & (df_f["is_fraud"] == 1)).sum())
            fp = int(((pred == 1) & (df_f["is_fraud"] == 0)).sum())
            fn = int(((pred == 0) & (df_f["is_fraud"] == 1)).sum())
            prec = safe_pct(tp, tp + fp)
            rec = safe_pct(tp, tp + fn)
            f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
            rule_rows.append({
                "Rule": label, "Flagged": tp + fp, "True Positives": tp,
                "False Positives": fp, "Precision (%)": round(prec, 2),
                "Recall (%)": round(rec, 2), "F1-Score (%)": round(f1, 2),
            })
        rule_df = pd.DataFrame(rule_rows)
        st.dataframe(rule_df, width="stretch", hide_index=True)

        col1, col2 = st.columns(2)
        with col1:
            melted = rule_df.melt(id_vars="Rule", value_vars=["Precision (%)", "Recall (%)", "F1-Score (%)"], var_name="Metric", value_name="Score")
            fig_rules = px.bar(melted, x="Rule", y="Score", color="Metric", barmode="group", title="Rule Precision, Recall & F1 Comparison")
            st.plotly_chart(fig_rules, width="stretch")

        with col2:
            df_f["hour_band"] = pd.cut(df_f["txn_hour"], bins=[-1, 4, 11, 17, 23], labels=["Midnight (00-04)", "Morning (05-11)", "Afternoon (12-17)", "Evening (18-23)"])
            df_f["intl_label"] = np.where(df_f["is_international"] == 1, "Cross-Border", "Domestic")
            heat = df_f.groupby(["hour_band", "intl_label"], observed=False)["is_fraud"].mean().mul(100).reset_index()
            heat_piv = heat.pivot(index="hour_band", columns="intl_label", values="is_fraud")
            fig_heat = px.imshow(heat_piv, text_auto=".2f", color_continuous_scale="YlOrRd", title="Fraud Rate (%) by Time Window & Geography")
            st.plotly_chart(fig_heat, width="stretch")

        st.subheader("Dynamic Driver Insights")
        for ins in build_dynamic_insights(df_f):
            st.markdown(f"- {ins}")

    # ------------------------------------------------------------------
    # Section 3: Segments & Geography
    # ------------------------------------------------------------------
    elif section == "Segments & Geography":
        col1, col2 = st.columns(2)
        with col1:
            reg_df = df_f.groupby("merchant_region").agg(txns=("transaction_id", "count"), fraud=("is_fraud", "sum"), fraud_usd=("amount", lambda s: s[df_f.loc[s.index, "is_fraud"] == 1].sum())).reset_index()
            reg_df["fraud_rate_pct"] = (reg_df["fraud"] * 100.0 / reg_df["txns"]).round(2)
            fig_reg = px.bar(reg_df.sort_values("fraud_rate_pct", ascending=False), x="merchant_region", y="fraud_rate_pct", color="fraud_usd", title="Fraud Rate (%) & Loss Exposure by Region", color_continuous_scale="OrRd")
            st.plotly_chart(fig_reg, width="stretch")

        with col2:
            seg_cs = df_f.groupby(["customer_segment", "credit_score_band"]).agg(txns=("transaction_id", "count"), fraud=("is_fraud", "sum")).reset_index()
            seg_cs["fraud_rate_pct"] = (seg_cs["fraud"] * 100.0 / seg_cs["txns"]).round(2)
            fig_seg = px.bar(seg_cs, x="customer_segment", y="fraud_rate_pct", color="credit_score_band", barmode="group", title="Fraud Rate (%) by Segment & Credit Score Band")
            st.plotly_chart(fig_seg, width="stretch")

        fig_box = px.box(
            df_f.assign(Outcome=np.where(df_f["is_fraud"] == 1, "Fraud", "Legitimate")),
            x="Outcome", y="amount", color="Outcome", log_y=True,
            title="Transaction Amount Distribution (Log Scale) by Fraud Outcome",
            color_discrete_map={"Legitimate": "#1F4E78", "Fraud": "#C0392B"},
        )
        st.plotly_chart(fig_box, width="stretch")

        st.subheader("Dynamic Segment Insights")
        for ins in build_dynamic_insights(df_f):
            st.markdown(f"- {ins}")

    # ------------------------------------------------------------------
    # Section 4: Data Explorer & Quality
    # ------------------------------------------------------------------
    else:
        st.subheader("Filtered Transactions Table")
        display_cols = [
            "transaction_id", "transaction_timestamp", "card_id", "customer_segment",
            "merchant_name", "merchant_category", "merchant_region", "channel_name",
            "amount", "is_international", "transaction_status", "is_fraud",
            "fraud_type", "any_rule_flagged",
        ]
        avail_cols = [c for c in display_cols if c in df_f.columns]
        st.dataframe(df_f[avail_cols].head(500), width="stretch", hide_index=True)

        csv_bytes = df_f[avail_cols].to_csv(index=False).encode("utf-8")
        st.download_button(
            label="⬇️ Download Filtered Transactions CSV",
            data=csv_bytes,
            file_name="apexpay_filtered_transactions.csv",
            mime="text/csv",
        )

        if not dq_log.empty:
            st.subheader("Data Cleaning & Quality Audit Log")
            st.dataframe(dq_log, width="stretch", hide_index=True)

        st.subheader("Fraud Alerts Sample")
        st.dataframe(alerts.head(200), width="stretch", hide_index=True)


if __name__ == "__main__":
    main()
