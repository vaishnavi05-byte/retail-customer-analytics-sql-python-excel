"""Refresh the aggregate-only SKU concentration curve from the read-only analyst snapshot.

Run python scripts/export_concentration.py after rebuilding copilot/retail.db.
Use --check to verify the published JSON, including every supported cutoff.
"""
from argparse import ArgumentParser
from contextlib import closing
import json
from pathlib import Path
import sqlite3

ROOT = Path(__file__).resolve().parents[1]
DATABASE = ROOT / "copilot" / "retail.db"
OUTPUT = ROOT / "web" / "concentration.json"
MAX_RANK = 1000
NEXT_GROUP = 50

# The 50 points beyond the selector limit support an exact "next 50" at every rank.
CURVE = """
    SELECT SUM(net) OVER (
        ORDER BY net DESC, sku ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    )
    FROM products
    ORDER BY net DESC, sku
    LIMIT ?
"""
LEADING = """
    SELECT SUM(net)
    FROM (SELECT net FROM products ORDER BY net DESC, sku LIMIT ?)
"""


def export():
    with closing(sqlite3.connect(DATABASE.as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        count, total = db.execute("SELECT COUNT(*), SUM(net) FROM products").fetchone()
        if total != db.execute("SELECT SUM(net) FROM months").fetchone()[0] or total <= 0:
            raise ValueError("Product and monthly sales must reconcile before exporting.")
        if count < MAX_RANK + NEXT_GROUP:
            raise ValueError("The SKU ranking is incomplete.")
        curve = [0] + [row[0] for row in db.execute(CURVE, (MAX_RANK + NEXT_GROUP,))]
        for rank, pence in enumerate(curve[1:], 1):
            if not isinstance(pence, int) or pence != db.execute(LEADING, (rank,)).fetchone()[0]:
                raise ValueError(f"Top {rank} differs from the analyst SQL.")
        return {"skuCount": count, "netPence": total, "cumulativePence": curve}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Compare the existing JSON without writing")
    args = parser.parse_args()
    payload = export()
    encoded = json.dumps(payload, separators=(",", ":")) + "\n"
    if args.check:
        if OUTPUT.read_text(encoding="utf-8") != encoded:
            raise SystemExit("Stale concentration data. Run python scripts/export_concentration.py.")
    else:
        OUTPUT.write_text(encoded, encoding="utf-8", newline="\n")
    print(f"Verified {len(payload['cumulativePence']) - 1:,} cumulative totals "
          f"against SQL for {payload['skuCount']:,} stock codes.")


if __name__ == "__main__":
    main()
