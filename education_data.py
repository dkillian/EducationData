#!/usr/bin/env python3
"""Import and explore education outcomes and knowledge graph edges."""

import argparse
import csv
import json
import sqlite3
import sys


SCHEMA = """
CREATE TABLE IF NOT EXISTS outcomes (
    dataset TEXT NOT NULL, year TEXT NOT NULL, division TEXT NOT NULL,
    school TEXT NOT NULL, metric TEXT NOT NULL, subgroup TEXT NOT NULL,
    dimensions TEXT NOT NULL, value TEXT NOT NULL, source TEXT NOT NULL,
    PRIMARY KEY (dataset, year, division, school, metric, subgroup, dimensions)
);
CREATE TABLE IF NOT EXISTS edges (
    subject TEXT NOT NULL, predicate TEXT NOT NULL, object TEXT NOT NULL,
    source TEXT NOT NULL,
    PRIMARY KEY (subject, predicate, object, source)
);
"""


def rows(path, required, optional=()):
    with open(path, newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        fields = reader.fieldnames or []
        if len(fields) != len(set(fields)):
            raise ValueError("CSV contains duplicate column names")
        missing = set(required) - set(fields)
        unknown = set(fields) - set(required) - set(optional)
        if missing or unknown:
            raise ValueError(f"CSV columns: missing {sorted(missing)}, unknown {sorted(unknown)}")
        for line, row in enumerate(reader, 2):
            if None in row:
                raise ValueError(f"line {line}: too many fields")
            row = {key: (value or "").strip() for key, value in row.items()}
            if any(not row[key] for key in required):
                raise ValueError(f"line {line}: required fields must not be empty")
            yield line, row


def import_outcomes(db, path):
    required = ("dataset", "year", "metric", "value", "source")
    optional = ("division", "school", "subgroup", "dimensions")
    count = 0
    with db:
        for line, row in rows(path, required, optional):
            division = row.get("division", "")
            school = row.get("school", "")
            if school and not division:
                raise ValueError(f"line {line}: a school requires a division")
            try:
                dimensions = json.loads(row.get("dimensions") or "{}")
            except json.JSONDecodeError as error:
                raise ValueError(f"line {line}: invalid dimensions JSON") from error
            if not isinstance(dimensions, dict):
                raise ValueError(f"line {line}: dimensions must be a JSON object")
            try:
                dimensions = json.dumps(dimensions, sort_keys=True, separators=(",", ":"), allow_nan=False)
            except ValueError as error:
                raise ValueError(f"line {line}: dimensions must contain finite numbers") from error
            db.execute(
                """INSERT INTO outcomes VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT DO UPDATE SET value=excluded.value, source=excluded.source""",
                (row["dataset"], row["year"], division, school, row["metric"],
                 row.get("subgroup", ""), dimensions,
                 row["value"], row["source"]),
            )
            count += 1
    return count


def import_edges(db, path):
    fields = ("subject", "predicate", "object", "source")
    count = 0
    with db:
        for _, row in rows(path, fields):
            db.execute("INSERT OR IGNORE INTO edges VALUES (?, ?, ?, ?)",
                       tuple(row[field] for field in fields))
            count += 1
    return count


def query_outcomes(db, args):
    filters = {name: getattr(args, name) for name in
               ("dataset", "year", "division", "school", "metric", "subgroup")}
    conditions = [f"{name} = ?" for name, value in filters.items() if value is not None]
    sql = "SELECT * FROM outcomes"
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    sql += " ORDER BY year, dataset, division, school, metric, subgroup, dimensions"
    result = []
    for row in db.execute(sql, [value for value in filters.values() if value is not None]):
        item = dict(row)
        item["dimensions"] = json.loads(item["dimensions"])
        result.append(item)
    return result


def query_edges(db, args):
    sql = "SELECT * FROM edges"
    values = []
    if args.node is not None:
        sql += " WHERE subject = ? OR object = ?"
        values = [args.node, args.node]
    sql += " ORDER BY subject, predicate, object, source"
    return [dict(row) for row in db.execute(sql, values)]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="education.db", help="SQLite database path")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("import-outcomes", "import-edges"):
        commands.add_parser(name).add_argument("csv", help="UTF-8 CSV file")
    outcomes = commands.add_parser("outcomes")
    for name in ("dataset", "year", "division", "school", "metric", "subgroup"):
        outcomes.add_argument("--" + name)
    edges = commands.add_parser("edges")
    edges.add_argument("--node", help="exact subject or object identifier")
    args = parser.parse_args(argv)
    try:
        with sqlite3.connect(args.db) as db:
            db.row_factory = sqlite3.Row
            db.executescript(SCHEMA)
            if args.command == "import-outcomes":
                result = {"rows_read": import_outcomes(db, args.csv)}
            elif args.command == "import-edges":
                result = {"rows_read": import_edges(db, args.csv)}
            elif args.command == "outcomes":
                result = query_outcomes(db, args)
            else:
                result = query_edges(db, args)
            print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, sqlite3.Error, ValueError, csv.Error) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
