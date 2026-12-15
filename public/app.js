let ALL_TXNS = [];
let KPI_DATA = {};
let DQ_LOG = [];
let FILTERED = [];

const fmtInt = (n) => Number(n).toLocaleString("en-US");
const fmtUSD = (n) => "$" + Number(n).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const safePct = (num, den) => (den > 0 ? (num * 100.0) / den : 0);

async function init() {
  const [txnRes, kpiRes, dqRes] = await Promise.all([
    fetch("data/transactions_compact.json"),
    fetch("data/kpis.json"),
    fetch("data/dq_log.json"),
  ]);
  ALL_TXNS = await txnRes.json();
  KPI_DATA = await kpiRes.json();
  DQ_LOG = await dqRes.json();

  populateFilters();
  renderStaticSections();
  bindEvents();
  applyFilters();
}

function populateFilters() {
  const fillSelect = (id, key) => {
    const sel = document.getElementById(id);
    const vals = [...new Set(ALL_TXNS.map((r) => r[key]).filter(Boolean))].sort();
    vals.forEach((v) => {
      const opt = document.createElement("option");
      opt.value = v;
      opt.textContent = v;
      sel.appendChild(opt);
    });
  };
  fillSelect("catFilter", "cat");
  fillSelect("chanFilter", "chn");
  fillSelect("segFilter", "seg");
  fillSelect("regFilter", "reg");
  fillSelect("netFilter", "net");
}

function bindEvents() {
  document.querySelectorAll(".nav-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".nav-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      const tab = btn.dataset.tab;
      document.querySelectorAll(".tab-panel").forEach((p) => p.classList.add("hidden"));
      document.getElementById(`tab-${tab}`).classList.remove("hidden");
      window.dispatchEvent(new Event("resize"));
    });
  });

  ["startDate", "endDate", "catFilter", "chanFilter", "segFilter", "regFilter", "netFilter"].forEach((id) => {
    document.getElementById(id).addEventListener("change", applyFilters);
  });

  document.getElementById("resetFilters").addEventListener("click", () => {
    document.getElementById("startDate").value = "2024-01-01";
    document.getElementById("endDate").value = "2025-12-31";
    ["catFilter", "chanFilter", "segFilter", "regFilter", "netFilter"].forEach((id) => {
      document.getElementById(id).value = "ALL";
    });
    applyFilters();
  });

  document.getElementById("downloadCsv").addEventListener("click", downloadFilteredCsv);
}

function applyFilters() {
  const sDate = document.getElementById("startDate").value;
  const eDate = document.getElementById("endDate").value;
  const cat = document.getElementById("catFilter").value;
  const chn = document.getElementById("chanFilter").value;
  const seg = document.getElementById("segFilter").value;
  const reg = document.getElementById("regFilter").value;
  const net = document.getElementById("netFilter").value;

  FILTERED = ALL_TXNS.filter((r) => {
    if (sDate && r.dt < sDate) return false;
    if (eDate && r.dt > eDate) return false;
    if (cat !== "ALL" && r.cat !== cat) return false;
    if (chn !== "ALL" && r.chn !== chn) return false;
    if (seg !== "ALL" && r.seg !== seg) return false;
    if (reg !== "ALL" && r.reg !== reg) return false;
    if (net !== "ALL" && r.net !== net) return false;
    return true;
  });

  const warn = document.getElementById("emptyWarning");
  const kpiGrid = document.getElementById("kpiGrid");
  if (FILTERED.length === 0) {
    warn.classList.remove("hidden");
    kpiGrid.classList.add("hidden");
    return;
  }
  warn.classList.add("hidden");
  kpiGrid.classList.remove("hidden");

  updateKPIs();
  renderOverviewCharts();
  renderDriversSection();
  renderSegmentsSection();
  renderExplorerTable();
}

function updateKPIs() {
  const n = FILTERED.length;
  let spend = 0;
  let fraudCnt = 0;
  let fraudAmt = 0;
  let flaggedCnt = 0;
  for (const r of FILTERED) {
    spend += r.amt;
    if (r.fraud === 1) {
      fraudCnt += 1;
      fraudAmt += r.amt;
    }
    if (r.flag === 1) flaggedCnt += 1;
  }
  const fRate = safePct(fraudCnt, n);
  const vRate = safePct(fraudAmt, spend);
  const avgTkt = n > 0 ? spend / n : 0;

  document.getElementById("kpiTxns").textContent = fmtInt(n);
  document.getElementById("kpiSpend").textContent = `Spend: ${fmtUSD(spend)}`;
  document.getElementById("kpiFraud").textContent = fmtInt(fraudCnt);
  document.getElementById("kpiAvg").textContent = `Avg Ticket: ${fmtUSD(avgTkt)}`;
  document.getElementById("kpiRate").textContent = `${fRate.toFixed(2)}%`;
  document.getElementById("kpiValRate").textContent = `${vRate.toFixed(2)}% of value`;
  document.getElementById("kpiFraudAmt").textContent = fmtUSD(fraudAmt);
  document.getElementById("kpiFlagged").textContent = `${fmtInt(flaggedCnt)} Rule-Flagged`;
}

function groupFraud(rows, keyFn) {
  const map = new Map();
  for (const r of rows) {
    const k = keyFn(r);
    if (!map.has(k)) map.set(k, { key: k, txns: 0, fraud: 0, spend: 0, fraudUsd: 0 });
    const g = map.get(k);
    g.txns += 1;
    g.spend += r.amt;
    if (r.fraud === 1) {
      g.fraud += 1;
      g.fraudUsd += r.amt;
    }
  }
  return [...map.values()].map((g) => ({
    ...g,
    rate: safePct(g.fraud, g.txns),
  }));
}

function renderOverviewCharts() {
  // 1. Monthly Trend
  const monthly = groupFraud(FILTERED, (r) => r.ym).sort((a, b) => a.key.localeCompare(b.key));
  Plotly.newPlot(
    "chartTrend",
    [
      { x: monthly.map((m) => m.key), y: monthly.map((m) => m.txns), type: "bar", name: "Total Transactions", marker: { color: "#9BBBD4" } },
      { x: monthly.map((m) => m.key), y: monthly.map((m) => m.rate), type: "scatter", mode: "lines+markers", name: "Fraud Rate (%)", yaxis: "y2", line: { color: "#C0392B", width: 3 } },
    ],
    {
      margin: { t: 25, r: 55, b: 60, l: 55 },
      xaxis: { tickangle: -35 },
      yaxis: { title: "Transaction Count" },
      yaxis2: { title: "Fraud Rate (%)", overlaying: "y", side: "right" },
      legend: { orientation: "h", y: 1.12 },
    },
    { responsive: true }
  );

  // 2. Category
  const cats = groupFraud(FILTERED, (r) => r.cat).sort((a, b) => a.rate - b.rate);
  Plotly.newPlot(
    "chartCategory",
    [{ x: cats.map((c) => c.rate), y: cats.map((c) => c.key), type: "bar", orientation: "h", marker: { color: "#C0392B" } }],
    { margin: { t: 20, r: 20, b: 40, l: 155 }, xaxis: { title: "Fraud Rate (%)" } },
    { responsive: true }
  );

  // 3. Channel
  const chans = groupFraud(FILTERED, (r) => r.chn).sort((a, b) => a.rate - b.rate);
  Plotly.newPlot(
    "chartChannel",
    [{ x: chans.map((c) => c.rate), y: chans.map((c) => c.key), type: "bar", orientation: "h", marker: { color: "#1F4E78" } }],
    { margin: { t: 20, r: 20, b: 40, l: 145 }, xaxis: { title: "Fraud Rate (%)" } },
    { responsive: true }
  );

  // 4. Dynamic insights
  const n = FILTERED.length;
  const fCnt = FILTERED.filter((r) => r.fraud === 1).length;
  const fUsd = FILTERED.reduce((s, r) => s + (r.fraud === 1 ? r.amt : 0), 0);
  const tUsd = FILTERED.reduce((s, r) => s + r.amt, 0);
  const topCat = [...cats].sort((a, b) => b.rate - a.rate)[0];
  const midRows = FILTERED.filter((r) => r.mid === 1);
  const dayRows = FILTERED.filter((r) => r.mid === 0);
  const midRate = safePct(midRows.filter((r) => r.fraud === 1).length, midRows.length);
  const dayRate = safePct(dayRows.filter((r) => r.fraud === 1).length, dayRows.length);
  const flaggedRows = FILTERED.filter((r) => r.flag === 1);
  const tp = flaggedRows.filter((r) => r.fraud === 1).length;

  const list = document.getElementById("insightsOverview");
  list.innerHTML = `
    <li><strong>Portfolio Exposure:</strong> Across <strong>${fmtInt(n)}</strong> filtered transactions totaling <strong>${fmtUSD(tUsd)}</strong>, <strong>${fmtInt(fCnt)}</strong> are confirmed fraud (<strong>${safePct(fCnt, n).toFixed(2)}%</strong> of volume, <strong>${fmtUSD(fUsd)}</strong> or <strong>${safePct(fUsd, tUsd).toFixed(2)}%</strong> of spend).</li>
    <li><strong>Highest-Risk Category:</strong> <strong>${topCat.key}</strong> leads the current selection at a <strong>${topCat.rate.toFixed(2)}%</strong> fraud rate (${fmtInt(topCat.fraud)} frauds out of ${fmtInt(topCat.txns)} transactions).</li>
    <li><strong>Midnight Risk Window (00:00–04:59):</strong> Off-hour authorizations record a <strong>${midRate.toFixed(2)}%</strong> fraud rate (${fmtInt(midRows.length)} txns) vs. <strong>${dayRate.toFixed(2)}%</strong> during daytime/evening hours.</li>
    <li><strong>Rule Engine Benchmark:</strong> Combined 4-rule detection flags <strong>${fmtInt(flaggedRows.length)}</strong> transactions (${safePct(flaggedRows.length, n).toFixed(2)}%), capturing <strong>${safePct(tp, fCnt).toFixed(1)}% Recall</strong> and <strong>${safePct(tp, flaggedRows.length).toFixed(1)}% Precision</strong>.</li>
  `;
}

function renderDriversSection() {
  const rules = [
    ["Rule 1: High-Amount Outlier", "r1"],
    ["Rule 2: Velocity Burst", "r2"],
    ["Rule 3: Midnight CNP/Intl", "r3"],
    ["Rule 4: High-Risk Utilization", "r4"],
    ["Combined Multi-Rule Engine", "flag"],
  ];

  const actualFraud = FILTERED.filter((r) => r.fraud === 1).length;
  const evals = rules.map(([label, key]) => {
    let tp = 0, fp = 0;
    for (const r of FILTERED) {
      if (r[key] === 1) {
        if (r.fraud === 1) tp += 1;
        else fp += 1;
      }
    }
    const prec = safePct(tp, tp + fp);
    const rec = safePct(tp, actualFraud);
    const f1 = prec + rec > 0 ? (2 * prec * rec) / (prec + rec) : 0;
    return { label, flagged: tp + fp, tp, fp, prec, rec, f1 };
  });

  const tbody = document.querySelector("#ruleTable tbody");
  tbody.innerHTML = evals
    .map(
      (e) => `<tr>
        <td><strong>${e.label}</strong></td>
        <td>${fmtInt(e.flagged)}</td>
        <td>${fmtInt(e.tp)}</td>
        <td>${fmtInt(e.fp)}</td>
        <td>${e.prec.toFixed(2)}%</td>
        <td>${e.rec.toFixed(2)}%</td>
        <td>${e.f1.toFixed(2)}%</td>
      </tr>`
    )
    .join("");

  Plotly.newPlot(
    "chartRules",
    [
      { x: evals.map((e) => e.label), y: evals.map((e) => e.prec), type: "bar", name: "Precision (%)", marker: { color: "#1F4E78" } },
      { x: evals.map((e) => e.label), y: evals.map((e) => e.rec), type: "bar", name: "Recall (%)", marker: { color: "#C0392B" } },
      { x: evals.map((e) => e.label), y: evals.map((e) => e.f1), type: "bar", name: "F1-Score (%)", marker: { color: "#16A085" } },
    ],
    { barmode: "group", margin: { t: 25, r: 20, b: 85, l: 45 }, yaxis: { title: "Percentage (%)" }, legend: { orientation: "h", y: 1.12 } },
    { responsive: true }
  );

  // Heatmap: Hour band x Domestic/Cross-Border
  const bands = ["Midnight (00-04)", "Morning (05-11)", "Afternoon (12-17)", "Evening (18-23)"];
  const geos = ["Domestic", "Cross-Border"];
  const z = bands.map((b) =>
    geos.map((g) => {
      const sub = FILTERED.filter((r) => {
        const hb = r.hr <= 4 ? bands[0] : r.hr <= 11 ? bands[1] : r.hr <= 17 ? bands[2] : bands[3];
        const geo = r.intl === 1 ? "Cross-Border" : "Domestic";
        return hb === b && geo === g;
      });
      return sub.length > 0 ? Number(safePct(sub.filter((x) => x.fraud === 1).length, sub.length).toFixed(2)) : 0;
    })
  );

  Plotly.newPlot(
    "chartHeatmap",
    [{ z, x: geos, y: bands, type: "heatmap", colorscale: "YlOrRd", text: z.map((row) => row.map((v) => `${v.toFixed(2)}%`)), texttemplate: "%{text}" }],
    { margin: { t: 25, r: 30, b: 50, l: 135 } },
    { responsive: true }
  );
}

function renderSegmentsSection() {
  const regs = groupFraud(FILTERED, (r) => r.reg).sort((a, b) => b.rate - a.rate);
  Plotly.newPlot(
    "chartRegion",
    [{ x: regs.map((r) => r.key), y: regs.map((r) => r.rate), type: "bar", marker: { color: "#C0392B" } }],
    { margin: { t: 20, r: 20, b: 55, l: 50 }, yaxis: { title: "Fraud Rate (%)" } },
    { responsive: true }
  );

  const segs = groupFraud(FILTERED, (r) => r.seg).sort((a, b) => b.rate - a.rate);
  Plotly.newPlot(
    "chartSegment",
    [{ x: segs.map((s) => s.key), y: segs.map((s) => s.rate), type: "bar", marker: { color: "#1F4E78" } }],
    { margin: { t: 20, r: 20, b: 55, l: 50 }, yaxis: { title: "Fraud Rate (%)" } },
    { responsive: true }
  );

  const legitAmt = FILTERED.filter((r) => r.fraud === 0).map((r) => r.amt);
  const fraudAmt = FILTERED.filter((r) => r.fraud === 1).map((r) => r.amt);
  Plotly.newPlot(
    "chartAmountBox",
    [
      { y: legitAmt, type: "box", name: "Legitimate", marker: { color: "#1F4E78" } },
      { y: fraudAmt, type: "box", name: "Fraud", marker: { color: "#C0392B" } },
    ],
    { margin: { t: 20, r: 20, b: 40, l: 60 }, yaxis: { title: "Amount (USD, Log Scale)", type: "log" } },
    { responsive: true }
  );
}

function renderExplorerTable() {
  const tbody = document.querySelector("#txnTable tbody");
  tbody.innerHTML = FILTERED.slice(0, 300)
    .map(
      (r) => `<tr>
        <td>${r.id}</td>
        <td>${r.ts}</td>
        <td>${r.seg}</td>
        <td>${r.cat}</td>
        <td>${r.reg}</td>
        <td>${r.chn}</td>
        <td>${fmtUSD(r.amt)}</td>
        <td>${r.status}</td>
        <td>${r.fraud === 1 ? '<span class="badge-fraud">Fraud</span>' : '<span class="badge-legit">Legit</span>'}</td>
        <td>${r.flag === 1 ? "Yes" : "No"}</td>
      </tr>`
    )
    .join("");
}

function renderStaticSections() {
  // ML Summary
  const ml = KPI_DATA.ml_baseline || {};
  const lr = ml.logistic_regression || {};
  const rf = ml.random_forest || {};
  document.getElementById("mlSummary").innerHTML = `
    <p><strong>Logistic Regression (Balanced):</strong> Precision ${lr.precision_pct}% | Recall ${lr.recall_pct}% | ROC-AUC ${lr.roc_auc} | PR-AUC ${lr.pr_auc}</p>
    <p><strong>Random Forest (Balanced):</strong> Precision ${rf.precision_pct}% | Recall ${rf.recall_pct}% | F1 ${rf.f1_score_pct}% | ROC-AUC ${rf.roc_auc} | PR-AUC ${rf.pr_auc}</p>
    <p style="margin-top:0.4rem;color:#64748b;font-size:0.84rem;"><em>${ml.disclaimer || ""}</em></p>
  `;

  // Data Quality Log Table
  const dqBody = document.querySelector("#dqTable tbody");
  dqBody.innerHTML = DQ_LOG.map(
    (d) => `<tr>
      <td>${d.table_name}</td>
      <td>${d.issue_type}</td>
      <td>${d.rule_applied}</td>
      <td>${fmtInt(d.rows_affected)}</td>
      <td>${d.action_taken}</td>
    </tr>`
  ).join("");

  // Static Charts Gallery
  const chartFiles = [
    "01_monthly_volume_and_fraud_rate_trend.png",
    "02_distribution_by_merchant_category.png",
    "03_fraud_rate_by_channel_and_segment.png",
    "04_amount_distribution_by_outcome.png",
    "05_top_bottom_merchants_ranking.png",
    "06_driver_relationship_heatmap.png",
    "07_rule_precision_recall_comparison.png",
    "08_ml_feature_importance_and_pr_curve.png",
  ];
  document.getElementById("chartGallery").innerHTML = chartFiles
    .map((f) => `<img src="charts/${f}" alt="${f}" loading="lazy" />`)
    .join("");
}

function downloadFilteredCsv() {
  const headers = ["transaction_id", "timestamp", "customer_segment", "merchant_category", "region", "channel", "amount", "status", "is_fraud", "any_rule_flagged"];
  const lines = [headers.join(",")];
  for (const r of FILTERED) {
    lines.push([r.id, r.ts, `"${r.seg}"`, `"${r.cat}"`, r.reg, `"${r.chn}"`, r.amt, r.status, r.fraud, r.flag].join(","));
  }
  const blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8;" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "apexpay_filtered_transactions.csv";
  a.click();
}

init();
