/* ============================================================================
   VN30 Analytics — Frontend Controller (Clean Light Institutional Desk)
   ============================================================================ */

const state = {
  theme: "light",
  embedMode: false,
  activePage: null,
  policies: [],
  knownTickers: new Set(),
  currentQuestion: "",
  currentResult: null,
  currentSimulation: null,
  initialKpis: null,
  initialResult: null,
  chatHistory: [], // Chỉ lưu trong bộ nhớ phiên hiện tại: giữ khi bấm Brand reset, làm mới khi F5
  sortCol: null,
  sortAsc: true,
  mainChart: null,
  simChart: null,
  simNavChart: null,
};

function getChartTheme() {
  const dark = state.theme === "dark";
  return {
    text: dark ? "#CBD5E1" : "#4B5563",
    strong: dark ? "#F1F5F9" : "#111827",
    muted: dark ? "#94A3B8" : "#6B7280",
    axisLine: dark ? "#33486B" : "#CBD5E1",
    splitLine: dark ? "#23324D" : "#E2E8F0",
    navy: dark ? "#60A5FA" : "#1B365D",
    green: dark ? "#34D399" : "#1F8A5B",
    red: dark ? "#F87171" : "#C92A2A",
    tooltipBg: dark ? "#17233B" : "#FFFFFF",
    tooltipBorder: dark ? "#33486B" : "#E2E8F0",
    palette: dark
      ? ["#60A5FA", "#34D399", "#94A3B8", "#F87171", "#A78BFA", "#FBBF24"]
      : ["#1B365D", "#2E5B88", "#1F8A5B", "#64748B", "#94A3B8", "#C92A2A"],
  };
}

function applyTheme(theme) {
  state.theme = theme === "dark" ? "dark" : "light";
  document.documentElement.setAttribute("data-theme", state.theme);
  try {
    localStorage.setItem("vn30_theme", state.theme);
  } catch (_) {}
  const icon = document.getElementById("themeIcon");
  const lbl = document.getElementById("themeLabel");
  if (icon && lbl) {
    icon.textContent = state.theme === "dark" ? "☀" : "☾";
    lbl.textContent = state.theme === "dark" ? "Sáng" : "Tối";
  }
  if (state.currentResult && state.currentResult.chart) {
    renderMainChart(state.currentResult.chart);
  }
  if (state.currentSimulation) {
    renderSimulation(state.currentSimulation);
  }
}

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

const COL_LABELS = {
  ma_cp: "Mã CP",
  nganh: "Ngành",
  gtgd_nghin_ty: "GTGD (nghìn tỷ)",
  ty_trong_pct: "Tỷ trọng (%)",
  kl_trieu_cp: "KL (triệu CP)",
  mua_ngoai_ty: "Mua ngoại (tỷ)",
  ban_ngoai_ty: "Bán ngoại (tỷ)",
  rong_ngoai_ty: "Ròng ngoại (tỷ)",
  luy_ke_ty: "Lũy kế (tỷ)",
  thang: "Tháng",
  quy: "Quý",
  ty_trong_quy_pct: "Tỷ trọng quý (%)",
  so_ma: "Số mã",
  tb_bien_dong_ngay_pct: "TB ngày (%)",
  ky_bctc: "Kỳ BCTC",
  pe: "P/E",
  pb: "P/B",
  roe_pct: "ROE (%)",
  lnst_ty: "LNST (tỷ)",
  phan_nhom: "Phân nhóm",
  ngay_chot: "Ngày chốt",
  gia_dong_cua: "Giá đóng cửa",
  sma20: "SMA20",
  lech_sma20_pct: "Lệch SMA20 (%)",
  loi_suat_ky_pct: "Lợi suất kỳ (%)",
  trang_thai: "Trạng thái",
  ngay_trong_tuan: "Ngày trong tuần",
  so_phien: "Số phiên",
  tb_tang_gia_pct: "TB tăng giá (%)",
  nhom_dong_tien: "Nhóm dòng tiền",
  trang: "Trang",
  ten_tab: "Tên tab Power BI",
  muc_tieu_nghiep_vu: "Mục tiêu nghiệp vụ",
  bieu_do_chinh: "Biểu đồ & Thành phần chính",
  measure: "DAX Measure",
  nhom_folder: "Display Folder",
  nguon_file: "File nguồn",
  mo_ta_cong_thuc: "Trích đoạn công thức",
  hang_muc: "Hạng mục",
  chi_tiet: "Chi tiết",
  tinh_nang: "Tính năng",
  cach_thao_tac: "Cách thao tác",
  pham_vi_ap_dung: "Phạm vi áp dụng",
  so_phien_ma: "Số lượt",
  tb_t0_pct: "TB T0 (%)",
  tb_t1_pct: "TB T+1 (%)",
  tb_t2_pct: "TB T+2 (%)",
  cp_luu_hanh_trieu: "CP lưu hành (tr)",
  kl_giao_dich_trieu: "KL GD (tr)",
  vong_quay_pct: "Vòng quay (%)",
  gia_tb: "Giá TB",
  gia_cao_nhat: "Cao nhất",
  gia_thap_nhat: "Thấp nhất",
  so_van_ban: "Số văn bản",
  loai_van_ban: "Loại",
  co_quan_ban_hanh: "Cơ quan ban hành",
  hieu_luc: "Hiệu lực",
  ten_van_ban: "Tên văn bản",
  linh_vuc: "Lĩnh vực",
  noi_dung_chinh: "Nội dung chính",
};

const SIGNED_COLS = new Set([
  "rong_ngoai_ty",
  "luy_ke_ty",
  "lech_sma20_pct",
  "loi_suat_ky_pct",
  "tb_tang_gia_pct",
  "tb_bien_dong_ngay_pct",
  "tb_t0_pct",
  "tb_t1_pct",
  "tb_t2_pct",
]);

function fmtNum(val, digits = 2) {
  if (val === null || val === undefined || isNaN(Number(val))) return "—";
  return Number(val).toLocaleString("vi-VN", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

function getFilters() {
  return {
    quarter: document.getElementById("filterQuarter").value,
    sector: document.getElementById("filterSector").value,
    market_cap_tier: document.getElementById("filterTier").value,
    ticker: document.getElementById("filterTicker").value,
  };
}

function populateSelect(id, items, defaultLabel, valueKey, textKey) {
  const el = document.getElementById(id);
  el.innerHTML = `<option value="">${defaultLabel}</option>`;
  items.forEach((item) => {
    const val = valueKey ? item[valueKey] : item;
    const lbl = textKey ? item[textKey] : item;
    const opt = document.createElement("option");
    opt.value = val;
    opt.textContent = lbl;
    el.appendChild(opt);
  });
}

function renderKpis(kpis) {
  document.getElementById("kpiLabel1").textContent = `Tổng GTGD (${kpis.trading_days} phiên)`;
  document.getElementById("kpiVal1").textContent = `${fmtNum(kpis.total_turnover_t, 2)} nghìn tỷ`;
  document.getElementById("kpiSub1").textContent = `${fmtNum(kpis.total_volume_b, 2)} tỷ cổ phiếu khớp lệnh`;

  const netEl = document.getElementById("kpiVal2");
  const sign = kpis.foreign_net_b > 0 ? "+" : "";
  netEl.textContent = `${sign}${fmtNum(kpis.foreign_net_b, 1)} tỷ`;
  netEl.className = `kpi-value ${kpis.foreign_net_b >= 0 ? "pos" : "neg"}`;
  document.getElementById("kpiSub2").textContent = `Chiếm ${fmtNum(kpis.foreign_share_pct, 2)}% tổng GTGD`;

  document.getElementById("kpiVal3").textContent = `${fmtNum(kpis.median_pe, 2)}x  /  ${fmtNum(kpis.median_roe, 2)}%`;
  document.getElementById("kpiSub3").textContent = `${kpis.value_count} mã P/E thấp, ROE cao`;

  document.getElementById("kpiVal4").textContent = `${kpis.above_sma20} / ${kpis.total_sma_tickers} mã trên SMA20`;
  const below = Math.max(0, kpis.total_sma_tickers - kpis.above_sma20);
  document.getElementById("kpiSub4").textContent = `${below} mã giao dịch dưới SMA20`;

  if (kpis.latest_date) {
    const parts = kpis.latest_date.split("-");
    const vnDate = parts.length === 3 ? `${parts[2]}/${parts[1]}/${parts[0]}` : kpis.latest_date;
    document.getElementById("latestDateLabel").textContent = `Phiên chốt gần nhất: ${vnDate}`;
  }
}

function switchTab(target) {
  document.querySelectorAll(".tab-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.tab === target);
  });
  document.querySelectorAll(".tab-panel").forEach((p) => {
    p.classList.toggle("active", p.id === `panel-${target}`);
  });
  const filterBar = document.getElementById("filterBar");
  if (filterBar) {
    // Giữ ẩn thanh lọc trong embed-mode (Power BI đã có Slicer đồng bộ 1 chiều)
    filterBar.style.display = !state.embedMode && target === "research" ? "flex" : "none";
  }
  if (target === "research" && state.mainChart) setTimeout(() => state.mainChart.resize(), 50);
  if (target === "simulator") {
    setTimeout(() => {
      if (state.simChart) state.simChart.resize();
      if (state.simNavChart) state.simNavChart.resize();
    }, 50);
  }
}

function jumpToPolicy(docNumber) {
  switchTab("policies");
  const searchEl = document.getElementById("policySearch");
  if (searchEl) searchEl.value = docNumber;
  renderPolicies(docNumber, docNumber);
}

function renderSummaryNote(note) {
  document.getElementById("noteTitle").textContent = note.title || "Tóm tắt nhận định";
  const refs = note.policy_refs || [];
  const refsBox = document.getElementById("noteRefs");
  refsBox.innerHTML = "";
  if (refs.length) {
    refsBox.appendChild(document.createTextNode("Tham chiếu văn bản: "));
    refs.forEach((docNo, idx) => {
      if (idx > 0) refsBox.appendChild(document.createTextNode("  •  "));
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "policy-ref-link";
      btn.textContent = docNo;
      btn.title = `Xem nội dung văn bản ${docNo}`;
      btn.addEventListener("click", () => jumpToPolicy(docNo));
      refsBox.appendChild(btn);
    });
  }

  const ul = document.getElementById("noteBullets");
  ul.innerHTML = "";
  (note.bullets || []).forEach((b) => {
    const li = document.createElement("li");
    const strong = document.createElement("strong");
    strong.textContent = `${b.label || ""}: `;
    li.appendChild(strong);
    li.appendChild(document.createTextNode(String(b.text || "")));
    ul.appendChild(li);
  });
}

function drillDownTicker(ticker) {
  const tk = String(ticker || "").trim().toUpperCase();
  if (!tk || !state.knownTickers.has(tk)) return;
  const q = `Phân tích chi tiết giao dịch mã ${tk}?`;
  runQuery(q, { fromChat: false });
}

function renderTable(columns, records) {
  const table = document.getElementById("resultTable");
  const thead = table.querySelector("thead");
  const tbody = table.querySelector("tbody");
  thead.innerHTML = "";
  tbody.innerHTML = "";

  if (!records || !records.length) {
    tbody.innerHTML = `<tr><td colspan="6" style="color:#6B7280;text-align:center;padding:24px;">Không có dữ liệu phù hợp với điều kiện lọc.</td></tr>`;
    return;
  }

  // Xác định cột số
  const isNumCol = {};
  columns.forEach((c) => {
    const sample = records.find((r) => r[c] !== null && r[c] !== undefined)?.[c];
    isNumCol[c] = typeof sample === "number";
  });

  // Sắp xếp nếu người dùng đã click tiêu đề cột
  let displayRows = [...records];
  if (state.sortCol && columns.includes(state.sortCol)) {
    const col = state.sortCol;
    const asc = state.sortAsc ? 1 : -1;
    displayRows.sort((a, b) => {
      const va = a[col];
      const vb = b[col];
      if (va === null || va === undefined) return 1;
      if (vb === null || vb === undefined) return -1;
      if (isNumCol[col]) return (Number(va) - Number(vb)) * asc;
      return String(va).localeCompare(String(vb), "vi") * asc;
    });
  }

  const trHead = document.createElement("tr");
  columns.forEach((c) => {
    const th = document.createElement("th");
    th.className = isNumCol[c] ? "num sortable" : "sortable";
    th.title = "Bấm để sắp xếp";
    th.textContent = COL_LABELS[c] || c;
    if (state.sortCol === c) {
      const ind = document.createElement("span");
      ind.className = "sort-indicator";
      ind.textContent = state.sortAsc ? "▲" : "▼";
      th.appendChild(ind);
    }
    th.addEventListener("click", () => {
      if (state.sortCol === c) {
        state.sortAsc = !state.sortAsc;
      } else {
        state.sortCol = c;
        state.sortAsc = !isNumCol[c];
      }
      renderTable(columns, records);
    });
    trHead.appendChild(th);
  });
  thead.appendChild(trHead);

  displayRows.forEach((row) => {
    const tr = document.createElement("tr");
    columns.forEach((c) => {
      const td = document.createElement("td");
      const val = row[c];
      if (isNumCol[c]) {
        td.className = "num";
        if (val === null || val === undefined || val === "" || Number.isNaN(Number(val))) {
          td.textContent = "—";
        } else {
          const num = Number(val);
          const digits = Number.isInteger(num) ? 0 : (Math.abs(num) < 10 ? 2 : 1);
          const prefix = SIGNED_COLS.has(c) && num > 0 ? "+" : "";
          td.textContent = `${prefix}${fmtNum(num, digits)}`;
          if (SIGNED_COLS.has(c)) {
            td.classList.add(num >= 0 ? "val-pos" : "val-neg");
          }
        }
      } else {
        const textVal = val === null || val === undefined ? "—" : String(val);
        td.textContent = textVal;
        if (c === "ma_cp" && state.knownTickers.has(textVal.toUpperCase())) {
          td.className = "ticker-cell ticker-clickable";
          td.title = `Xem chi tiết giao dịch mã ${textVal}`;
          td.addEventListener("click", () => drillDownTicker(textVal));
        } else if (c === "ma_cp" || c === "so_van_ban") {
          td.className = "ticker-cell";
        }
      }
      tr.appendChild(td);
    });
    tbody.appendChild(tr);
  });
}

function renderMainChart(cfg) {
  const dom = document.getElementById("mainChart");
  document.getElementById("chartTitle").textContent = cfg.title || "Biểu đồ phân tích";
  document.getElementById("chartSubtitle").textContent = cfg.subtitle || "";
  document.getElementById("chartUnit").textContent = cfg.unit ? `Đơn vị: ${cfg.unit}` : "";

  if (!state.mainChart) {
    state.mainChart = echarts.init(dom);
    window.addEventListener("resize", () => state.mainChart && state.mainChart.resize());
    state.mainChart.on("click", (params) => {
      const candidate = (params.data && params.data.ticker) || params.name;
      if (candidate && state.knownTickers.has(String(candidate).toUpperCase())) {
        drillDownTicker(candidate);
      }
    });
  }

  if (!cfg || cfg.type === "none") {
    state.mainChart.clear();
    state.mainChart.setOption({
      title: {
        text: "Nội dung hiển thị dạng bảng chi tiết bên phải",
        left: "center",
        top: "middle",
        textStyle: { color: "#6B7280", fontSize: 12, fontWeight: 400 },
      },
    });
    return;
  }

  let option = {};
  const ct = getChartTheme();
  const textStyle = { fontFamily: "Inter, sans-serif", color: ct.text };
  const baseTooltip = {
    backgroundColor: ct.tooltipBg,
    borderColor: ct.tooltipBorder,
    textStyle: { color: ct.strong, fontSize: 12 },
  };

  if (cfg.type === "diverging_bar") {
    const maxAbs = Math.max(...cfg.values.map((v) => Math.abs(Number(v) || 0)), 1);
    const pad = maxAbs * 0.22;
    const minVal = Math.min(...cfg.values, 0);
    const maxVal = Math.max(...cfg.values, 0);
    option = {
      textStyle,
      tooltip: { ...baseTooltip, trigger: "axis", axisPointer: { type: "shadow" } },
      grid: { left: 16, right: 24, top: 12, bottom: 26, containLabel: true },
      xAxis: {
        type: "value",
        min: minVal < 0 ? Math.floor(minVal - pad) : 0,
        max: maxVal > 0 ? Math.ceil(maxVal + pad) : 0,
        splitLine: { lineStyle: { color: ct.splitLine, type: "dashed" } },
        axisLabel: { fontSize: 11, color: ct.text, hideOverlap: true },
      },
      yAxis: {
        type: "category",
        data: cfg.categories,
        axisLine: { lineStyle: { color: ct.axisLine } },
        axisTick: { show: false },
        axisLabel: { fontSize: 11.5, fontWeight: 600, color: ct.strong, margin: 10 },
      },
      series: [
        {
          type: "bar",
          barMaxWidth: 20,
          data: cfg.values.map((v) => ({
            value: v,
            itemStyle: {
              color: v >= 0 ? ct.green : ct.red,
              borderRadius: v >= 0 ? [0, 2, 2, 0] : [2, 0, 0, 2],
            },
          })),
          label: {
            show: true,
            position: "outside",
            distance: 6,
            fontSize: 11,
            color: ct.strong,
            formatter: (p) => `${p.value > 0 ? "+" : ""}${fmtNum(p.value, 1)}`,
          },
        },
      ],
    };
  } else if (cfg.type === "hbar") {
    option = {
      textStyle,
      tooltip: { ...baseTooltip, trigger: "axis", axisPointer: { type: "shadow" } },
      grid: { left: 16, right: 46, top: 10, bottom: 24, containLabel: true },
      xAxis: {
        type: "value",
        splitLine: { lineStyle: { color: ct.splitLine, type: "dashed" } },
        axisLabel: { fontSize: 11, color: ct.text },
      },
      yAxis: {
        type: "category",
        data: cfg.categories,
        axisLine: { lineStyle: { color: ct.axisLine } },
        axisTick: { show: false },
        axisLabel: { fontSize: 11.5, fontWeight: 600, color: ct.strong },
      },
      series: [
        {
          type: "bar",
          barMaxWidth: 20,
          data: cfg.values,
          itemStyle: { color: ct.navy, borderRadius: [0, 2, 2, 0] },
          label: {
            show: true,
            position: "right",
            fontSize: 11,
            color: ct.strong,
            formatter: (p) => fmtNum(p.value, 2),
          },
        },
      ],
    };
  } else if (cfg.type === "bar_line") {
    option = {
      textStyle,
      tooltip: { ...baseTooltip, trigger: "axis" },
      legend: { bottom: 0, textStyle: { fontSize: 11, color: ct.text } },
      grid: { left: 16, right: 16, top: 18, bottom: 38, containLabel: true },
      xAxis: {
        type: "category",
        data: cfg.categories,
        axisLine: { lineStyle: { color: ct.axisLine } },
        axisLabel: { fontSize: 11, color: ct.text },
      },
      yAxis: [
        { type: "value", splitLine: { lineStyle: { color: ct.splitLine, type: "dashed" } }, axisLabel: { fontSize: 11, color: ct.text } },
        { type: "value", splitLine: { show: false }, axisLabel: { fontSize: 11, color: ct.text } },
      ],
      series: [
        {
          name: cfg.bar_name,
          type: "bar",
          barMaxWidth: 24,
          data: cfg.bar_values.map((v) => ({
            value: v,
            itemStyle: { color: v >= 0 ? ct.green : ct.red, borderRadius: [2, 2, 0, 0] },
          })),
        },
        {
          name: cfg.line_name,
          type: "line",
          yAxisIndex: 1,
          smooth: true,
          symbolSize: 6,
          lineStyle: { color: ct.navy, width: 2 },
          itemStyle: { color: ct.navy },
          data: cfg.line_values,
        },
      ],
    };
  } else if (cfg.type === "scatter") {
    option = {
      textStyle,
      tooltip: {
        ...baseTooltip,
        formatter: (p) => {
          const d = p.data;
          return `<strong>${escapeHtml(d.ticker)}</strong> (${escapeHtml(d.sector)})<br/>P/E: ${fmtNum(d.x, 2)}x<br/>ROE: ${fmtNum(d.y, 2)}%<br/>Nhóm: ${escapeHtml(d.group)}`;
        },
      },
      grid: { left: 48, right: 24, top: 20, bottom: 38 },
      xAxis: {
        name: cfg.x_label,
        nameLocation: "middle",
        nameGap: 24,
        axisLabel: { color: ct.text },
        splitLine: { lineStyle: { color: ct.splitLine, type: "dashed" } },
      },
      yAxis: {
        name: cfg.y_label,
        axisLabel: { color: ct.text },
        splitLine: { lineStyle: { color: ct.splitLine, type: "dashed" } },
      },
      series: [
        {
          type: "scatter",
          symbolSize: 10,
          label: { show: true, position: "top", fontSize: 10, color: ct.strong, formatter: (p) => p.data.ticker },
          data: cfg.points.map((pt) => ({
            ...pt,
            value: [pt.x, pt.y],
            itemStyle: { color: pt.group === "P/E thấp, ROE cao" ? ct.green : ct.navy },
          })),
          markLine: {
            silent: true,
            symbol: "none",
            lineStyle: { type: "dashed", color: ct.muted },
            data: [{ xAxis: cfg.median_x }, { yAxis: cfg.median_y }],
          },
        },
      ],
    };
  } else if (cfg.type === "stacked_bar") {
    option = {
      textStyle,
      tooltip: { ...baseTooltip, trigger: "axis", axisPointer: { type: "shadow" } },
      legend: { bottom: 0, textStyle: { fontSize: 10.5, color: ct.text } },
      grid: { left: 16, right: 16, top: 14, bottom: 48, containLabel: true },
      xAxis: { type: "category", data: cfg.categories, axisLabel: { fontSize: 11, color: ct.text } },
      yAxis: { type: "value", max: 100, splitLine: { lineStyle: { color: ct.splitLine, type: "dashed" } }, axisLabel: { formatter: "{value}%", fontSize: 11, color: ct.text } },
      series: cfg.series.map((s, idx) => ({
        name: s.name,
        type: "bar",
        stack: "total",
        barMaxWidth: 38,
        itemStyle: { color: ct.palette[idx % ct.palette.length] },
        data: s.values,
      })),
    };
  } else if (cfg.type === "grouped_bar") {
    const hasDualAxis = cfg.series.some((s) => s.yAxisIndex === 1);
    option = {
      textStyle,
      tooltip: { ...baseTooltip, trigger: "axis", axisPointer: { type: "shadow" } },
      legend: { bottom: 0, textStyle: { fontSize: 11, color: ct.text } },
      grid: { left: 16, right: hasDualAxis ? 24 : 16, top: 24, bottom: 40, containLabel: true },
      xAxis: {
        type: "category",
        data: cfg.categories,
        axisLine: { lineStyle: { color: ct.axisLine } },
        axisLabel: { fontSize: 11.5, fontWeight: 600, color: ct.strong },
      },
      yAxis: hasDualAxis
        ? [
            {
              type: "value",
              name: cfg.left_axis_name || "",
              nameTextStyle: { fontSize: 10.5, color: ct.muted },
              splitLine: { lineStyle: { color: ct.splitLine, type: "dashed" } },
              axisLabel: { fontSize: 11, color: ct.text },
            },
            {
              type: "value",
              name: cfg.right_axis_name || "%",
              nameTextStyle: { fontSize: 10.5, color: ct.muted },
              splitLine: { show: false },
              axisLabel: { fontSize: 11, color: ct.text, formatter: "{value}%" },
            },
          ]
        : {
            type: "value",
            splitLine: { lineStyle: { color: ct.splitLine, type: "dashed" } },
            axisLabel: { fontSize: 11, color: ct.text },
          },
      series: cfg.series.map((s, idx) => ({
        name: s.name,
        type: "bar",
        yAxisIndex: hasDualAxis ? (s.yAxisIndex || 0) : 0,
        barMaxWidth: 26,
        itemStyle: { color: ct.palette[idx % ct.palette.length], borderRadius: [2, 2, 0, 0] },
        label: { show: true, position: "top", fontSize: 10.5, color: ct.strong, formatter: (p) => fmtNum(p.value, 1) },
        data: s.values,
      })),
    };
  } else if (cfg.type === "line") {
    option = {
      textStyle,
      tooltip: { ...baseTooltip, trigger: "axis" },
      grid: { left: 16, right: 20, top: 18, bottom: 28, containLabel: true },
      xAxis: {
        type: "category",
        data: cfg.categories,
        axisLine: { lineStyle: { color: ct.axisLine } },
        axisLabel: { fontSize: 11, color: ct.text },
      },
      yAxis: {
        type: "value",
        splitLine: { lineStyle: { color: ct.splitLine, type: "dashed" } },
        axisLabel: { fontSize: 11, color: ct.text },
      },
      series: [
        {
          name: cfg.line_name || "Giá trị",
          type: "line",
          smooth: true,
          symbolSize: 6,
          lineStyle: { color: ct.navy, width: 2 },
          itemStyle: { color: ct.navy },
          areaStyle: { color: state.theme === "dark" ? "rgba(96, 165, 250, 0.14)" : "rgba(27, 54, 93, 0.08)" },
          data: cfg.values,
        },
      ],
    };
  }

  if (state.embedMode) {
    option.animation = false;
  }
  state.mainChart.clear();
  state.mainChart.setOption(option, true);
}

// --- FLOATING CORNER CHAT DRAWER (2-LAYER PERSISTENCE: sessionStorage + SERVER TEMP STORE) ---
const CHAT_STORAGE_KEY = "vn30_chat_history_v1";

function saveChatHistoryLocal() {
  try {
    const completed = state.chatHistory
      .filter((item) => item && item.question && item.result)
      .slice(-20);
    sessionStorage.setItem(CHAT_STORAGE_KEY, JSON.stringify(completed));
  } catch (_) {}
}

function loadChatHistoryLocal() {
  try {
    const raw = sessionStorage.getItem(CHAT_STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  } catch (_) {
    return [];
  }
}

function toggleChatDrawer(forceOpen = null) {
  const drawer = document.getElementById("chatDrawer");
  if (!drawer) return;
  const shouldOpen = forceOpen === null ? drawer.classList.contains("hidden") : forceOpen;
  drawer.classList.toggle("hidden", !shouldOpen);
  if (shouldOpen) {
    const box = document.getElementById("chatMessages");
    if (box) box.scrollTop = box.scrollHeight;
    const inp = document.getElementById("chatInput");
    if (inp) setTimeout(() => inp.focus(), 40);
  }
}

function updateChatBadge() {
  const badge = document.getElementById("chatCountBadge");
  const clearBtn = document.getElementById("btnClearChat");
  const count = state.chatHistory.length;
  if (badge) {
    badge.textContent = String(count);
    badge.classList.toggle("hidden", count === 0);
  }
  if (clearBtn) {
    clearBtn.classList.toggle("hidden", count === 0);
  }
}

function renderChatReplyContent(replyDiv, idx, res) {
  replyDiv.classList.remove("chat-msg-loading");
  replyDiv.innerHTML = "";

  if (!res || res.status !== "ok") {
    replyDiv.textContent = `Không truy vấn được: ${(res && res.error_message) || "Lỗi không xác định"}`;
    return;
  }

  const titleEl = document.createElement("strong");
  titleEl.textContent = res.intent_title || "Kết quả tra cứu";
  replyDiv.appendChild(titleEl);

  const ul = document.createElement("ul");
  (res.summary_note?.bullets || []).forEach((b) => {
    const li = document.createElement("li");
    const st = document.createElement("strong");
    st.textContent = `${b.label || ""}: `;
    li.appendChild(st);
    li.appendChild(document.createTextNode(String(b.text || "")));
    ul.appendChild(li);
  });
  replyDiv.appendChild(ul);

  const metaRow = document.createElement("div");
  metaRow.className = "chat-reply-meta";
  const info = document.createElement("span");
  info.textContent = `${res.total_rows} dòng • ${res.latency_ms} ms`;
  metaRow.appendChild(info);

  const syncBtn = document.createElement("button");
  syncBtn.type = "button";
  syncBtn.className = "chat-sync-btn";
  syncBtn.textContent = "Xem trên biểu đồ →";
  syncBtn.addEventListener("click", () => {
    const saved = state.chatHistory[idx];
    if (!saved || !saved.result) return;
    switchTab("research");
    renderQueryResult(saved.result);
  });
  metaRow.appendChild(syncBtn);
  replyDiv.appendChild(metaRow);
}

function startChatTurn(question) {
  const box = document.getElementById("chatMessages");
  const empty = document.getElementById("chatEmpty");
  if (empty) empty.classList.add("hidden");

  const idx = state.chatHistory.length;
  state.chatHistory.push({ question, result: null });
  updateChatBadge();

  const wrap = document.createElement("div");
  wrap.className = "chat-msg";

  const userDiv = document.createElement("div");
  userDiv.className = "chat-msg-user";
  userDiv.textContent = question;
  wrap.appendChild(userDiv);

  const replyDiv = document.createElement("div");
  replyDiv.className = "chat-msg-reply chat-msg-loading";
  const loadingRow = document.createElement("div");
  loadingRow.className = "chat-typing";
  const label = document.createElement("span");
  label.textContent = "Đang phân tích dữ liệu";
  const dots = document.createElement("span");
  dots.className = "chat-typing-dots";
  dots.innerHTML = "<span></span><span></span><span></span>";
  loadingRow.appendChild(label);
  loadingRow.appendChild(dots);
  replyDiv.appendChild(loadingRow);

  wrap.appendChild(replyDiv);
  box.appendChild(wrap);
  box.scrollTop = box.scrollHeight;
  return { idx, replyDiv };
}

function finishChatTurn(pendingTurn, res) {
  const box = document.getElementById("chatMessages");
  const { idx, replyDiv } = pendingTurn;
  if (state.chatHistory[idx]) {
    state.chatHistory[idx].result = res;
  }
  renderChatReplyContent(replyDiv, idx, res);
  saveChatHistoryLocal();
  if (box) box.scrollTop = box.scrollHeight;
}

function restoreChatHistory(turns) {
  if (!Array.isArray(turns) || !turns.length) return;
  const box = document.getElementById("chatMessages");
  const empty = document.getElementById("chatEmpty");
  if (empty) empty.classList.add("hidden");

  turns.forEach((turn) => {
    if (!turn || !turn.question || !turn.result) return;
    const idx = state.chatHistory.length;
    state.chatHistory.push({ question: turn.question, result: turn.result });

    const wrap = document.createElement("div");
    wrap.className = "chat-msg";

    const userDiv = document.createElement("div");
    userDiv.className = "chat-msg-user";
    userDiv.textContent = turn.question;
    wrap.appendChild(userDiv);

    const replyDiv = document.createElement("div");
    replyDiv.className = "chat-msg-reply";
    renderChatReplyContent(replyDiv, idx, turn.result);
    wrap.appendChild(replyDiv);

    box.appendChild(wrap);
  });

  updateChatBadge();
  saveChatHistoryLocal();
  if (box) box.scrollTop = box.scrollHeight;
}

async function clearChatHistory() {
  state.chatHistory = [];
  try {
    sessionStorage.removeItem(CHAT_STORAGE_KEY);
  } catch (_) {}

  const box = document.getElementById("chatMessages");
  if (box) {
    box.querySelectorAll(".chat-msg").forEach((el) => el.remove());
  }
  const empty = document.getElementById("chatEmpty");
  if (empty) empty.classList.remove("hidden");
  updateChatBadge();

  try {
    await fetch("/api/chat-history/clear", {
      method: "POST",
      credentials: "omit",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({}),
    });
  } catch (_) {}
}

async function copyTextSafe(txt) {
  if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
    try {
      await navigator.clipboard.writeText(txt);
      return true;
    } catch (_) {
      // Fallback khi chạy trong iframe Power BI (Origin: null) hoặc HTTP
    }
  }
  try {
    const ta = document.createElement("textarea");
    ta.value = txt;
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    const ok = document.execCommand("copy");
    document.body.removeChild(ta);
    return ok;
  } catch (_) {
    return false;
  }
}

function renderQueryResult(res) {
  state.currentResult = res;
  if (res.question) state.currentQuestion = res.question;
  state.sortCol = null;
  state.sortAsc = true;
  if (res.status !== "ok") {
    document.getElementById("queryMeta").textContent = `Lỗi: ${res.error_message || "Không xác định"}`;
    return;
  }

  const isPbiGuide = res.intent_code === "POWER_BI_GUIDE";
  const modeLbl = isPbiGuide
    ? "Tri thức Power BI / DAX"
    : res.engine_mode && res.engine_mode.startsWith("gemini")
      ? "Gemini SQL"
      : "SQL cục bộ";
  document.getElementById("queryMeta").textContent = `Phản hồi: ${res.latency_ms} ms  •  ${res.total_rows} dòng  •  ${modeLbl}`;
  document.getElementById("tableTitle").textContent =
    res.intent_code === "LEGAL_POLICY"
      ? "Danh mục văn bản"
      : isPbiGuide
        ? "Cấu trúc Power BI & DAX"
        : "Chi tiết theo mã";
  const sqlLbl = document.getElementById("sqlToggleLabel");
  if (sqlLbl) {
    sqlLbl.textContent = isPbiGuide ? "Xem công thức DAX:" : "Xem truy vấn SQL:";
  }
  const copyBtn = document.getElementById("btnCopySql");
  if (copyBtn) {
    copyBtn.textContent = isPbiGuide ? "Sao chép DAX" : "Sao chép SQL";
  }
  renderMainChart(res.chart);
  renderTable(res.columns, res.records);
  renderSummaryNote(res.summary_note);

  const compactSql = (res.sql_query || "").replace(/\s+/g, " ").trim();
  document.getElementById("sqlPreview").textContent = compactSql || (isPbiGuide ? "(Không có đoạn DAX đính kèm)" : "SELECT ...");
  document.getElementById("sqlFull").textContent = res.sql_query || "";
}

async function runQuery(question, opts = {}) {
  const q = (question || "").trim();
  if (!q) return;
  const fromChat = Boolean(opts.fromChat);
  const sendBtn = document.getElementById("btnSendChat");
  let pendingTurn = null;
  if (fromChat) {
    // Hiển thị câu hỏi của người dùng ngay lập tức + trạng thái đang trả lời
    pendingTurn = startChatTurn(q);
    if (sendBtn) {
      sendBtn.disabled = true;
      sendBtn.textContent = "...";
    }
  }
  try {
    const resp = await fetch("/api/investigate", {
      method: "POST",
      credentials: "omit",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question: q,
        filters: getFilters(),
        prefer_llm: fromChat,
        save_chat: fromChat,
        active_page: state.activePage,
      }),
    });
    const data = await resp.json();
    if (fromChat && pendingTurn) {
      // Chỉ hiển thị câu trả lời trong khung Chat; không tự đổi biểu đồ ngoài
      // Người dùng chủ động bấm "Xem trên biểu đồ →" mới cập nhật màn hình chính
      finishChatTurn(pendingTurn, data);
    } else {
      renderQueryResult(data);
    }
  } catch (err) {
    const errRes = {
      status: "error",
      error_message: `Không kết nối được máy chủ phân tích (${err && err.message ? err.message : "lỗi mạng"}).`,
    };
    if (fromChat && pendingTurn) {
      finishChatTurn(pendingTurn, errRes);
    } else {
      renderQueryResult(errRes);
    }
  } finally {
    if (fromChat && sendBtn) {
      sendBtn.disabled = false;
      sendBtn.textContent = "Gửi";
    }
  }
}

async function refreshScopedKpisAndQuery() {
  const filters = getFilters();
  const resp = await fetch("/api/kpis", {
    method: "POST",
    credentials: "omit",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ filters }),
  });
  const data = await resp.json();
  if (data.status === "ok") renderKpis(data.kpis);
  if (state.currentQuestion) await runQuery(state.currentQuestion, { fromChat: false });
}

async function brandSoftReset(e) {
  if (e && typeof e.preventDefault === "function") e.preventDefault();
  // Reset màn hình chính về Tab 1, xóa bộ lọc & về biểu đồ mặc định
  // TUYỆT ĐỐI giữ nguyên toàn bộ hội thoại & các câu đang hỏi trong khung Chat
  switchTab("research");
  const hadActiveFilter = ["filterQuarter", "filterSector", "filterTier", "filterTicker"].some(
    (id) => Boolean(document.getElementById(id).value)
  );
  ["filterQuarter", "filterSector", "filterTier", "filterTicker"].forEach(
    (id) => (document.getElementById(id).value = "")
  );
  if (hadActiveFilter || state.hadInitFilters) {
    state.hadInitFilters = false;
    state.currentQuestion = "Top 5 mã khối ngoại bán ròng mạnh nhất và tác động của Thông tư 68/2024?";
    await refreshScopedKpisAndQuery();
  } else {
    if (state.initialKpis) renderKpis(state.initialKpis);
    if (state.initialResult) renderQueryResult(state.initialResult);
  }
  window.scrollTo({ top: 0, behavior: "smooth" });
}

// --- SIMULATOR ---
function renderSimulation(sim) {
  state.currentSimulation = sim;
  const ct = getChartTheme();
  document.getElementById("simEqCash").textContent = `${fmtNum(sim.equity_weight_pct, 1)}%  /  ${fmtNum(sim.cash_weight_pct, 1)}%`;
  document.getElementById("simPortPe").textContent = `${fmtNum(sim.portfolio_pe, 2)}x  /  ${fmtNum(sim.portfolio_roe, 1)}%`;
  const roeSub = document.getElementById("simPortRoeSub");
  if (roeSub) roeSub.textContent = "P/E cổ phiếu / ROE toàn danh mục";

  const bt = sim.backtest || {};
  const btRetEl = document.getElementById("simBacktestRet");
  if (btRetEl) {
    const pRet = Number(bt.portfolio_return_pct || 0);
    const sign = pRet > 0 ? "+" : "";
    btRetEl.textContent = `${sign}${fmtNum(pRet, 2)}%`;
    btRetEl.className = `kpi-value ${pRet >= 0 ? "pos" : "neg"}`;
  }
  const btSub = document.getElementById("simBacktestSub");
  if (btSub) {
    const bmRet = Number(bt.benchmark_return_pct || 0);
    const ex = Number(bt.excess_return_pct || 0);
    btSub.textContent = `VN30 EW: ${bmRet > 0 ? "+" : ""}${fmtNum(bmRet, 2)}% (Alpha: ${ex > 0 ? "+" : ""}${fmtNum(ex, 2)}%)`;
  }
  const ddEl = document.getElementById("simMaxDd");
  if (ddEl) {
    ddEl.textContent = `${fmtNum(bt.max_drawdown_pct || 0, 2)}%`;
    ddEl.className = "kpi-value neg";
  }
  const volSub = document.getElementById("simVolSub");
  if (volSub) {
    volSub.textContent = `Biến động: ${fmtNum(bt.annualized_vol_pct || 0, 1)}%/năm  •  Sharpe: ${fmtNum(bt.sharpe_ratio || 0, 2)}`;
  }

  const gBody = document.querySelector("#simGroupsTable tbody");
  gBody.innerHTML = "";
  sim.groups.forEach((g) => {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td><strong>${escapeHtml(g.name)}</strong></td>
      <td class="num">${fmtNum(g.weight_pct, 1)}%</td>
      <td class="num">${fmtNum(g.capital_bn, 1)}</td>
      <td class="num">${g.avg_pe > 0 ? fmtNum(g.avg_pe, 2) + "x" : "—"}</td>
      <td class="num">${fmtNum(g.avg_roe, 2)}%</td>
      <td style="color:var(--text-sec);">${escapeHtml(g.tickers)}</td>
    `;
    gBody.appendChild(tr);
  });

  const sBody = document.querySelector("#simScenariosTable tbody");
  sBody.innerHTML = "";
  sim.scenarios.forEach((s) => {
    const retCls = s.est_return_pct >= 0 ? "val-pos" : "val-neg";
    const sign = s.est_return_pct > 0 ? "+" : "";
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td><strong>${escapeHtml(s.name)}</strong></td>
      <td style="color:var(--text-sec);">${escapeHtml(s.condition)}</td>
      <td class="num ${retCls}">${sign}${fmtNum(s.est_return_pct, 1)}%</td>
      <td class="num val-neg">${fmtNum(s.max_drawdown_pct, 1)}%</td>
    `;
    sBody.appendChild(tr);
  });

  const dom = document.getElementById("simDonutChart");
  if (!state.simChart) {
    state.simChart = echarts.init(dom);
    window.addEventListener("resize", () => state.simChart && state.simChart.resize());
  }
  state.simChart.setOption({
    tooltip: {
      trigger: "item",
      formatter: "{b}: {c}%",
      backgroundColor: ct.tooltipBg,
      borderColor: ct.tooltipBorder,
      textStyle: { color: ct.strong },
    },
    color: [ct.navy, ct.green, ct.muted, ct.axisLine],
    series: [
      {
        type: "pie",
        radius: ["48%", "76%"],
        label: { fontSize: 11, color: ct.text, formatter: "{b}\n{c}%" },
        data: sim.groups.map((g) => ({ name: g.name, value: g.weight_pct })),
      },
    ],
  });

  // Biểu đồ đường Tăng trưởng NAV thực chứng vs VN30 Equal-Weight
  const navDom = document.getElementById("simNavChart");
  const nav = sim.nav_series || {};
  if (navDom && nav.dates && nav.dates.length) {
    if (!state.simNavChart) {
      state.simNavChart = echarts.init(navDom);
      window.addEventListener("resize", () => state.simNavChart && state.simNavChart.resize());
    }
    state.simNavChart.setOption(
      {
        textStyle: { fontFamily: "Inter, sans-serif", color: ct.text },
        tooltip: {
          trigger: "axis",
          backgroundColor: ct.tooltipBg,
          borderColor: ct.tooltipBorder,
          textStyle: { color: ct.strong },
        },
        legend: { bottom: 0, textStyle: { fontSize: 11, color: ct.text } },
        grid: { left: 16, right: 20, top: 16, bottom: 36, containLabel: true },
        xAxis: {
          type: "category",
          data: nav.dates,
          axisLine: { lineStyle: { color: ct.axisLine } },
          axisLabel: { fontSize: 10.5, color: ct.text },
        },
        yAxis: {
          type: "value",
          scale: true,
          splitLine: { lineStyle: { color: ct.splitLine, type: "dashed" } },
          axisLabel: { fontSize: 11, color: ct.text },
        },
        series: [
          {
            name: "Danh mục đang chọn (tỷ)",
            type: "line",
            smooth: true,
            showSymbol: false,
            lineStyle: { color: ct.navy, width: 2.2 },
            itemStyle: { color: ct.navy },
            data: nav.portfolio_nav,
          },
          {
            name: "VN30 Equal-Weight (tỷ)",
            type: "line",
            smooth: true,
            showSymbol: false,
            lineStyle: { color: ct.muted, width: 1.6, type: "dashed" },
            itemStyle: { color: ct.muted },
            data: nav.benchmark_nav,
          },
        ],
      },
      true
    );
  }
}

let simTimer = null;
let simRequestSeq = 0;
function scheduleSimulation() {
  document.getElementById("lblBank").textContent = `${document.getElementById("slBank").value}%`;
  document.getElementById("lblValue").textContent = `${document.getElementById("slValue").value}%`;
  document.getElementById("lblGrowth").textContent = `${document.getElementById("slGrowth").value}%`;
  document.getElementById("lblCash").textContent = `${document.getElementById("slCash").value}%`;

  clearTimeout(simTimer);
  simTimer = setTimeout(async () => {
    const reqId = ++simRequestSeq;
    try {
      const resp = await fetch("/api/simulate", {
        method: "POST",
        credentials: "omit",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          w_core_bank: document.getElementById("slBank").value,
          w_value_nonbank: document.getElementById("slValue").value,
          w_growth_retail: document.getElementById("slGrowth").value,
          w_cash: document.getElementById("slCash").value,
          total_capital_bn: document.getElementById("simCapital").value || 100,
        }),
      });
      const data = await resp.json();
      if (reqId === simRequestSeq && data && data.status === "ok") {
        renderSimulation(data.simulation);
      }
    } catch (_) {}
  }, 160);
}

// --- POLICIES TAB (BI-DIRECTIONAL LINK TO DATA) ---
const POLICY_DATA_ACTIONS = {
  "68/2024/TT-BTC": {
    label: "Dòng tiền ngoại",
    question: "Top 5 mã khối ngoại bán ròng mạnh nhất và tác động của Thông tư 68/2024?",
  },
  "1726/QĐ-TTg": {
    label: "Ngoại theo tháng",
    question: "Xu hướng mua bán ròng khối ngoại theo tháng?",
  },
  "155/2020/NĐ-CP": {
    label: "Mua/bán ròng ngoại",
    question: "Khối ngoại mua bán ròng theo mã cổ phiếu?",
  },
  "31/2024/QH15": {
    label: "Nhóm Bất động sản",
    question: "Khối ngoại mua bán ròng nhóm Bất động sản?",
  },
  "01/CT-NHNN": {
    label: "Thanh khoản Ngân hàng",
    question: "Top 10 mã dẫn đầu thanh khoản ngành Ngân hàng?",
  },
  "02/2023/TT-NHNN": {
    label: "Định giá Ngân hàng",
    question: "Ma trận định giá P/E và ROE nhóm Ngân hàng?",
  },
  "72/2024/NĐ-CP": {
    label: "Định giá Bán lẻ",
    question: "Ma trận định giá P/E và ROE nhóm Bán lẻ & Tiêu dùng?",
  },
  "120/2020/TT-BTC": {
    label: "Vị thế SMA20",
    question: "Vị thế giá đóng cửa so với đường SMA20 phiên chốt mới nhất?",
  },
  "96/2020/TT-BTC": {
    label: "Ma trận P/E & ROE",
    question: "Ma trận định giá P/E và ROE hiện tại gồm những mã nào rẻ?",
  },
  "54/2019/QH14": {
    label: "Top 10 thanh khoản",
    question: "Top 10 mã dẫn đầu thanh khoản VN30?",
  },
};

function renderPolicies(keyword = "", highlightDoc = "") {
  const tbody = document.querySelector("#policyTable tbody");
  tbody.innerHTML = "";
  const kw = keyword.trim().toLowerCase();
  const filtered = state.policies.filter(
    (p) =>
      !kw ||
      p.document_number.toLowerCase().includes(kw) ||
      p.policy_title.toLowerCase().includes(kw) ||
      p.core_regulation_summary.toLowerCase().includes(kw) ||
      p.target_domain.toLowerCase().includes(kw)
  );
  filtered.forEach((p) => {
    const tr = document.createElement("tr");
    if (highlightDoc && p.document_number.toLowerCase() === highlightDoc.toLowerCase()) {
      tr.className = "policy-row-highlight";
    }
    const act = POLICY_DATA_ACTIONS[p.document_number] || {
      label: "Xem dữ liệu",
      question: "Top 10 mã dẫn đầu thanh khoản VN30?",
    };
    tr.innerHTML = `
      <td class="ticker-cell" style="white-space:nowrap;">${escapeHtml(p.document_number)}</td>
      <td>${escapeHtml(p.issuing_authority)}</td>
      <td style="white-space:nowrap;">${escapeHtml(p.effective_date)}</td>
      <td>${escapeHtml(p.target_domain)}</td>
      <td><strong>${escapeHtml(p.policy_title)}</strong><div style="color:var(--text-sec);margin-top:2px;">${escapeHtml(p.core_regulation_summary)}</div></td>
      <td class="num"></td>
    `;
    const actionBtn = document.createElement("button");
    actionBtn.type = "button";
    actionBtn.className = "policy-action-btn";
    actionBtn.textContent = `${act.label} →`;
    actionBtn.title = act.question;
    actionBtn.addEventListener("click", () => {
      switchTab("research");
      runQuery(act.question, { fromChat: false });
    });
    tr.lastElementChild.appendChild(actionBtn);
    tbody.appendChild(tr);
  });
}

// --- CSV EXPORT ---
function exportCurrentCsv() {
  const res = state.currentResult;
  if (!res || !res.records || !res.records.length) return;
  const cols = res.columns;
  const header = cols.map((c) => `"${(COL_LABELS[c] || c).replace(/"/g, '""')}"`).join(",");
  const lines = res.records.map((r) =>
    cols.map((c) => `"${String(r[c] ?? "").replace(/"/g, '""')}"`).join(",")
  );
  const blob = new Blob(["\uFEFF" + [header, ...lines].join("\n")], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `vn30_${res.intent_code.toLowerCase()}.csv`;
  a.click();
  URL.revokeObjectURL(url);
}

// --- BOOTSTRAP ---
async function initApp() {
  const urlParams = new URLSearchParams(window.location.search);
  let isInIframe = false;
  try {
    isInIframe = window.self !== window.top;
  } catch (_) {
    isInIframe = true;
  }
  state.embedMode = urlParams.get("embed") === "1" || urlParams.get("embed") === "true" || isInIframe;
  state.activePage = (urlParams.get("page") || "").trim() || null;
  if (state.embedMode) {
    document.body.classList.add("embed-mode");
  }

  // Khôi phục Dark/Light theme (ưu tiên tham số URL ?theme=light|dark khi nhúng Power BI)
  const urlTheme = (urlParams.get("theme") || "").toLowerCase();
  let savedTheme = "light";
  try {
    savedTheme = localStorage.getItem("vn30_theme") || "light";
  } catch (_) {}
  applyTheme(urlTheme === "dark" || urlTheme === "light" ? urlTheme : savedTheme);

  document.getElementById("btnThemeToggle").addEventListener("click", () => {
    applyTheme(state.theme === "dark" ? "light" : "dark");
  });

  // Brand button: soft reset trang về mặc định nhưng giữ nguyên hội thoại đang hỏi
  document.getElementById("btnBrandReset").addEventListener("click", brandSoftReset);

  // Tab switching
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab));
  });

  // Floating Chat Drawer (dùng click + Enter thay vì <form> submit để không bị sandbox iframe Power BI chặn allow-forms)
  document.getElementById("chatFab").addEventListener("click", () => toggleChatDrawer());
  document.getElementById("btnCloseChat").addEventListener("click", () => toggleChatDrawer(false));
  const clearChatBtn = document.getElementById("btnClearChat");
  if (clearChatBtn) {
    clearChatBtn.addEventListener("click", clearChatHistory);
  }
  // Khôi phục tức thì lớp 1 (sessionStorage) nếu có; lớp 2 sẽ lấy trực tiếp từ /api/init (chỉ 1 HTTP request)
  const localTurns = loadChatHistoryLocal();
  if (localTurns.length) {
    restoreChatHistory(localTurns);
  }
  const submitChatQuestion = async () => {
    const sendBtn = document.getElementById("btnSendChat");
    if (sendBtn && sendBtn.disabled) return;
    const inp = document.getElementById("chatInput");
    const q = (inp ? inp.value : "").trim();
    if (!q) return;
    inp.value = "";
    await runQuery(q, { fromChat: true });
  };
  document.getElementById("btnSendChat").addEventListener("click", submitChatQuestion);
  document.getElementById("chatInput").addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      submitChatQuestion();
    }
  });

  // Quick-view suggestion links
  document.querySelectorAll(".sug-link").forEach((btn) => {
    btn.addEventListener("click", () => {
      const q = btn.dataset.q;
      runQuery(q, { fromChat: false });
    });
  });

  // Filters
  ["filterQuarter", "filterSector", "filterTier", "filterTicker"].forEach((id) => {
    document.getElementById(id).addEventListener("change", refreshScopedKpisAndQuery);
  });

  // SQL toggle & copy
  document.getElementById("btnToggleSql").addEventListener("click", () => {
    const full = document.getElementById("sqlFull");
    const arrow = document.getElementById("sqlArrow");
    const hidden = full.classList.toggle("hidden");
    arrow.textContent = hidden ? "▸" : "▾";
  });
  document.getElementById("btnCopySql").addEventListener("click", async () => {
    const txt = document.getElementById("sqlFull").textContent;
    if (!txt) return;
    const btn = document.getElementById("btnCopySql");
    const prevLabel = btn.textContent;
    const ok = await copyTextSafe(txt);
    btn.textContent = ok ? "Đã sao chép" : "Không thể sao chép";
    setTimeout(() => (btn.textContent = prevLabel), 1500);
  });

  document.getElementById("btnExportCsv").addEventListener("click", exportCurrentCsv);

  // Simulator controls
  ["slBank", "slValue", "slGrowth", "slCash", "simCapital"].forEach((id) => {
    document.getElementById(id).addEventListener("input", scheduleSimulation);
  });
  document.getElementById("btnResetSim").addEventListener("click", () => {
    document.getElementById("slBank").value = 45;
    document.getElementById("slValue").value = 25;
    document.getElementById("slGrowth").value = 10;
    document.getElementById("slCash").value = 20;
    document.getElementById("simCapital").value = 100;
    scheduleSimulation();
  });

  // Policy search
  document.getElementById("policySearch").addEventListener("input", (e) => renderPolicies(e.target.value));

  // Initial load: ưu tiên dữ liệu bootstrap đã nhúng sẵn trong HTML (cắt 1 vòng mạng ~800ms)
  let data = null;
  if (window.__INITIAL_DATA__ && typeof window.__INITIAL_DATA__ === "object") {
    data = window.__INITIAL_DATA__;
    window.__INITIAL_DATA__ = null;
  } else {
    const initQuery = new URLSearchParams();
    ["quarter", "sector", "market_cap_tier", "ticker", "q", "page"].forEach((k) => {
      const v = (urlParams.get(k) || "").trim();
      if (v) initQuery.set(k, v);
    });
    const initUrl = initQuery.toString() ? `/api/init?${initQuery.toString()}` : "/api/init";
    const resp = await fetch(initUrl, { credentials: "omit" });
    data = await resp.json();
  }

  const h = data.health || {};
  const fmtVnDate = (iso) => {
    if (!iso) return "—";
    const p = String(iso).split("-");
    return p.length === 3 ? `${p[2]}/${p[1]}/${p[0]}` : iso;
  };
  document.getElementById("headerMeta").textContent =
    `Dữ liệu: ${fmtVnDate(h.min_date)} – ${fmtVnDate(h.max_date)}  •  ${h.tickers || 30} mã VN30`;

  populateSelect("filterQuarter", data.metadata.quarters, "Kỳ: Tất cả (5 quý)");
  populateSelect("filterSector", data.metadata.sectors, "Ngành: Tất cả (9 ngành)", "sector_name_vn", "sector_name_vn");
  populateSelect("filterTier", data.metadata.market_cap_tiers, "Vốn hóa: Tất cả");
  populateSelect("filterTicker", data.metadata.tickers, "Mã CP: Tất cả (30 mã)");
  state.knownTickers = new Set((data.metadata.tickers || []).map((t) => String(t).toUpperCase()));

  // Đồng bộ giá trị Slicer truyền từ Power BI vào 4 ô chọn
  const applied = data.applied_filters || {};
  state.hadInitFilters = Boolean(applied.quarter || applied.sector || applied.market_cap_tier || applied.ticker);
  const setSelectIfValid = (id, val) => {
    if (!val) return;
    const sel = document.getElementById(id);
    if (!sel) return;
    const opt = Array.from(sel.options).find((o) => o.value.toLowerCase() === String(val).toLowerCase());
    if (opt) sel.value = opt.value;
  };
  setSelectIfValid("filterQuarter", applied.quarter);
  setSelectIfValid("filterSector", applied.sector);
  setSelectIfValid("filterTier", applied.market_cap_tier);
  setSelectIfValid("filterTicker", applied.ticker);

  state.policies = data.metadata.policies || [];
  renderPolicies();

  state.initialKpis = data.kpis;
  state.initialResult = data.initial_result;

  renderKpis(data.kpis);
  renderQueryResult(data.initial_result);
  renderSimulation(data.initial_simulation);

  if (state.chatHistory.length === 0 && Array.isArray(data.chat_history) && data.chat_history.length) {
    restoreChatHistory(data.chat_history);
  }

  const initTab = (urlParams.get("tab") || "").toLowerCase();
  if (initTab === "simulator" || initTab === "policies") {
    switchTab(initTab);
  }
}

document.addEventListener("DOMContentLoaded", initApp);
