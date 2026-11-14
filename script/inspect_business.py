"""Inspect CSV/XLSX/SQLite inputs without computing question answers.

Excel previews preserve raw rows: the first row is not assumed to be a header.
This inventory is a building block, not a schema normalizer or a complete agent.
"""
import argparse
import csv
import json
from pathlib import Path
import sqlite3

import pandas as pd
from openpyxl import load_workbook


def preview_csv(path, max_rows):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        sample = stream.read(8192)
    try:
        separator = csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
    except csv.Error:
        separator = ","
    frame = pd.read_csv(path, encoding="utf-8-sig", sep=separator,
                        dtype="string", keep_default_na=False, nrows=max_rows)
    return {"format": "csv", "separator": separator,
            "columns": frame.columns.tolist(), "sample_rows": frame.values.tolist(),
            "row_count": None}


def preview_excel(path, max_rows):
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        sheets = []
        for sheet in workbook:
            max_columns = min(sheet.max_column or 1, 40)
            rows = [list(row) for row in sheet.iter_rows(
                min_row=1, max_row=min(sheet.max_row or max_rows, max_rows),
                max_col=max_columns, values_only=True)]
            sheets.append({"name": sheet.title, "raw_rows": rows,
                           "max_row_hint": sheet.max_row,
                           "max_column_hint": sheet.max_column,
                           "preview_columns_truncated": (sheet.max_column or 0) > 40})
        return {"format": "xlsx", "sheets": sheets}
    finally:
        workbook.close()


def quote_identifier(name):
    return '"' + name.replace('"', '""') + '"'


def preview_sqlite(path, max_rows):
    uri = path.resolve().as_uri() + "?mode=ro"
    with sqlite3.connect(uri, uri=True) as connection:
        connection.execute("PRAGMA query_only=ON")
        names = connection.execute(
            "SELECT name, type FROM sqlite_master "
            "WHERE type IN ('table', 'view') AND name NOT LIKE 'sqlite_%' ORDER BY name"
        ).fetchall()
        tables = []
        for name, kind in names:
            quoted = quote_identifier(name)
            columns = connection.execute(f"PRAGMA table_info({quoted})").fetchall()
            rows = connection.execute(f"SELECT * FROM {quoted} LIMIT ?", (max_rows,)).fetchall()
            tables.append({"name": name, "kind": kind,
                           "columns": [{"name": c[1], "type": c[2], "primary_key": bool(c[5])}
                                       for c in columns],
                           "sample_rows": rows})
        return {"format": "sqlite", "tables": tables}


def inspect_business(business_dir, max_rows=8):
    root = Path(business_dir).resolve()
    if not root.is_dir() or max_rows < 1:
        raise ValueError("Cần thư mục business và số dòng preview dương.")
    report = {"readme": None, "assets": [], "errors": []}
    readers = {".csv": preview_csv, ".xlsx": preview_excel,
               ".sqlite": preview_sqlite, ".sqlite3": preview_sqlite, ".db": preview_sqlite}
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if not path.resolve().is_relative_to(root):
            raise ValueError("File trỏ ra ngoài thư mục business.")
        relative = path.relative_to(root).as_posix()
        try:
            if path.name.casefold() == "readme.md":
                report["readme"] = path.read_text(encoding="utf-8-sig")
            elif path.suffix.casefold() in readers:
                asset = readers[path.suffix.casefold()](path, max_rows)
                asset["file"] = relative
                report["assets"].append(asset)
        except Exception as exc:
            report["errors"].append({"file": relative, "error_type": type(exc).__name__,
                                     "message": str(exc)})
    return report


def json_cell(value):
    if hasattr(value, "isoformat"):
        return value.isoformat()
    if isinstance(value, bytes):
        return {"type": "bytes", "length": len(value)}
    raise TypeError(f"Unsupported preview value: {type(value).__name__}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = inspect_business(args.input)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=json_cell)
                           + "\n", encoding="utf-8")
    print(f"Inspected {len(report['assets'])} assets; {len(report['errors'])} errors.")


if __name__ == "__main__":
    main()
