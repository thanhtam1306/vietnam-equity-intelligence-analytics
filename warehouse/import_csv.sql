\copy dim_sector FROM 'C:/vietnam-equity-intelligence-analytics/data/processed/dim_sector.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8');
\copy dim_date FROM 'C:/vietnam-equity-intelligence-analytics/data/processed/dim_date.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8');
\copy dim_company FROM 'C:/vietnam-equity-intelligence-analytics/data/processed/dim_company.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8');
\copy dim_legal_policy FROM 'C:/vietnam-equity-intelligence-analytics/data/processed/dim_legal_policy.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8');
\copy fact_daily_trading FROM 'C:/vietnam-equity-intelligence-analytics/data/processed/fact_daily_trading.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8');
\copy fact_foreign_trading FROM 'C:/vietnam-equity-intelligence-analytics/data/processed/fact_foreign_trading.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8');
\copy fact_financial_ratios FROM 'C:/vietnam-equity-intelligence-analytics/data/processed/fact_financial_ratios.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8');
