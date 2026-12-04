"""Run one of the delivered analytical SQL files against the rebuilt database."""
import argparse
from pathlib import Path
import sqlite3
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument('query',choices=[p.name for p in sorted((ROOT/'sql').glob('*.sql')) if p.name[:2] not in ('00','01')])
parser.add_argument('--out',type=Path,help='Optional CSV output path')
args=parser.parse_args()
db=ROOT/'data/processed/retail.sqlite'
if not db.exists():
    parser.error('Run scripts/download_data.py and scripts/pipeline.py first')
with sqlite3.connect(f'{db.as_uri()}?mode=ro',uri=True) as con:
    df=pd.read_sql_query((ROOT/'sql'/args.query).read_text(),con)
if args.out:
    df.to_csv(args.out,index=False)
print(df.to_string(index=False,max_rows=30))
