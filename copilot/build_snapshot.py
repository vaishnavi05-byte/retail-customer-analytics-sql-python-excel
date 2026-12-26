"""Build compact, aggregate-only tables from the project's existing SQLite database."""
from contextlib import closing
from pathlib import Path
import os
import sqlite3
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DB = ROOT / "data/processed/retail.sqlite"
OUT = HERE / "retail.db"


def build():
    if not DB.is_file():
        raise SystemExit("Build the retail database with scripts/pipeline.py first.")
    tables = {
        "products": """SELECT stock_code AS sku, SUM(sales_pence) AS sales,
            SUM(credit_pence) AS credits, SUM(sales_pence-credit_pence) AS net
            FROM v_lines GROUP BY stock_code ORDER BY stock_code""",
        "months": """SELECT month, SUM(sales_pence) AS sales, SUM(credit_pence) AS credits,
            SUM(sales_pence-credit_pence) AS net FROM v_lines GROUP BY month ORDER BY month""",
        "repeat_cohorts": (ROOT / "sql/06_repeat_90_days.sql").read_text(encoding="utf-8"),
        "segments": """SELECT segment, COUNT(*) AS customers, SUM(monetary_pence) AS sales
            FROM (""" + (ROOT / "sql/04_customer_rfm.sql").read_text(
                encoding="utf-8").strip().rstrip(";") + ") GROUP BY segment ORDER BY segment"
    }
    with tempfile.NamedTemporaryFile(dir=HERE, delete=False) as f:
        path = Path(f.name)
    try:
        with closing(sqlite3.connect(DB.as_uri() + "?mode=ro", uri=True)) as src, \
                closing(sqlite3.connect(path)) as dest:
            src.execute("PRAGMA query_only = ON")
            src.execute("BEGIN")
            with dest:
                for table, sql in tables.items():
                    result = src.execute(sql)
                    cols = [row[0] for row in result.description]
                    # Table and column names come from the fixed queries above.
                    dest.execute(f"CREATE TABLE {table} ({', '.join(cols)})")
                    marks = ", ".join("?" for _ in cols)
                    dest.executemany(f"INSERT INTO {table} VALUES ({marks})", result)
                dest.execute("CREATE INDEX product_rank ON products(net DESC, sku)")
                for table in ("products", "months"):
                    sums = dest.execute(f"SELECT SUM(sales), SUM(credits), SUM(net) FROM {table}").fetchone()
                    if sums != (965554463, 30459742, 935094721):
                        raise ValueError(f"{table}: totals differ from the published reporting window.")
        os.replace(path, OUT)
    finally:
        path.unlink(missing_ok=True)


if __name__ == "__main__":
    build()
