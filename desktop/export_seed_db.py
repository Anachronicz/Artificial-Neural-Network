# -*- encoding: utf-8 -*-
"""
Export the data the DSS needs from PostgreSQL into a portable SQLite file
(desktop/seed.sqlite3) that the Windows installer ships with.

Usage (with the project's venv active and PostgreSQL running):
    python desktop/export_seed_db.py

Connection settings come from .env (DB_HOST, DB_NAME, DB_USERNAME, ...).
User accounts are NOT exported. Sanitary-worker names are blanked unless
--keep-worker-names is passed, because the seed is distributed publicly.
"""
import os
import sys
import sqlite3
import argparse

import psycopg2
from dotenv import load_dotenv

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(ROOT, '.env'))

# table -> columns to copy (geometry columns are skipped; maps use kundrathur.gpkg)
TABLES = {
    'kundrathur_wards': ['ward_no', 'households', 'persons', 'males', 'females', 'year'],
    'mcc_collection_daily': ['record_date', 'ward_no', 'vehicle_type', 'workers',
                             'total_households', 'population', 'total_waste_kg',
                             'wet_generated_kg', 'wet_received_kg', 'tub_no',
                             'dry_received_kg', 'created_at', 'total_msw_kg'],
    'scenario_1_inventory_data': None,
    'scenario_2_inventory_data': None,
    'scenario_3_inventory_data': None,
    'scenario_4_inventory_data': None,
}


def sqlite_type(pg_type):
    pg_type = pg_type.lower()
    if 'int' in pg_type:
        return 'INTEGER'
    if pg_type in ('numeric', 'real', 'double precision'):
        return 'REAL'
    return 'TEXT'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=os.path.join(ROOT, 'desktop', 'seed.sqlite3'))
    ap.add_argument('--keep-worker-names', action='store_true')
    args = ap.parse_args()

    pg = psycopg2.connect(
        host=os.getenv('DB_HOST', 'localhost'), port=os.getenv('DB_PORT', '5432'),
        dbname=os.getenv('DB_NAME'), user=os.getenv('DB_USERNAME'),
        password=os.getenv('DB_PASS'),
    )
    cur = pg.cursor()

    if os.path.exists(args.out):
        os.remove(args.out)
    lite = sqlite3.connect(args.out)

    for table, cols in TABLES.items():
        cur.execute(
            "SELECT column_name, data_type FROM information_schema.columns "
            "WHERE table_schema='public' AND table_name=%s ORDER BY ordinal_position",
            (table,),
        )
        types = dict(cur.fetchall())
        if not types:
            print(f'! {table}: not found, skipped')
            continue
        cols = cols or [c for c in types if c != 'id']
        col_defs = ', '.join(f'"{c}" {sqlite_type(types[c])}' for c in cols)
        lite.execute(f'CREATE TABLE "{table}" (id INTEGER PRIMARY KEY AUTOINCREMENT, {col_defs})')

        cur.execute(f'SELECT {", ".join(chr(34) + c + chr(34) for c in cols)} FROM "{table}" ORDER BY 1')
        rows = []
        for r in cur.fetchall():
            r = [float(v) if v.__class__.__name__ == 'Decimal' else
                 (v.isoformat(sep=' ') if hasattr(v, 'hour') else
                  v.isoformat() if hasattr(v, 'isoformat') else v) for v in r]
            if table == 'mcc_collection_daily' and not args.keep_worker_names:
                r[cols.index('workers')] = None
            rows.append(r)
        lite.executemany(
            f'INSERT INTO "{table}" ({", ".join(chr(34) + c + chr(34) for c in cols)}) '
            f'VALUES ({", ".join("?" * len(cols))})', rows)
        print(f'  {table}: {len(rows)} rows')

    lite.execute('CREATE INDEX ix_mcc_date ON mcc_collection_daily(record_date)')
    lite.commit()
    lite.execute('VACUUM')
    lite.close()
    print('Wrote', args.out)


if __name__ == '__main__':
    sys.exit(main())
