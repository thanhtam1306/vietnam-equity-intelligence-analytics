"""
HỆ THỐNG MÔ PHỎNG DỮ LIỆU ĐỘNG HẰNG NGÀY (DAILY INGESTION SIMULATOR)
Dự án: Vietnam Equity Market Intelligence & Capital Flow Analytics

Script này mô phỏng luồng dữ liệu mới đổ về sau mỗi phiên giao dịch:
- Đọc giá đóng cửa phiên gần nhất của từng mã
- Mô phỏng phiên giao dịch tiếp theo dựa trên biến động thị trường thực tế
- Ghi dữ liệu phiên mới vào thư mục `data/incoming/` hoặc nạp tăng dần (Incremental Load)
"""

import os
import argparse
import pandas as pd
import numpy as np
from datetime import datetime, timedelta

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(BASE_DIR, 'data', 'raw')
INCOMING_DIR = os.path.join(BASE_DIR, 'data', 'incoming')
os.makedirs(INCOMING_DIR, exist_ok=True)

def simulate_next_trading_day():
    daily_file = os.path.join(RAW_DIR, 'fact_daily_trading.csv')
    foreign_file = os.path.join(RAW_DIR, 'fact_foreign_trading.csv')
    company_file = os.path.join(RAW_DIR, 'dim_company.csv')
    
    if not os.path.exists(daily_file):
        print(f"[ERROR] Khong tim thay tep nguon tai {daily_file}")
        return
        
    df_daily = pd.read_csv(daily_file)
    df_company = pd.read_csv(company_file)
    
    # Lay ngay giao dich cuoi cung
    last_date_str = df_daily['trading_date'].max()
    last_date = datetime.strptime(last_date_str, '%Y-%m-%d')
    
    # Tim ngay lam viec tiep theo (bo qua T7, CN)
    next_date = last_date + timedelta(days=1)
    while next_date.weekday() >= 5:
        next_date += timedelta(days=1)
    next_date_str = next_date.strftime('%Y-%m-%d')
    
    print(f"[*] Dang tao du lieu phien giao dich moi cho ngay: {next_date_str}...")
    
    # Lay gia dong cua gan nhat cua tung ma
    latest_records = df_daily[df_daily['trading_date'] == last_date_str]
    last_prices = dict(zip(latest_records['ticker'], latest_records['close_price']))
    
    new_daily_records = []
    new_foreign_records = []
    
    market_mood = np.random.normal(0.001, 0.01)
    
    for _, comp in df_company.iterrows():
        ticker = comp['ticker']
        sec = comp['sector_id']
        ref_price = last_prices.get(ticker, 50000)
        
        # Bien dong gia (-7% den +7%)
        pct_change = market_mood + np.random.normal(0.0, 0.018)
        pct_change = max(-0.069, min(0.069, pct_change))
        
        close_price = round(ref_price * (1 + pct_change) / 100) * 100
        open_price = round(ref_price * (1 + np.random.normal(0, 0.005)) / 100) * 100
        high_price = max(open_price, close_price, round(ref_price * (1 + abs(pct_change) * 1.2) / 100) * 100)
        low_price = min(open_price, close_price, round(ref_price * (1 - abs(pct_change) * 1.2) / 100) * 100)
        
        base_vol = 3000000 if 'BANK' in sec or ticker in ['HPG', 'SSI', 'VND'] else 800000
        vol = int(base_vol * np.random.lognormal(0, 0.4))
        turnover_vnd = int(vol * close_price)
        
        buy_ratio = max(0.2, min(0.8, 0.5 + pct_change * 3))
        active_buy_vol = int(vol * buy_ratio)
        active_sell_vol = vol - active_buy_vol
        
        new_daily_records.append({
            'trading_date': next_date_str,
            'ticker': ticker,
            'open_price': open_price,
            'high_price': high_price,
            'low_price': low_price,
            'close_price': close_price,
            'reference_price': ref_price,
            'price_change': close_price - ref_price,
            'pct_change': round(((close_price - ref_price) / ref_price) * 100, 2),
            'volume': vol,
            'turnover_vnd': turnover_vnd,
            'active_buy_volume': active_buy_vol,
            'active_sell_volume': active_sell_vol
        })
        
        f_vol = int(vol * np.random.uniform(0.05, 0.25))
        f_buy_ratio = np.random.uniform(0.2, 0.8)
        f_buy_vol = int(f_vol * f_buy_ratio)
        f_sell_vol = f_vol - f_buy_vol
        f_buy_val = int(f_buy_vol * close_price)
        f_sell_val = int(f_sell_vol * close_price)
        
        new_foreign_records.append({
            'trading_date': next_date_str,
            'ticker': ticker,
            'foreign_buy_volume': f_buy_vol,
            'foreign_sell_volume': f_sell_vol,
            'foreign_buy_value_vnd': f_buy_val,
            'foreign_sell_value_vnd': f_sell_val,
            'foreign_net_value_vnd': f_buy_val - f_sell_val
        })
        
    df_new_daily = pd.DataFrame(new_daily_records)
    df_new_foreign = pd.DataFrame(new_foreign_records)
    
    # Luu file vao thu muc incoming cho ngay moi
    batch_daily_path = os.path.join(INCOMING_DIR, f'daily_feed_{next_date_str}.csv')
    batch_foreign_path = os.path.join(INCOMING_DIR, f'foreign_feed_{next_date_str}.csv')
    
    df_new_daily.to_csv(batch_daily_path, index=False, encoding='utf-8-sig')
    df_new_foreign.to_csv(batch_foreign_path, index=False, encoding='utf-8-sig')
    
    # Append truc tiep vao fact_daily_trading va fact_foreign_trading
    df_new_daily.to_csv(daily_file, mode='a', header=False, index=False, encoding='utf-8-sig')
    df_new_foreign.to_csv(foreign_file, mode='a', header=False, index=False, encoding='utf-8-sig')
    
    print(f"[THANH CONG] Da tao xong 30 ban ghi moi cho ngay {next_date_str}!")
    print(f"  + Tep batch incoming: {batch_daily_path}")
    print(f"  + Da cap nhat tang dan (Incremental Load) vao kho {daily_file}")

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="Tao du lieu phien giao dich moi")
    parser.add_argument('--sessions', type=int, default=1, help="So luong phien muon tao tiep theo")
    args = parser.parse_args()
    
    for i in range(args.sessions):
        simulate_next_trading_day()
