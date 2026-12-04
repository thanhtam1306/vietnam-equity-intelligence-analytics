import os
import sys
import json
import base64
import io
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

if sys.stdout.encoding.lower() != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

def fig_to_base64(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format='png', dpi=130, bbox_inches='tight')
    buf.seek(0)
    img_b64 = base64.b64encode(buf.read()).decode('utf-8')
    plt.close(fig)
    return img_b64

def run_advanced_analysis():
    print("Bắt đầu tính toán tương quan và ngoại lai...")

    df_daily = pd.read_parquet('data/processed/fact_daily_trading.parquet')
    df_foreign = pd.read_parquet('data/processed/fact_foreign_trading.parquet')
    df_company = pd.read_parquet('data/processed/dim_company.parquet')
    df_sector = pd.read_parquet('data/processed/dim_sector.parquet')
    df_fin = pd.read_parquet('data/processed/fact_financial_ratios.parquet')

    df = df_daily.merge(df_foreign, on=['trading_date', 'ticker']).merge(df_company, on='ticker').merge(df_sector, on='sector_id')
    df['active_buy_ratio'] = df['active_buy_volume'] / np.maximum(df['volume'], 1)
    df['foreign_turnover_ratio'] = df['foreign_net_value_vnd'] / np.maximum(df['turnover_vnd'], 1)

    # 1. TÍNH MA TRẬN TƯƠNG QUAN
    corr_cols = ['pct_change', 'turnover_vnd', 'volume', 'active_buy_ratio', 'foreign_net_value_vnd', 'foreign_turnover_ratio']
    col_labels = ['% Bien Dong Gia', 'GT Giao Dich', 'Khoi Luong', 'Ty Le Mua CD', 'GT Khoi Ngoai Net', 'Ty Trong Ngoai Net']
    corr_matrix = df[corr_cols].corr()

    # VẼ BIỂU ĐỒ 5: HEATMAP CORRELATION
    fig5, ax5 = plt.subplots(figsize=(8, 6))
    cax = ax5.matshow(corr_matrix, cmap='coolwarm', vmin=-1, vmax=1)
    fig5.colorbar(cax, fraction=0.046, pad=0.04)

    ax5.set_xticks(range(len(col_labels)))
    ax5.set_yticks(range(len(col_labels)))
    ax5.set_xticklabels(col_labels, rotation=45, ha='left', fontsize=9)
    ax5.set_yticklabels(col_labels, fontsize=9)

    for i in range(len(corr_cols)):
        for j in range(len(corr_cols)):
            val = corr_matrix.iloc[i, j]
            ax5.text(j, i, f'{val:.2f}', ha='center', va='center', color='black' if abs(val) < 0.6 else 'white', fontweight='bold', fontsize=9.5)

    ax5.set_title('Ma Tran Tuong Quan Pearson Giua Cac Bien So Giao Dich (7,530 Phien)', fontsize=12, fontweight='bold', pad=25)
    img_b64_corr = fig_to_base64(fig5)

    # 2. PHÂN TÍCH NGOẠI LAI (ANOMALIES & VOLATILITY)
    daily_mkt = df.groupby('trading_date').agg({
        'turnover_vnd': 'sum',
        'volume': 'sum',
        'foreign_net_value_vnd': 'sum',
        'pct_change': 'mean'
    }).reset_index()

    mean_to = daily_mkt['turnover_vnd'].mean()
    std_to = daily_mkt['turnover_vnd'].std()

    # VẼ BIỂU ĐỒ 6: PHÂN PHỐI THANH KHOẢN & CÁC PHIÊN VƯỢT NGƯỠNG +2 SIGMA (OUTLIERS)
    fig6, ax6 = plt.subplots(figsize=(10, 4.5))
    dates = pd.to_datetime(daily_mkt['trading_date'])
    to_billions = daily_mkt['turnover_vnd'] / 1e9

    ax6.plot(dates, to_billions, color='#1f77b4', linewidth=1.2, label='GTGD Hang Ngay (Ty VND)')
    ax6.axhline(mean_to / 1e9, color='green', linestyle='--', linewidth=1, label=f'Trung binh ({mean_to/1e9:,.0f} ty)')
    ax6.axhline((mean_to + 2*std_to) / 1e9, color='red', linestyle=':', linewidth=1.2, label=f'Nguong Dot Bien +2 Sigma ({(mean_to + 2*std_to)/1e9:,.0f} ty)')

    outliers = daily_mkt[daily_mkt['turnover_vnd'] > (mean_to + 2*std_to)]
    for _, r in outliers.iterrows():
        d = pd.to_datetime(r['trading_date'])
        val = r['turnover_vnd'] / 1e9
        ax6.scatter(d, val, color='red', s=45, zorder=5)
        ax6.annotate(f"{r['trading_date'][5:]}: {val:,.0f}B", (d, val), textcoords="offset points", xytext=(0, 6), ha='center', fontsize=8, fontweight='bold', color='#b71c1c')

    ax6.set_title('Dien Bien Thanh Khoan Toan Thi Truong & Nhan Dien Cac Phien Dot Bien (+2 Sigma)', fontsize=12, fontweight='bold', pad=12)
    ax6.set_ylabel('Gia tri giao dich (Ty VND)', fontsize=10)
    ax6.legend(loc='upper right', fontsize=8.5)
    img_b64_outliers = fig_to_base64(fig6)

    print(f"Hoàn thành tính toán. Số phiên ngoại lai vượt +2 sigma: {len(outliers)}")
    return img_b64_corr, img_b64_outliers, corr_matrix, outliers, daily_mkt

if __name__ == '__main__':
    run_advanced_analysis()
