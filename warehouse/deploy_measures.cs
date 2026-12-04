// C# Script for Tabular Editor
var table = Model.Tables.FirstOrDefault(t => t.Name == "_Measures");
if (table == null) {
    table = Model.AddCalculatedTable("_Measures", "ROW(\"Dummy\", 1)");
}

// Ẩn cột Dummy để bảng _Measures chuyển sang icon Calculator
var dummyCol = table.Columns.FirstOrDefault(c => c.Name == "Dummy");
if (dummyCol != null) {
    dummyCol.IsHidden = true;
}

// Xóa Test Measure nếu có
var testM = table.Measures.FirstOrDefault(m => m.Name == "Test Measure");
if (testM != null) {
    testM.Delete();
}

// Hàm phụ trợ thêm hoặc cập nhật Measure
System.Action<string, string, string, string> AddOrUpdateMeasure = (name, dax, folder, format) => {
    var m = table.Measures.FirstOrDefault(x => x.Name == name);
    if (m == null) {
        m = table.AddMeasure(name, dax, folder);
    } else {
        m.Expression = dax;
        m.DisplayFolder = folder;
    }
    if (!string.IsNullOrEmpty(format)) {
        m.FormatString = format;
    }
};

// --------------------------------------------------------------------
// THƯ MỤC 01: EXECUTIVE LIQUIDITY KPIS (THANH KHOẢN TOÀN THỊ TRƯỜNG)
// --------------------------------------------------------------------
string f1 = "01. Executive Liquidity KPIs";

AddOrUpdateMeasure("Total Turnover (VND)", "SUM(fact_daily_trading[turnover_vnd])", f1, "#,##0");
AddOrUpdateMeasure("Total Turnover (Billion VND)", "DIVIDE([Total Turnover (VND)], 1e9, 0)", f1, "#,##0.00");
AddOrUpdateMeasure("Total Turnover (Trillion VND)", "DIVIDE([Total Turnover (VND)], 1e12, 0)", f1, "#,##0.00");
AddOrUpdateMeasure("Total Volume (Shares)", "SUM(fact_daily_trading[volume])", f1, "#,##0");
AddOrUpdateMeasure("Total Volume (Million Shares)", "DIVIDE([Total Volume (Shares)], 1e6, 0)", f1, "#,##0.00");
AddOrUpdateMeasure("Trading Days Count", "DISTINCTCOUNT(fact_daily_trading[trading_date])", f1, "#,##0");
AddOrUpdateMeasure("Daily Avg Turnover (Billion VND)", "DIVIDE([Total Turnover (Billion VND)], [Trading Days Count], 0)", f1, "#,##0.00");
AddOrUpdateMeasure("Active Buy Volume", "SUM(fact_daily_trading[active_buy_volume])", f1, "#,##0");
AddOrUpdateMeasure("Active Sell Volume", "SUM(fact_daily_trading[active_sell_volume])", f1, "#,##0");
AddOrUpdateMeasure("Active Buy Ratio (%)", 
@"VAR TotalActive = [Active Buy Volume] + [Active Sell Volume]
RETURN
    IF(
        TotalActive > 0,
        DIVIDE([Active Buy Volume] * 100.0, TotalActive, 0),
        BLANK()
    )", f1, "0.00\"%\"");

// --------------------------------------------------------------------
// THƯ MỤC 02: FOREIGN SMART MONEY FLOWS (DÒNG TIỀN KHỐI NGOẠI)
// --------------------------------------------------------------------
string f2 = "02. Foreign Smart Money Flows";

AddOrUpdateMeasure("Foreign Buy Value (Billion VND)", "DIVIDE(SUM(fact_foreign_trading[foreign_buy_value_vnd]), 1e9, 0)", f2, "#,##0.00");
AddOrUpdateMeasure("Foreign Sell Value (Billion VND)", "DIVIDE(SUM(fact_foreign_trading[foreign_sell_value_vnd]), 1e9, 0)", f2, "#,##0.00");
AddOrUpdateMeasure("Foreign Net Value (Billion VND)", "DIVIDE(SUM(fact_foreign_trading[foreign_net_value_vnd]), 1e9, 0)", f2, "+#,##0.00;-#,##0.00;0.00");
AddOrUpdateMeasure("Foreign Net Value (Trillion VND)", "DIVIDE(SUM(fact_foreign_trading[foreign_net_value_vnd]), 1e12, 0)", f2, "+#,##0.00;-#,##0.00;0.00");
AddOrUpdateMeasure("Foreign Participation Rate (%)", 
@"VAR ForeignTotal = SUM(fact_foreign_trading[foreign_buy_value_vnd]) + SUM(fact_foreign_trading[foreign_sell_value_vnd])
VAR MarketTotalDoubled = [Total Turnover (VND)] * 2
RETURN
    DIVIDE(ForeignTotal * 100.0, MarketTotalDoubled, 0)", f2, "0.00\"%\"");
AddOrUpdateMeasure("Cumulative Foreign Net Value (Billion VND)",
@"VAR MaxSelectedDate = MAX(dim_date[full_date])
RETURN
    IF(
        NOT(ISBLANK(MaxSelectedDate)),
        CALCULATE(
            [Foreign Net Value (Billion VND)],
            FILTER(
                ALLSELECTED(dim_date[full_date]),
                dim_date[full_date] <= MaxSelectedDate
            )
        ),
        BLANK()
    )", f2, "+#,##0.00;-#,##0.00;0.00");

// --------------------------------------------------------------------
// THƯ MỤC 03: SECTOR DYNAMICS & ROTATION (PHÂN HÓA NHÓM NGÀNH ICB)
// --------------------------------------------------------------------
string f3 = "03. Sector Dynamics & Rotation";

AddOrUpdateMeasure("Turnover All Selected Sectors", "CALCULATE([Total Turnover (VND)], ALLSELECTED(dim_sector))", f3, "#,##0");
AddOrUpdateMeasure("Turnover Contribution (%)", "DIVIDE([Total Turnover (VND)] * 100.0, [Turnover All Selected Sectors], 0)", f3, "0.00\"%\"");
AddOrUpdateMeasure("Turnover Rank",
@"IF(
    NOT(ISBLANK([Total Turnover (VND)])),
    RANKX(
        ALLSELECTED(dim_company[ticker]),
        [Total Turnover (VND)],
        ,
        DESC,
        DENSE
    ),
    BLANK()
)", f3, "#");

// --------------------------------------------------------------------
// THƯ MỤC 04: VALUATION & FINANCIAL RATIOS (ĐỊNH GIÁ & HIỆU QUẢ VỐN)
// --------------------------------------------------------------------
string f4 = "04. Valuation & Financial Ratios";

AddOrUpdateMeasure("Selected Fiscal Year",
@"IF(
    ISFILTERED(fact_financial_ratios[fiscal_year]),
    SELECTEDVALUE(fact_financial_ratios[fiscal_year]),
    CALCULATE(MAX(fact_financial_ratios[fiscal_year]), ALL(fact_financial_ratios))
)", f4, "0");

AddOrUpdateMeasure("Selected Quarter",
@"IF(
    ISFILTERED(fact_financial_ratios[quarter]),
    SELECTEDVALUE(fact_financial_ratios[quarter]),
    VAR TargetYear = [Selected Fiscal Year]
    RETURN
        CALCULATE(
            MAX(fact_financial_ratios[quarter]),
            FILTER(ALL(fact_financial_ratios), fact_financial_ratios[fiscal_year] = TargetYear)
        )
)", f4, "");

AddOrUpdateMeasure("Market Cap (Trillion VND)",
@"VAR TargetYear = [Selected Fiscal Year]
VAR TargetQuarter = [Selected Quarter]
RETURN
    DIVIDE(
        CALCULATE(
            SUM(fact_financial_ratios[market_cap_billion_vnd]),
            fact_financial_ratios[fiscal_year] = TargetYear,
            fact_financial_ratios[quarter] = TargetQuarter
        ),
        1000.0,
        0
    )", f4, "#,##0.00");

AddOrUpdateMeasure("Quarterly Revenue (Billion VND)",
@"VAR TargetYear = [Selected Fiscal Year]
VAR TargetQuarter = [Selected Quarter]
RETURN
    CALCULATE(
        SUM(fact_financial_ratios[revenue_billion_vnd]),
        fact_financial_ratios[fiscal_year] = TargetYear,
        fact_financial_ratios[quarter] = TargetQuarter
    )", f4, "#,##0.00");

AddOrUpdateMeasure("Quarterly Net Profit (Billion VND)",
@"VAR TargetYear = [Selected Fiscal Year]
VAR TargetQuarter = [Selected Quarter]
RETURN
    CALCULATE(
        SUM(fact_financial_ratios[net_profit_billion_vnd]),
        fact_financial_ratios[fiscal_year] = TargetYear,
        fact_financial_ratios[quarter] = TargetQuarter
    )", f4, "#,##0.00");

AddOrUpdateMeasure("Average ROE (%)",
@"VAR TargetYear = [Selected Fiscal Year]
VAR TargetQuarter = [Selected Quarter]
RETURN
    CALCULATE(
        AVERAGE(fact_financial_ratios[roe_pct]),
        fact_financial_ratios[fiscal_year] = TargetYear,
        fact_financial_ratios[quarter] = TargetQuarter
    )", f4, "0.00\"%\"");

AddOrUpdateMeasure("Average P/E Ratio",
@"VAR TargetYear = [Selected Fiscal Year]
VAR TargetQuarter = [Selected Quarter]
RETURN
    CALCULATE(
        AVERAGE(fact_financial_ratios[pe_ratio]),
        fact_financial_ratios[fiscal_year] = TargetYear,
        fact_financial_ratios[quarter] = TargetQuarter,
        fact_financial_ratios[pe_ratio] > 0
    )", f4, "0.00");

AddOrUpdateMeasure("Average P/B Ratio",
@"VAR TargetYear = [Selected Fiscal Year]
VAR TargetQuarter = [Selected Quarter]
RETURN
    CALCULATE(
        AVERAGE(fact_financial_ratios[pb_ratio]),
        fact_financial_ratios[fiscal_year] = TargetYear,
        fact_financial_ratios[quarter] = TargetQuarter,
        fact_financial_ratios[pb_ratio] > 0
    )", f4, "0.00");

// --------------------------------------------------------------------
// THƯ MỤC 05: TECHNICAL INDICATORS & MOMENTUM (XU HƯỚNG KỸ THUẬT)
// --------------------------------------------------------------------
string f5 = "05. Technical Indicators & Momentum";

AddOrUpdateMeasure("Current Close Price",
@"VAR LatestDateWithPrice = 
    CALCULATE(
        MAX(fact_daily_trading[trading_date]),
        fact_daily_trading[close_price] > 0
    )
RETURN
    IF(
        NOT(ISBLANK(LatestDateWithPrice)),
        CALCULATE(
            AVERAGE(fact_daily_trading[close_price]),
            fact_daily_trading[trading_date] = LatestDateWithPrice
        ),
        BLANK()
    )", f5, "#,##0.00");

AddOrUpdateMeasure("SMA 20 Close Price",
@"VAR CurrentDate = MAX(dim_date[full_date])
VAR HistoricalTradingDays = 
    TOPN(
        20,
        FILTER(
            ALL(dim_date[full_date]),
            dim_date[full_date] <= CurrentDate &&
            CALCULATE(COUNTROWS(fact_daily_trading)) > 0
        ),
        dim_date[full_date],
        DESC
    )
VAR DaysCount = COUNTROWS(HistoricalTradingDays)
RETURN
    IF(
        DaysCount >= 20,
        CALCULATE(
            AVERAGE(fact_daily_trading[close_price]),
            HistoricalTradingDays
        ),
        BLANK()
    )", f5, "#,##0.00");

AddOrUpdateMeasure("Price vs SMA 20 Divergence (%)",
@"VAR SmaVal = [SMA 20 Close Price]
VAR CloseVal = [Current Close Price]
RETURN
    IF(
        NOT(ISBLANK(SmaVal)) && NOT(ISBLANK(CloseVal)) && SmaVal > 0,
        DIVIDE((CloseVal - SmaVal) * 100.0, SmaVal, 0),
        BLANK()
    )", f5, "+0.00\"%\" ; -0.00\"%\" ; 0.00\"%\"");

// --------------------------------------------------------------------
// THƯ MỤC 07: DYNAMIC TITLES & SUBTITLES (TIÊU ĐỀ ĐỘNG SLICER-AWARE)
// --------------------------------------------------------------------
string f7 = "07. Dynamic Titles & Subtitles";

AddOrUpdateMeasure("Dynamic Period Label",
@"VAR MinD = MIN(fact_daily_trading[trading_date])
VAR MaxD = MAX(fact_daily_trading[trading_date])
RETURN
    IF(
        NOT(ISBLANK(MinD)) && NOT(ISBLANK(MaxD)),
        FORMAT(MinD, ""MM/YYYY"") & "" – "" & FORMAT(MaxD, ""MM/YYYY""),
        ""Toàn kỳ""
    )", f7, "");

AddOrUpdateMeasure("Dynamic Banner P1", @""" THỊ TRƯỜNG CHỨNG KHOÁN VIỆT NAM (VN30) - TỔNG QUAN THANH KHOẢN ("" & [Dynamic Period Label] & "")""", f7, "");
AddOrUpdateMeasure("Dynamic Sub P1 Turnover",
@"VAR MonthlyTbl = SUMMARIZE(ALLSELECTED(dim_date[year_month]), dim_date[year_month], ""@Val"", [Total Turnover (Trillion VND)])
VAR PeakRow = TOPN(1, MonthlyTbl, [@Val], DESC)
VAR PeakMonth = MAXX(PeakRow, dim_date[year_month])
VAR PeakVal = MAXX(PeakRow, [@Val])
RETURN ""Đỉnh "" & FORMAT(PeakVal, ""#,##0.00"") & ""T vào "" & PeakMonth & "" | "" & DISTINCTCOUNT(fact_daily_trading[ticker]) & "" mã VN30""", f7, "");
AddOrUpdateMeasure("Dynamic Sub P1 Volume", @"""Bình quân "" & FORMAT(DIVIDE([Total Volume (Million Shares)], [Trading Days Count], 0), ""#,##0.00"") & "" triệu CP/phiên""", f7, "");
AddOrUpdateMeasure("Dynamic Sub P1 Daily Avg",
@"VAR DailyTbl = SUMMARIZE(VALUES(fact_daily_trading[trading_date]), fact_daily_trading[trading_date], ""@Val"", [Total Turnover (Billion VND)])
VAR MinDay = MINX(DailyTbl, [@Val])
VAR MaxDay = MAXX(DailyTbl, [@Val])
RETURN ""Biên độ: "" & FORMAT(MinDay, ""#,##0"") & "" - "" & FORMAT(MaxDay, ""#,##0"") & "" Tỷ/phiên""", f7, "");
AddOrUpdateMeasure("Dynamic Sub P1 Days", @"""Giai đoạn "" & [Dynamic Period Label] & "" (HOSE)""", f7, "");
AddOrUpdateMeasure("Dynamic Title P1 Monthly", @"""DIỄN BIẾN GIÁ TRỊ VÀ KHỐI LƯỢNG GIAO DỊCH ("" & [Dynamic Period Label] & "")""", f7, "");
AddOrUpdateMeasure("Dynamic Title P1 Top10",
@"VAR Top10Val = CALCULATE([Total Turnover (VND)], KEEPFILTERS(TOPN(10, ALLSELECTED(dim_company[ticker]), [Total Turnover (VND)], DESC)))
VAR TotalVal = CALCULATE([Total Turnover (VND)], ALLSELECTED(dim_company[ticker]))
VAR PctShare = DIVIDE(Top10Val * 100.0, TotalVal, 0)
RETURN ""TOP 10 CỔ PHIẾU HÚT THANH KHOẢN NHẤT (CHIẾM "" & FORMAT(PctShare, ""0.00"") & ""%)""", f7, "");

AddOrUpdateMeasure("Dynamic Banner P2", @"""THỊ TRƯỜNG CHỨNG KHOÁN VIỆT NAM (VN30) - HÀNH VI DÒNG TIỀN KHỐI NGOẠI ("" & [Dynamic Period Label] & "")""", f7, "");
AddOrUpdateMeasure("Dynamic Sub P2 Foreign Buy", @"""Bình quân ~"" & FORMAT(DIVIDE([Foreign Buy Value (Billion VND)], [Trading Days Count], 0), ""#,##0.00"") & "" Tỷ/phiên | "" & [Dynamic Period Label]", f7, "");
AddOrUpdateMeasure("Dynamic Sub P2 Foreign Sell", @"""Bình quân ~"" & FORMAT(DIVIDE([Foreign Sell Value (Billion VND)], [Trading Days Count], 0), ""#,##0.00"") & "" Tỷ/phiên | "" & [Dynamic Period Label]", f7, "");
AddOrUpdateMeasure("Dynamic Sub P2 Foreign Net",
@"VAR MonthlyNet = SUMMARIZE(ALLSELECTED(dim_date[year_month]), dim_date[year_month], ""@Net"", [Foreign Net Value (Billion VND)])
VAR TotalMonths = COUNTROWS(MonthlyNet)
VAR SellMonths = COUNTROWS(FILTER(MonthlyNet, [@Net] < 0))
VAR ExtremeRow = IF([Foreign Net Value (Billion VND)] < 0, TOPN(1, MonthlyNet, [@Net], ASC), TOPN(1, MonthlyNet, [@Net], DESC))
VAR ExtMonth = MAXX(ExtremeRow, dim_date[year_month])
VAR ExtVal = MAXX(ExtremeRow, [@Net])
RETURN IF([Foreign Net Value (Billion VND)] < 0, SellMonths & ""/"" & TotalMonths & "" tháng bán ròng | Mạnh nhất "" & ExtMonth & "" ("" & FORMAT(ExtVal, ""#,##0"") & "" Tỷ)"", (TotalMonths - SellMonths) & ""/"" & TotalMonths & "" tháng mua ròng | Đỉnh "" & ExtMonth & "" (+"" & FORMAT(ExtVal, ""#,##0"") & "" Tỷ)"")", f7, "");
AddOrUpdateMeasure("Dynamic Title P2 Cumulative", @"""ĐỘNG THÁI DÒNG TIỀN KHỐI NGOẠI LŨY KẾ ("" & [Dynamic Period Label] & "")""", f7, "");

AddOrUpdateMeasure("Dynamic Banner P3", @"""THỊ TRƯỜNG CHỨNG KHOÁN VIỆT NAM (VN30) - PHÂN HÓA & LUÂN CHUYỂN DÒNG TIỀN NGÀNH ("" & [Dynamic Period Label] & "")""", f7, "");
AddOrUpdateMeasure("Dynamic Title P3 Treemap", @"""BẢN ĐỒ PHÂN BỔ THỊ PHẦN THANH KHOẢN "" & DISTINCTCOUNT(dim_sector[sector_id]) & "" NHÓM NGÀNH ICB ("" & [Dynamic Period Label] & "")""", f7, "");
AddOrUpdateMeasure("Dynamic Title P3 Rotation", @"""LUÂN CHUYỂN TỶ TRỌNG THANH KHOẢN THEO QUÝ (SECTOR ROTATION "" & [Dynamic Period Label] & "")""", f7, "");

AddOrUpdateMeasure("Dynamic Banner P4", @"""THỊ TRƯỜNG CHỨNG KHOÁN VIỆT NAM (VN30) - MA TRẬN ĐỊNH GIÁ & ĐỘNG LỰC KỸ THUẬT ("" & [Dynamic Period Label] & "")""", f7, "");
AddOrUpdateMeasure("Dynamic Title P4 Valuation", @"""MA TRẬN TỨ PHÂN VỊ P/E VS ROE (TÌM KIẾM VALUE CHAMPIONS "" & [Selected Quarter] & ""/"" & [Selected Fiscal Year] & "")""", f7, "");
AddOrUpdateMeasure("Dynamic Title P4 SMA20", @"""ĐỘ LỆCH GIÁ SO VỚI SMA20 PHIÊN "" & FORMAT(MAX(fact_daily_trading[trading_date]), ""DD/MM/YYYY"")", f7, "");
AddOrUpdateMeasure("Dynamic Title P4 Velocity", @"""VẬN TỐC VÒNG QUAY CỔ PHIẾU ("" & [Dynamic Period Label] & "")""", f7, "");
