-- SQLite 3.35+. Amounts are integer GBP pence, never floating point money.
-- Grain: one original spreadsheet row. Exact duplicate rows remain separate.
CREATE TABLE classified_lines (
    source_row INTEGER PRIMARY KEY,
    invoice_no TEXT NOT NULL,
    stock_code TEXT NOT NULL,
    description TEXT,
    quantity INTEGER NOT NULL,
    invoice_date TEXT NOT NULL,
    unit_price REAL NOT NULL,
    customer_id TEXT,
    country TEXT NOT NULL,
    amount_pence INTEGER NOT NULL,
    classification TEXT NOT NULL,
    duplicate_flag INTEGER NOT NULL CHECK(duplicate_flag IN (0,1))
);
CREATE INDEX ix_invoice ON classified_lines(invoice_no);
CREATE INDEX ix_customer_date ON classified_lines(customer_id, invoice_date);
CREATE INDEX ix_country_date ON classified_lines(country, invoice_date);
