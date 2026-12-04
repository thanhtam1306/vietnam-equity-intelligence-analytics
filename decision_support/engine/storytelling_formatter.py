"""
==============================================================================
MODULE: STORYTELLING FORMATTER & ECHARTS PAYLOAD BUILDER
File: decision_support/engine/storytelling_formatter.py
==============================================================================
Tạo đồng bộ:
1. Khối "Tóm tắt nhận định" (3 dòng: Diễn biến, Bối cảnh, Gợi ý theo dõi)
   văn phong giản dị, trực diện, 100% lấy số từ DataFrame thực chứng,
   kèm tham chiếu văn bản pháp lý tương ứng từ `dim_legal_policy`.
2. Cấu hình biểu đồ Apache ECharts chuẩn bảng màu Clean Light
   (Navy #1B365D, Xanh trầm #1F8A5B, Đỏ trầm #C92A2A).
"""

from typing import Any, Dict, List

import pandas as pd

from .intent_router import QueryIntent

# Ánh xạ tự động từng loại bài toán với văn bản pháp lý trong dim_legal_policy
INTENT_POLICY_REFS: Dict[str, List[str]] = {
    "FOREIGN_NET_RANKING": ["68/2024/TT-BTC", "1726/QĐ-TTg", "155/2020/NĐ-CP"],
    "FOREIGN_MONTHLY_TREND": ["68/2024/TT-BTC", "1726/QĐ-TTg"],
    "FOREIGN_LAG_IMPACT": ["68/2024/TT-BTC", "120/2020/TT-BTC"],
    "SECTOR_FLOW": ["01/CT-NHNN", "31/2024/QH15", "72/2024/NĐ-CP"],
    "SECTOR_ROTATION": ["01/CT-NHNN", "31/2024/QH15"],
    "VALUATION_MATRIX": ["96/2020/TT-BTC", "02/2023/TT-NHNN"],
    "TECHNICAL_SMA20": ["120/2020/TT-BTC", "155/2020/NĐ-CP"],
    "WEEKDAY_EFFECT": ["120/2020/TT-BTC", "68/2024/TT-BTC"],
    "TURNOVER_VELOCITY": ["120/2020/TT-BTC", "54/2019/QH14"],
    "TOP_TURNOVER": ["54/2019/QH14", "1726/QĐ-TTg"],
    "TICKER_PROFILE": ["96/2020/TT-BTC", "155/2020/NĐ-CP"],
    "TICKER_COMPARISON": ["96/2020/TT-BTC", "155/2020/NĐ-CP", "68/2024/TT-BTC"],
    "LEGAL_POLICY": [],
    "FREEFORM_AI": ["54/2019/QH14", "96/2020/TT-BTC"],
}


def _fmt(val: Any, digits: int = 2) -> str:
    try:
        num = float(val)
        return f"{num:,.{digits}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    except Exception:
        return str(val)


def build_summary_note(intent: QueryIntent, df: pd.DataFrame) -> Dict[str, Any]:
    """Tạo khối Tóm tắt nhận định trực diện, bóc số thực chứng 100% từ bảng df (không câu khuôn mẫu)."""
    code = intent.intent_code
    refs = INTENT_POLICY_REFS.get(code, [])
    scope_parts = [x for x in [intent.entities.sector, intent.entities.quarter] if x]
    scope_txt = f" ({' · '.join(scope_parts)})" if scope_parts else ""

    if df.empty:
        return {
            "title": f"Kết quả tra cứu{scope_txt}",
            "policy_refs": refs,
            "bullets": [
                {"label": "Kết quả", "text": "Không có bản ghi nào khớp với phạm vi lọc hiện tại."},
                {"label": "Khắc phục", "text": "Bấm 'Đặt lại' bộ lọc phía trên để tra cứu trên toàn rổ VN30."},
            ],
        }

    if code == "FOREIGN_NET_RANKING":
        sells = df[df["rong_ngoai_ty"] < 0].sort_values("rong_ngoai_ty", ascending=True)
        buys = df[df["rong_ngoai_ty"] > 0].sort_values("rong_ngoai_ty", ascending=False)
        sell_list = ", ".join(
            f"{r['ma_cp']} ({_fmt(r['rong_ngoai_ty'], 1)} tỷ)" for _, r in sells.head(5).iterrows()
        )
        buy_list = ", ".join(
            f"{r['ma_cp']} (+{_fmt(r['rong_ngoai_ty'], 1)} tỷ)" for _, r in buys.head(5).iterrows()
        )
        net_sum = df["rong_ngoai_ty"].sum()
        if intent.entities.sort_order == "DESC" and not buys.empty:
            lead = f"Mua ròng mạnh nhất{scope_txt}: {buy_list}."
            opp = f"Ở chiều ngược lại, bán ròng mạnh nhất gồm: {sell_list}." if sell_list else "Không có mã bị bán ròng trong nhóm này."
        else:
            lead = f"Bán ròng mạnh nhất{scope_txt}: {sell_list}." if sell_list else f"Nhóm đang lọc{scope_txt} không ghi nhận mã bán ròng."
            opp = f"Chiều mua ròng đối ứng gồm: {buy_list}." if buy_list else "Toàn bộ các mã trong bảng đều bị bán ròng."
        return {
            "title": f"Dòng tiền khối ngoại{scope_txt}",
            "policy_refs": refs,
            "bullets": [
                {"label": "Kết quả chính", "text": lead},
                {"label": "Chiều đối ứng", "text": opp},
                {"label": "Tổng hợp bảng", "text": f"Tổng ròng {len(df)} mã hiển thị đạt {'+' if net_sum > 0 else ''}{_fmt(net_sum, 1)} tỷ VND (gắn cơ chế TT 68/2024 & NĐ 155/2020)."},
            ],
        }

    if code == "FOREIGN_MONTHLY_TREND":
        neg_months = int((df["rong_ngoai_ty"] < 0).sum())
        pos_months = len(df) - neg_months
        worst = df.loc[df["rong_ngoai_ty"].idxmin()]
        best = df.loc[df["rong_ngoai_ty"].idxmax()]
        last_m = df.iloc[-1]
        return {
            "title": f"Khối ngoại theo tháng{scope_txt}",
            "policy_refs": refs,
            "bullets": [
                {"label": "Kết quả chính", "text": f"Khối ngoại bán ròng {neg_months}/{len(df)} tháng (mua ròng {pos_months} tháng); lũy kế chốt tháng {last_m['thang']} ở mức {_fmt(last_m['luy_ke_ty'], 1)} tỷ VND."},
                {"label": "Hai thái cực", "text": f"Xả ròng mạnh nhất tháng {worst['thang']} ({_fmt(worst['rong_ngoai_ty'], 1)} tỷ); tích cực nhất tháng {best['thang']} ({'+' if best['rong_ngoai_ty'] > 0 else ''}{_fmt(best['rong_ngoai_ty'], 1)} tỷ)."},
                {"label": "Tháng gần nhất", "text": f"Tháng {last_m['thang']} ghi nhận ròng {'+' if last_m['rong_ngoai_ty'] > 0 else ''}{_fmt(last_m['rong_ngoai_ty'], 1)} tỷ VND."},
            ],
        }

    if code == "FOREIGN_LAG_IMPACT":
        lines = [
            f"{r['nhom_dong_tien']} ({int(r['so_phien_ma'])} lượt): T0 {_fmt(r['tb_t0_pct'], 2)}% → T+1 {_fmt(r['tb_t1_pct'], 3)}% → T+2 {_fmt(r['tb_t2_pct'], 3)}%"
            for _, r in df.head(3).iterrows()
        ]
        worst = df.loc[df["tb_t2_pct"].idxmin()]
        best = df.loc[df["tb_t2_pct"].idxmax()]
        return {
            "title": f"Độ trễ giá T+1 / T+2{scope_txt}",
            "policy_refs": refs,
            "bullets": [
                {"label": "Kết quả chính", "text": " | ".join(lines)},
                {"label": "Chênh lệch T+2", "text": f"Nhóm chịu áp lực mạnh nhất tại T+2 là '{worst['nhom_dong_tien']}' ({_fmt(worst['tb_t2_pct'], 3)}%), so với nhóm tích cực nhất '{best['nhom_dong_tien']}' ({'+' if best['tb_t2_pct'] > 0 else ''}{_fmt(best['tb_t2_pct'], 3)}%)."},
            ],
        }

    if code == "SECTOR_FLOW":
        top3 = ", ".join(
            f"{r['nganh']} ({_fmt(r['gtgd_nghin_ty'])} nghìn tỷ, {_fmt(r['ty_trong_pct'])}%)"
            for _, r in df.head(3).iterrows()
        )
        top3_share = df.head(3)["ty_trong_pct"].sum()
        worst_f = df.loc[df["rong_ngoai_ty"].idxmin()]
        best_f = df.loc[df["rong_ngoai_ty"].idxmax()]
        return {
            "title": f"Thanh khoản theo nhóm ngành{scope_txt}",
            "policy_refs": refs,
            "bullets": [
                {"label": "Kết quả chính", "text": f"Top 3 ngành hút tiền: {top3} — riêng 3 ngành này chiếm {_fmt(top3_share)}% toàn bảng."},
                {"label": "Khẩu vị khối ngoại", "text": f"Ngoại bán ròng mạnh nhất ở {worst_f['nganh']} ({_fmt(worst_f['rong_ngoai_ty'], 1)} tỷ); tích cực nhất ở {best_f['nganh']} ({'+' if best_f['rong_ngoai_ty'] > 0 else ''}{_fmt(best_f['rong_ngoai_ty'], 1)} tỷ)."},
            ],
        }

    if code == "SECTOR_ROTATION":
        quarters = sorted(df["quy"].unique().tolist())
        q_first, q_last = quarters[0], quarters[-1]
        last_df = df[df["quy"] == q_last].copy()
        top_latest = last_df.sort_values("ty_trong_quy_pct", ascending=False).iloc[0]
        if len(quarters) < 2:
            top3 = ", ".join(
                f"{r['nganh']} ({_fmt(r['ty_trong_quy_pct'])}%)"
                for _, r in last_df.sort_values("ty_trong_quy_pct", ascending=False).head(3).iterrows()
            )
            return {
                "title": f"Cơ cấu tỷ trọng ngành tại {q_last}",
                "policy_refs": refs,
                "bullets": [
                    {"label": "Kết quả chính", "text": f"Tại {q_last}, Top 3 nhóm ngành dẫn đầu thanh khoản: {top3}."},
                    {"label": "Lưu ý so sánh", "text": f"Đang lọc duy nhất 1 quý ({q_last}) nên chưa thể đo mức dịch chuyển giữa các quý; hãy chọn 'Kỳ: Tất cả' để xem luân chuyển qua 5 quý."},
                ],
            }
        first_map = df[df["quy"] == q_first].set_index("nganh")["ty_trong_quy_pct"].to_dict()
        last_df["delta"] = last_df["nganh"].map(lambda s: last_df.loc[last_df["nganh"] == s, "ty_trong_quy_pct"].values[0] - first_map.get(s, 0.0))
        gainer = last_df.sort_values("delta", ascending=False).iloc[0]
        loser = last_df.sort_values("delta", ascending=True).iloc[0]
        return {
            "title": f"Luân chuyển dòng tiền ngành ({q_first} → {q_last})",
            "policy_refs": refs,
            "bullets": [
                {"label": "Kết quả chính", "text": f"Tại {q_last}, {top_latest['nganh']} giữ tỷ trọng lớn nhất ({_fmt(top_latest['ty_trong_quy_pct'])}%)."},
                {"label": "Dịch chuyển tỷ trọng", "text": f"So với {q_first}: hút tiền thêm mạnh nhất là {gainer['nganh']} (+{_fmt(gainer['delta'])} điểm %); giảm tỷ trọng mạnh nhất là {loser['nganh']} ({_fmt(loser['delta'])} điểm %)."},
            ],
        }

    if code == "VALUATION_MATRIX":
        med_pe = float(df["_med_pe"].iloc[0]) if "_med_pe" in df.columns and pd.notna(df["_med_pe"].iloc[0]) else float(df["pe"].median())
        med_roe = float(df["_med_roe"].iloc[0]) if "_med_roe" in df.columns and pd.notna(df["_med_roe"].iloc[0]) else float(df["roe_pct"].median())
        ky_latest = df["ky_bctc"].max() if "ky_bctc" in df.columns else ""
        val_group = df[df["phan_nhom"] == "P/E thấp, ROE cao"].sort_values("roe_pct", ascending=False)
        val_list = ", ".join(
            f"{r['ma_cp']} (P/E {_fmt(r['pe'])}x, ROE {_fmt(r['roe_pct'])}%)"
            for _, r in val_group.head(5).iterrows()
        )
        cheapest = df.loc[df["pe"].idxmin()]
        highest_roe = df.loc[df["roe_pct"].idxmax()]
        return {
            "title": f"Ma trận định giá P/E & ROE{scope_txt} (BCTC {ky_latest})",
            "policy_refs": refs,
            "bullets": [
                {"label": "Kết quả chính", "text": f"Trung vị P/E {_fmt(med_pe)}x · ROE {_fmt(med_roe)}%. Có {len(val_group)}/{len(df)} mã vùng P/E thấp, ROE cao: {val_list or 'không có'}."},
                {"label": "Điểm nổi bật", "text": f"P/E thấp nhất là {cheapest['ma_cp']} ({_fmt(cheapest['pe'])}x, ROE {_fmt(cheapest['roe_pct'])}%); ROE cao nhất là {highest_roe['ma_cp']} ({_fmt(highest_roe['roe_pct'])}%, P/E {_fmt(highest_roe['pe'])}x)."},
            ],
        }

    if code == "TECHNICAL_SMA20":
        above = df[df["trang_thai"] == "Trên SMA20"].sort_values("lech_sma20_pct", ascending=False)
        below = df[df["trang_thai"] == "Dưới SMA20"].sort_values("lech_sma20_pct", ascending=True)
        above_list = ", ".join(f"{r['ma_cp']} (+{_fmt(r['lech_sma20_pct'])}%)" for _, r in above.head(6).iterrows())
        below_list = ", ".join(f"{r['ma_cp']} ({_fmt(r['lech_sma20_pct'])}%)" for _, r in below.head(4).iterrows())
        dt = df.iloc[0]["ngay_chot"]
        return {
            "title": f"Vị thế giá vs SMA20 (phiên {dt})",
            "policy_refs": refs,
            "bullets": [
                {"label": "Mã trên SMA20", "text": f"{len(above)}/{len(df)} mã giữ được trên SMA20: {above_list or 'không có mã nào'}."},
                {"label": "Mã dưới SMA20 sâu nhất", "text": f"{len(below)} mã dưới SMA20, lệch sâu nhất gồm: {below_list or 'không có'}."},
            ],
        }

    if code == "WEEKDAY_EFFECT":
        top_liq = df.loc[df["gtgd_nghin_ty"].idxmax()]
        worst_f = df.loc[df["rong_ngoai_ty"].idxmin()]
        best_f = df.loc[df["rong_ngoai_ty"].idxmax()]
        best_ret = df.loc[df["tb_tang_gia_pct"].idxmax()]
        worst_ret = df.loc[df["tb_tang_gia_pct"].idxmin()]
        return {
            "title": f"Hiệu ứng theo ngày trong tuần{scope_txt}",
            "policy_refs": refs,
            "bullets": [
                {"label": "Áp lực khối ngoại", "text": f"Khối ngoại xả ròng mạnh nhất vào {worst_f['ngay_trong_tuan']} ({_fmt(worst_f['rong_ngoai_ty'], 1)} tỷ) và nhẹ nhất vào {best_f['ngay_trong_tuan']} ({_fmt(best_f['rong_ngoai_ty'], 1)} tỷ)."},
                {"label": "Thanh khoản & Giá", "text": f"Thanh khoản cao nhất vào {top_liq['ngay_trong_tuan']} ({_fmt(top_liq['gtgd_nghin_ty'])} nghìn tỷ); tỷ suất ngày tốt nhất là {best_ret['ngay_trong_tuan']} ({'+' if best_ret['tb_tang_gia_pct'] > 0 else ''}{_fmt(best_ret['tb_tang_gia_pct'], 3)}%) vs thấp nhất {worst_ret['ngay_trong_tuan']} ({_fmt(worst_ret['tb_tang_gia_pct'], 3)}%)."},
            ],
        }

    if code == "TURNOVER_VELOCITY":
        top_list = ", ".join(
            f"{r['ma_cp']} ({_fmt(r['vong_quay_pct'])}%)" for _, r in df.head(5).iterrows()
        )
        top1 = df.iloc[0]
        last1 = df.iloc[-1]
        return {
            "title": f"Vận tốc vòng quay cổ phiếu{scope_txt}",
            "policy_refs": refs,
            "bullets": [
                {"label": "Kết quả chính", "text": f"Top vòng quay cao nhất: {top_list}."},
                {"label": "Độ chênh lệch", "text": f"{top1['ma_cp']} đổi chủ {_fmt(top1['vong_quay_pct'])}% lượng lưu hành ({_fmt(top1['kl_giao_dich_trieu'], 1)} triệu CP), gấp {_fmt(top1['vong_quay_pct'] / max(float(last1['vong_quay_pct'] or 1), 0.1), 1)} lần mã xếp cuối bảng ({last1['ma_cp']})."},
            ],
        }

    if code == "LEGAL_POLICY":
        first = df.iloc[0]
        return {
            "title": f"Văn bản pháp lý — {first['so_van_ban']}",
            "policy_refs": df["so_van_ban"].head(4).tolist(),
            "bullets": [
                {"label": "Văn bản", "text": f"{first['so_van_ban']} ({first['co_quan_ban_hanh']}, hiệu lực {first['hieu_luc']}): {first['ten_van_ban']}."},
                {"label": "Nội dung chính", "text": str(first["noi_dung_chinh"])},
            ],
        }

    if code == "TICKER_COMPARISON":
        top_liq = df.iloc[0]
        valid_pe = df[df["pe"].notna() & (df["pe"] > 0)] if "pe" in df.columns else pd.DataFrame()
        best_roe = df.loc[df["roe_pct"].idxmax()] if "roe_pct" in df.columns and df["roe_pct"].notna().any() else top_liq
        low_pe = valid_pe.loc[valid_pe["pe"].idxmin()] if not valid_pe.empty else top_liq
        best_ret = df.loc[df["loi_suat_ky_pct"].idxmax()] if "loi_suat_ky_pct" in df.columns and df["loi_suat_ky_pct"].notna().any() else top_liq
        best_f = df.loc[df["rong_ngoai_ty"].idxmax()]
        tickers_lbl = ", ".join(df["ma_cp"].astype(str).tolist())
        return {
            "title": f"So sánh trực tiếp — {tickers_lbl}",
            "policy_refs": refs,
            "bullets": [
                {"label": "Thanh khoản & Giá", "text": f"{top_liq['ma_cp']} dẫn đầu GTGD ({_fmt(top_liq['gtgd_nghin_ty'])} nghìn tỷ); {best_ret['ma_cp']} giữ giá tốt nhất kỳ ({'+' if best_ret['loi_suat_ky_pct'] > 0 else ''}{_fmt(best_ret['loi_suat_ky_pct'])}%)."},
                {"label": "Định giá & Ngoại", "text": f"P/E thấp nhất: {low_pe['ma_cp']} ({_fmt(low_pe['pe'])}x) · ROE cao nhất: {best_roe['ma_cp']} ({_fmt(best_roe['roe_pct'])}%) · Dòng tiền ngoại tốt nhất: {best_f['ma_cp']} ({'+' if best_f['rong_ngoai_ty'] > 0 else ''}{_fmt(best_f['rong_ngoai_ty'], 1)} tỷ)."},
            ],
        }

    if code == "TICKER_PROFILE":
        tk = intent.entities.ticker or ""
        first_row = df.iloc[0]
        tot_t = float(first_row["_exact_total_gtgd"]) if "_exact_total_gtgd" in df.columns and pd.notna(first_row["_exact_total_gtgd"]) else float(df["gtgd_nghin_ty"].sum())
        tot_f = float(first_row["_exact_total_foreign"]) if "_exact_total_foreign" in df.columns and pd.notna(first_row["_exact_total_foreign"]) else float(df["rong_ngoai_ty"].sum())
        last_close = float(first_row["_last_close_price"]) if "_last_close_price" in df.columns and pd.notna(first_row["_last_close_price"]) else float(df.iloc[-1]["gia_tb"])
        if "_period_return_pct" in df.columns and pd.notna(first_row["_period_return_pct"]):
            chg_pct = float(first_row["_period_return_pct"])
        else:
            first_p = float(df.iloc[0]["gia_tb"])
            last_p = float(df.iloc[-1]["gia_tb"])
            chg_pct = ((last_p - first_p) / first_p * 100.0) if first_p else 0.0
        peak_m = df.loc[df["gtgd_nghin_ty"].idxmax()]
        bullets = [
            {"label": "Giá & Thanh khoản", "text": f"Trong {len(df)} tháng: tổng GTGD đạt {_fmt(tot_t)} nghìn tỷ (đỉnh tháng {peak_m['thang']}: {_fmt(peak_m['gtgd_nghin_ty'])} nghìn tỷ); giá đóng cửa chốt kỳ {_fmt(last_close, 0)} VND (lợi suất kỳ {'+' if chg_pct > 0 else ''}{_fmt(chg_pct)}%)."},
            {"label": "Dòng tiền ngoại", "text": f"Lũy kế khối ngoại giao dịch ròng ở {tk}: {'+' if tot_f > 0 else ''}{_fmt(tot_f, 1)} tỷ VND."},
        ]
        if "_ky_bctc" in df.columns and pd.notna(first_row["_ky_bctc"]):
            pe_txt = f"{_fmt(first_row['_pe'])}x" if pd.notna(first_row.get("_pe")) and float(first_row["_pe"]) > 0 else "—"
            pb_txt = f"{_fmt(first_row['_pb'])}x" if pd.notna(first_row.get("_pb")) and float(first_row["_pb"]) > 0 else "—"
            roe_txt = f"{_fmt(first_row['_roe_pct'])}%" if pd.notna(first_row.get("_roe_pct")) else "—"
            bullets.append(
                {
                    "label": f"Định giá (BCTC {first_row['_ky_bctc']})",
                    "text": f"P/E: {pe_txt} · P/B: {pb_txt} · ROE: {roe_txt}.",
                }
            )
        return {
            "title": f"Hồ sơ giao dịch & định giá — {tk}{scope_txt}",
            "policy_refs": refs,
            "bullets": bullets,
        }

    # Mặc định: TOP_TURNOVER hoặc FREEFORM_AI
    top1 = df.iloc[0]
    if "ma_cp" in df.columns and "gtgd_nghin_ty" in df.columns:
        show_n = min(len(df), 5)
        top_list = ", ".join(
            f"{i+1}. {r['ma_cp']} ({_fmt(r['gtgd_nghin_ty'])} nghìn tỷ)"
            for i, (_, r) in enumerate(df.head(show_n).iterrows())
        )
        top_shown_share = df.head(show_n)["ty_trong_pct"].sum() if "ty_trong_pct" in df.columns else None
        sum_share = df["ty_trong_pct"].sum() if "ty_trong_pct" in df.columns else None
        if top_shown_share is not None and len(df) > show_n:
            share_txt = f" — riêng Top {show_n} chiếm {_fmt(top_shown_share)}% (toàn bộ Top {len(df)} trong bảng chiếm {_fmt(sum_share)}% tổng GTGD nhóm đang lọc)"
        elif top_shown_share is not None:
            share_txt = f" — chiếm {_fmt(top_shown_share)}% tổng GTGD nhóm đang lọc"
        else:
            share_txt = ""
        bullets = [
            {"label": "Kết quả chính", "text": f"{top_list}{share_txt}."},
        ]
        if "rong_ngoai_ty" in df.columns:
            best_f = df.loc[df["rong_ngoai_ty"].idxmax()]
            worst_f = df.loc[df["rong_ngoai_ty"].idxmin()]
            bullets.append(
                {
                    "label": "Dòng tiền ngoại trong Top",
                    "text": f"Tích cực nhất là {best_f['ma_cp']} ({'+' if best_f['rong_ngoai_ty'] > 0 else ''}{_fmt(best_f['rong_ngoai_ty'], 1)} tỷ); chịu áp lực xả mạnh nhất là {worst_f['ma_cp']} ({_fmt(worst_f['rong_ngoai_ty'], 1)} tỷ).",
                }
            )
        else:
            last_row = df.iloc[-1]
            bullets.append(
                {
                    "label": "Độ tập trung",
                    "text": f"Mã dẫn đầu {top1['ma_cp']} ({_fmt(top1['gtgd_nghin_ty'])} nghìn tỷ) cao gấp {_fmt(top1['gtgd_nghin_ty'] / max(float(last_row['gtgd_nghin_ty'] or 1), 0.01), 1)} lần mã xếp cuối Top ({last_row['ma_cp']}).",
                }
            )
        return {
            "title": f"Top {len(df)} thanh khoản{scope_txt}",
            "policy_refs": refs,
            "bullets": bullets,
        }

    return {
        "title": f"Kết quả tra cứu{scope_txt}",
        "policy_refs": refs,
        "bullets": [
            {"label": "Kết quả", "text": f"Trả về {len(df)} dòng dữ liệu thực tế từ kho dữ liệu VN30."},
            {"label": "Chi tiết", "text": "Bấm 'Xem trên biểu đồ →' để đối chiếu đầy đủ bảng số liệu và câu lệnh SQL."},
        ],
    }


def build_chart_config(intent: QueryIntent, df: pd.DataFrame) -> Dict[str, Any]:
    """Sinh payload cấu hình biểu đồ cho Apache ECharts ở Frontend."""
    if df.empty:
        return {"type": "none", "title": intent.intent_title, "subtitle": "Không có dữ liệu hiển thị"}

    code = intent.intent_code

    if code == "FOREIGN_NET_RANKING" and "rong_ngoai_ty" in df.columns:
        sells = df[df["rong_ngoai_ty"] < 0].sort_values("rong_ngoai_ty", ascending=True).head(5)
        buys = df[df["rong_ngoai_ty"] > 0].sort_values("rong_ngoai_ty", ascending=False).head(5)
        combined = pd.concat([buys.iloc[::-1], sells.iloc[::-1]], ignore_index=True)
        return {
            "type": "diverging_bar",
            "title": "Mua / Bán ròng khối ngoại theo mã (tỷ VND)",
            "subtitle": "Top 5 bán ròng mạnh nhất so với Top 5 mua ròng nhiều nhất",
            "unit": "tỷ VND",
            "categories": combined["ma_cp"].tolist(),
            "values": [round(float(v), 2) for v in combined["rong_ngoai_ty"].tolist()],
        }

    if code == "FOREIGN_MONTHLY_TREND" and "thang" in df.columns:
        return {
            "type": "bar_line",
            "title": "Mua / Bán ròng khối ngoại theo tháng (tỷ VND)",
            "subtitle": "Cột: Ròng theo tháng  •  Đường: Lũy kế",
            "unit": "tỷ VND",
            "categories": df["thang"].tolist(),
            "bar_name": "Ròng theo tháng",
            "bar_values": [round(float(v), 2) for v in df["rong_ngoai_ty"].tolist()],
            "line_name": "Lũy kế",
            "line_values": [round(float(v), 2) for v in df["luy_ke_ty"].tolist()],
        }

    if code == "VALUATION_MATRIX" and {"pe", "roe_pct", "ma_cp"}.issubset(df.columns):
        med_x = float(df["_med_pe"].iloc[0]) if "_med_pe" in df.columns and pd.notna(df["_med_pe"].iloc[0]) else float(df["pe"].median())
        med_y = float(df["_med_roe"].iloc[0]) if "_med_roe" in df.columns and pd.notna(df["_med_roe"].iloc[0]) else float(df["roe_pct"].median())
        return {
            "type": "scatter",
            "title": "Ma trận định giá P/E và ROE (%)",
            "subtitle": "Đường nét đứt thể hiện trung vị P/E và trung vị ROE",
            "x_label": "P/E (lần)",
            "y_label": "ROE (%)",
            "median_x": round(med_x, 2),
            "median_y": round(med_y, 2),
            "points": [
                {
                    "ticker": str(r["ma_cp"]),
                    "sector": str(r["nganh"]),
                    "group": str(r["phan_nhom"]),
                    "x": round(float(r["pe"]), 2),
                    "y": round(float(r["roe_pct"]), 2),
                }
                for _, r in df.iterrows()
            ],
        }

    if code == "TECHNICAL_SMA20" and "lech_sma20_pct" in df.columns:
        # Lấy top 6 dương và top 6 âm để biểu đồ gọn, rõ
        top_part = pd.concat([df.head(6), df.tail(6)]).drop_duplicates(subset=["ma_cp"]).sort_values("lech_sma20_pct")
        return {
            "type": "diverging_bar",
            "title": "Độ lệch giá đóng cửa so với SMA20 (%)",
            "subtitle": f"Phiên chốt {df.iloc[0]['ngay_chot']} (hiển thị các mã biến động nổi bật nhất)",
            "unit": "%",
            "categories": top_part["ma_cp"].tolist(),
            "values": [round(float(v), 2) for v in top_part["lech_sma20_pct"].tolist()],
        }

    if code == "SECTOR_FLOW" and "nganh" in df.columns:
        ordered = df.sort_values("gtgd_nghin_ty", ascending=True)
        return {
            "type": "hbar",
            "title": "Tổng giá trị giao dịch theo nhóm ngành ICB (nghìn tỷ VND)",
            "subtitle": "Sắp xếp theo quy mô thanh khoản giảm dần",
            "unit": "nghìn tỷ",
            "categories": ordered["nganh"].tolist(),
            "values": [round(float(v), 2) for v in ordered["gtgd_nghin_ty"].tolist()],
        }

    if code == "SECTOR_ROTATION" and {"quy", "nganh", "ty_trong_quy_pct"}.issubset(df.columns):
        quarters = sorted(df["quy"].unique().tolist())
        top_sectors = df.groupby("nganh")["gtgd_nghin_ty"].sum().sort_values(ascending=False).head(6).index.tolist()
        series = []
        for sec in top_sectors:
            sub = df[df["nganh"] == sec].set_index("quy")["ty_trong_quy_pct"]
            series.append({"name": sec, "values": [round(float(sub.get(q, 0.0)), 2) for q in quarters]})
        return {
            "type": "stacked_bar",
            "title": "Tỷ trọng thanh khoản theo quý — Top 6 ngành (%)",
            "subtitle": "Luân chuyển dòng tiền qua các quý",
            "unit": "%",
            "categories": quarters,
            "series": series,
        }

    if code == "WEEKDAY_EFFECT" and "ngay_trong_tuan" in df.columns:
        return {
            "type": "bar_line",
            "title": "Giao dịch khối ngoại & Thanh khoản theo ngày trong tuần",
            "subtitle": "Cột: Ròng khối ngoại (tỷ VND)  •  Đường: Tổng GTGD (nghìn tỷ)",
            "unit": "tỷ VND",
            "categories": df["ngay_trong_tuan"].tolist(),
            "bar_name": "Ròng khối ngoại (tỷ)",
            "bar_values": [round(float(v), 2) for v in df["rong_ngoai_ty"].tolist()],
            "line_name": "GTGD (nghìn tỷ)",
            "line_values": [round(float(v), 2) for v in df["gtgd_nghin_ty"].tolist()],
        }

    if code == "FOREIGN_LAG_IMPACT" and "nhom_dong_tien" in df.columns:
        return {
            "type": "diverging_bar",
            "title": "Biến động giá bình quân tại T+2 theo nhóm dòng tiền ngoại (%)",
            "subtitle": "Đo lường độ trễ phản ứng giá sau phiên khối ngoại mua/bán ròng",
            "unit": "%",
            "categories": df["nhom_dong_tien"].tolist(),
            "values": [round(float(v), 3) for v in df["tb_t2_pct"].tolist()],
        }

    if code == "TURNOVER_VELOCITY" and "vong_quay_pct" in df.columns:
        ordered = df.sort_values("vong_quay_pct", ascending=True)
        return {
            "type": "hbar",
            "title": "Vận tốc vòng quay cổ phiếu (%)",
            "subtitle": "Tỷ lệ tổng khối lượng giao dịch / cổ phiếu lưu hành",
            "unit": "%",
            "categories": ordered["ma_cp"].tolist(),
            "values": [round(float(v), 2) for v in ordered["vong_quay_pct"].tolist()],
        }

    if code == "TICKER_COMPARISON" and "ma_cp" in df.columns:
        tickers_list = df["ma_cp"].astype(str).tolist()
        return {
            "type": "grouped_bar",
            "title": f"So sánh đa chỉ tiêu ({', '.join(tickers_list)})",
            "subtitle": "Trục trái: GTGD (nghìn tỷ)  •  Trục phải: ROE (%) & Lợi suất kỳ (%)",
            "unit": "Trục kép: nghìn tỷ / %",
            "left_axis_name": "nghìn tỷ",
            "right_axis_name": "%",
            "categories": tickers_list,
            "series": [
                {
                    "name": "GTGD (nghìn tỷ)",
                    "yAxisIndex": 0,
                    "values": [round(float(x or 0), 2) for x in df["gtgd_nghin_ty"].tolist()],
                },
                {
                    "name": "ROE (%)",
                    "yAxisIndex": 1,
                    "values": [round(float(x or 0), 2) for x in df["roe_pct"].fillna(0).tolist()],
                },
                {
                    "name": "Lợi suất kỳ (%)",
                    "yAxisIndex": 1,
                    "values": [round(float(x or 0), 2) for x in df["loi_suat_ky_pct"].fillna(0).tolist()],
                },
            ],
        }

    if code == "TICKER_PROFILE" and "thang" in df.columns:
        return {
            "type": "bar_line",
            "title": f"Diễn biến giá bình quân & GTGD theo tháng — {intent.entities.ticker}",
            "subtitle": "Cột: GTGD (nghìn tỷ)  •  Đường: Giá TB (VND)",
            "unit": "nghìn tỷ",
            "categories": df["thang"].tolist(),
            "bar_name": "GTGD (nghìn tỷ)",
            "bar_values": [round(float(v), 2) for v in df["gtgd_nghin_ty"].tolist()],
            "line_name": "Giá TB (VND)",
            "line_values": [round(float(v), 2) for v in df["gia_tb"].tolist()],
        }

    if code == "LEGAL_POLICY":
        return {"type": "none", "title": "Danh mục quy định & văn bản pháp lý", "subtitle": "Xem chi tiết bảng văn bản bên cạnh"}

    # Fallback chung: tìm cột danh mục đầu tiên và cột số đầu tiên
    if "ma_cp" in df.columns and "gtgd_nghin_ty" in df.columns:
        ordered = df.sort_values("gtgd_nghin_ty", ascending=True)
        return {
            "type": "hbar",
            "title": "Giá trị giao dịch theo mã (nghìn tỷ VND)",
            "subtitle": f"Top {len(ordered)} mã theo phạm vi lọc hiện tại",
            "unit": "nghìn tỷ",
            "categories": ordered["ma_cp"].tolist(),
            "values": [round(float(v), 2) for v in ordered["gtgd_nghin_ty"].tolist()],
        }

    # Auto-Chart Inference cho câu hỏi tự do (FREEFORM_AI / Gemini Text-to-SQL)
    num_cols = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
    cat_cols = [c for c in df.columns if c not in num_cols]
    if cat_cols and num_cols:
        sub = df.head(20)
        cat_col = cat_cols[0]
        cat_lower = cat_col.lower()
        is_time_col = any(k in cat_lower for k in ["date", "ngay", "thang", "month", "quy", "quarter", "year"])

        # 1. Cột thời gian + 2 cột số -> Bar + Line
        if is_time_col and len(num_cols) >= 2:
            return {
                "type": "bar_line",
                "title": intent.intent_title,
                "subtitle": f"Cột: {num_cols[0]}  •  Đường: {num_cols[1]}",
                "unit": "",
                "categories": [str(x) for x in sub[cat_col].tolist()],
                "bar_name": num_cols[0],
                "bar_values": [round(float(x or 0), 2) for x in sub[num_cols[0]].fillna(0).tolist()],
                "line_name": num_cols[1],
                "line_values": [round(float(x or 0), 2) for x in sub[num_cols[1]].fillna(0).tolist()],
            }

        # 2. Cột thời gian + 1 cột số -> Line Chart
        if is_time_col:
            return {
                "type": "line",
                "title": intent.intent_title,
                "subtitle": f"Xu hướng theo {cat_col}: {num_cols[0]}",
                "unit": "",
                "categories": [str(x) for x in sub[cat_col].tolist()],
                "line_name": num_cols[0],
                "values": [round(float(x or 0), 2) for x in sub[num_cols[0]].fillna(0).tolist()],
            }

        # 3. Cột nhãn + 1 cột số có cả âm và dương -> Diverging Bar
        vals = [round(float(x or 0), 2) for x in sub.head(12)[num_cols[0]].fillna(0).tolist()]
        cats = [str(x) for x in sub.head(12)[cat_col].tolist()]
        has_pos = any(v > 0 for v in vals)
        has_neg = any(v < 0 for v in vals)
        if has_pos and has_neg:
            return {
                "type": "diverging_bar",
                "title": intent.intent_title,
                "subtitle": f"Chỉ số phân hóa âm/dương: {num_cols[0]}",
                "unit": "",
                "categories": cats[::-1],
                "values": vals[::-1],
            }

        # 4. Mặc định: Horizontal Bar Chart
        return {
            "type": "hbar",
            "title": intent.intent_title,
            "subtitle": f"Chỉ số: {num_cols[0]}",
            "unit": "",
            "categories": cats[::-1],
            "values": vals[::-1],
        }

    return {"type": "none", "title": intent.intent_title, "subtitle": "Hiển thị dạng bảng"}
