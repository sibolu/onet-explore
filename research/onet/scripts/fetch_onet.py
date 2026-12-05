#!/usr/bin/env python3
"""Download O*NET 31.0 CSV flat files and build a local indexed SQLite database.

Usage:
    python3 research/onet/scripts/fetch_onet.py
    python3 research/onet/scripts/fetch_onet.py --force   # re-download ZIP and rebuild DB
"""

from __future__ import annotations

import argparse
import csv
import re
import sqlite3
import urllib.request
import zipfile
from pathlib import Path

ONET_VERSION = "31_0"
ONET_URL = f"https://www.onetcenter.org/dl_files/database/db_{ONET_VERSION}_csv.zip"

REPO_ROOT = Path(__file__).resolve().parents[3]
RAW_DIR = REPO_ROOT / "data" / "raw"
ZIP_PATH = RAW_DIR / f"db_{ONET_VERSION}_csv.zip"
EXTRACT_DIR = RAW_DIR / f"db_{ONET_VERSION}_csv"
DB_PATH = REPO_ROOT / "data" / "onet.db"

REAL_COLUMNS = {
    "data_value",
    "standard_error",
    "lower_ci_bound",
    "upper_ci_bound",
}
INT_COLUMNS = {
    "n",
    "job_zone",
    "index",
    "category",
    "minimum",
    "maximum",
    "incumbents_responding",
}
INDEX_COLUMNS = {
    "onet_soc_code",
    "related_onet_soc_code",
    "element_id",
    "dwa_element_id",
    "iwa_element_id",
    "gwa_element_id",
    "task_id",
    "scale_id",
    "workplace_example",
    "job_title",
}


def slugify(name: str) -> str:
    """Convert an O*NET filename or column header to clean snake_case."""
    s = name.strip()
    s = s.replace("O*NET-SOC", "onet_soc").replace("O*NET", "onet")
    s = re.sub(r"[^0-9A-Za-z]+", "_", s)
    s = re.sub(r"_+", "_", s).strip("_").lower()
    if s and s[0].isdigit():
        s = f"col_{s}"
    return s


def download_zip(force: bool = False) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    if ZIP_PATH.exists() and not force:
        print(f"[skip] ZIP already present: {ZIP_PATH}")
        return
    print(f"[download] {ONET_URL} -> {ZIP_PATH}")
    urllib.request.urlretrieve(ONET_URL, ZIP_PATH)
    print(f"[done] Downloaded {ZIP_PATH.stat().st_size / (1024 * 1024):.2f} MB")


def extract_zip(force: bool = False) -> Path:
    if EXTRACT_DIR.exists() and any(EXTRACT_DIR.rglob("*.csv")) and not force:
        print(f"[skip] CSV files already extracted in: {EXTRACT_DIR}")
        return EXTRACT_DIR
    EXTRACT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"[extract] {ZIP_PATH} -> {EXTRACT_DIR}")
    with zipfile.ZipFile(ZIP_PATH, "r") as zf:
        zf.extractall(EXTRACT_DIR)
    return EXTRACT_DIR


def coerce_value(col: str, val: str) -> object:
    if val == "" or val.lower() == "n/a":
        return None
    if col in INT_COLUMNS:
        try:
            return int(val)
        except ValueError:
            return val
    if col in REAL_COLUMNS:
        try:
            return float(val)
        except ValueError:
            return val
    return val


def col_sql_type(col: str) -> str:
    if col in INT_COLUMNS:
        return "INTEGER"
    if col in REAL_COLUMNS:
        return "REAL"
    return "TEXT"


def build_sqlite(csv_root: Path) -> None:
    csv_files = sorted(csv_root.rglob("*.csv"))
    if not csv_files:
        raise FileNotFoundError(f"No CSV files found under {csv_root}")

    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode = OFF;")
    conn.execute("PRAGMA synchronous = OFF;")

    conn.execute(
        """
        CREATE TABLE _tables_meta (
            table_name TEXT PRIMARY KEY,
            source_file TEXT NOT NULL,
            row_count INTEGER NOT NULL,
            columns TEXT NOT NULL
        );
        """
    )

    total_rows = 0
    for csv_path in csv_files:
        table_name = slugify(csv_path.stem)
        with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.reader(f)
            raw_headers = next(reader)
            cols = [slugify(h) for h in raw_headers]

            # Deduplicate any identical slugified headers just in case
            seen: dict[str, int] = {}
            unique_cols: list[str] = []
            for c in cols:
                if c in seen:
                    seen[c] += 1
                    unique_cols.append(f"{c}_{seen[c]}")
                else:
                    seen[c] = 1
                    unique_cols.append(c)
            cols = unique_cols

            col_defs = ", ".join(f'"{c}" {col_sql_type(c)}' for c in cols)
            conn.execute(f'CREATE TABLE "{table_name}" ({col_defs});')

            placeholders = ", ".join("?" for _ in cols)
            insert_sql = f'INSERT INTO "{table_name}" VALUES ({placeholders});'

            batch = []
            row_count = 0
            for row in reader:
                if not row:
                    continue
                coerced = [coerce_value(c, v) for c, v in zip(cols, row)]
                batch.append(coerced)
                row_count += 1
                if len(batch) >= 5000:
                    conn.executemany(insert_sql, batch)
                    batch.clear()
            if batch:
                conn.executemany(insert_sql, batch)

            for c in cols:
                if c in INDEX_COLUMNS:
                    idx_name = f"idx_{table_name}_{c}"
                    conn.execute(f'CREATE INDEX "{idx_name}" ON "{table_name}" ("{c}");')

            conn.execute(
                "INSERT INTO _tables_meta VALUES (?, ?, ?, ?);",
                (table_name, csv_path.name, row_count, ", ".join(cols)),
            )
            total_rows += row_count

    conn.commit()
    conn.close()
    print(
        f"[done] Built {DB_PATH} ({DB_PATH.stat().st_size / (1024 * 1024):.2f} MB) "
        f"with {len(csv_files)} tables and {total_rows:,} total rows."
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch O*NET CSV files and build SQLite DB.")
    parser.add_argument("--force", action="store_true", help="Re-download and re-extract.")
    args = parser.parse_args()

    download_zip(force=args.force)
    csv_root = extract_zip(force=args.force)
    build_sqlite(csv_root)


if __name__ == "__main__":
    main()
