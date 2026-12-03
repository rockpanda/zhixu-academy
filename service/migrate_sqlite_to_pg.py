"""One-shot copy of an academy.sqlite3 file into PostgreSQL."""
import argparse
import re
import sqlite3
import sys
from pathlib import Path

import db as dbapi
from model import initialize

TABLES = (
    "users",
    "role_policies",
    "login_copy",
    "sessions",
    "throttle",
    "courses",
    "tasks",
    "records",
    "personal",
    "lesson_notes",
    "notices",
    "assets",
    "events",
    "catalog",
    "announcements",
    "discussions",
    "quizzes",
    "quiz_attempts",
    "certificates",
    "paths",
    "site_settings",
    "asset_details",
    "live_sessions",
    "rewards",
    "points",
    "redemptions",
    "sso_dept_map",
    "sso_identities",
    "schema_meta",
)
IDENTITY_TABLES = ("lesson_notes", "notices", "events", "discussions")
IDENT = re.compile(r"[a-z_][a-z0-9_]*\Z")


def sqlite_columns(conn, table):
    return [row[1] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()]


def pg_columns(dest, table):
    rows = dest.execute(
        "SELECT column_name FROM information_schema.columns "
        "WHERE table_schema=current_schema() AND table_name=? ORDER BY ordinal_position",
        (table,),
    ).fetchall()
    return [row["column_name"] for row in rows]


def copy_table(src, dest, table):
    if not IDENT.fullmatch(table):
        return 0
    try:
        cols = sqlite_columns(src, table)
    except sqlite3.Error:
        return 0
    if not cols:
        return 0
    available = set(pg_columns(dest, table))
    pairs = []
    for col in cols:
        if not IDENT.fullmatch(col):
            continue
        target = "user_id" if table == "sessions" and col == "user" else col
        if target in available:
            pairs.append((col, target))
    if not pairs:
        return 0
    select_cols = ",".join(src_col for src_col, _ in pairs)
    insert_cols = ",".join(dest_col for _, dest_col in pairs)
    placeholders = ",".join(["?"] * len(pairs))
    rows = src.execute(f"SELECT {select_cols} FROM {table}").fetchall()
    if not rows:
        return 0
    statement = f"INSERT INTO {table} ({insert_cols}) VALUES ({placeholders}) ON CONFLICT DO NOTHING"
    for row in rows:
        dest.execute(statement, tuple(row))
    return len(rows)


def reset_sequences(dest):
    for table in IDENTITY_TABLES:
        row = dest.execute("SELECT pg_get_serial_sequence(?, 'id') AS seq", (table,)).fetchone()
        seq = row["seq"] if row else None
        if not seq:
            continue
        max_id = dest.execute(f"SELECT MAX(id) AS max_id FROM {table}").fetchone()["max_id"]
        if max_id is None:
            continue
        dest.execute("SELECT setval(?, ?, true)", (seq, max_id))


def migrate(sqlite_path, database_url=None):
    sqlite_path = Path(sqlite_path)
    if not sqlite_path.is_file():
        raise SystemExit(f"找不到 SQLite 文件：{sqlite_path}")
    src = sqlite3.connect(str(sqlite_path))
    src.row_factory = sqlite3.Row
    dest = dbapi.connect(database_url)
    try:
        totals = {}
        for table in TABLES:
            totals[table] = copy_table(src, dest, table)
        reset_sequences(dest)
        dest.commit()
    except Exception:
        dest.rollback()
        raise
    finally:
        dest.close()
        src.close()
    return totals


def main():
    parser = argparse.ArgumentParser(description="将 academy.sqlite3 一次性迁入 PostgreSQL")
    parser.add_argument("sqlite", type=Path, help="旧 academy.sqlite3 路径")
    parser.add_argument("--database-url", default=None, help="覆盖 DATABASE_URL")
    args = parser.parse_args()
    if args.database_url:
        import os
        os.environ["DATABASE_URL"] = args.database_url
        dbapi.DATABASE_URL = args.database_url
    initialize(demo=False, seed=False, media_root=args.sqlite.parent / "media")
    totals = migrate(args.sqlite, args.database_url)
    print("迁移完成：")
    for table, count in totals.items():
        if count:
            print(f"  {table}: {count}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
