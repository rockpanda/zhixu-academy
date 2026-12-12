"""PostgreSQL connection helpers used by the academy runtime."""
import hashlib
import os
import re
from contextlib import contextmanager
from pathlib import Path

import psycopg
from psycopg import sql as pgsql
from psycopg.rows import dict_row

def connection_url():
    if os.environ.get("DATABASE_URL"):
        return os.environ["DATABASE_URL"]
    if os.environ.get("ACADEMY_DB_PASSWORD_FILE"):
        password = Path(os.environ["ACADEMY_DB_PASSWORD_FILE"]).read_text().strip()
        if not password:
            raise RuntimeError("数据库密码文件为空。")
        return psycopg.conninfo.make_conninfo(host="postgres", dbname="zhixu", user="zhixu", password=password)
    return "postgresql://zhixu@127.0.0.1:5432/zhixu"


DATABASE_URL = connection_url()
# Tests pin an isolated schema so server.app() reuses the same database.
ACTIVE_SCHEMA = None


def schema_for_path(path):
    digest = hashlib.sha1(str(Path(path).resolve()).encode()).hexdigest()[:16]
    return "t" + digest


def translate_sql(sql):
    text = sql.strip()
    if text.upper() == "BEGIN IMMEDIATE":
        return "BEGIN"
    if text.upper().startswith("PRAGMA "):
        return None
    text = text.replace("INSERT OR IGNORE INTO", "INSERT INTO")
    text = text.replace("INSERT OR REPLACE INTO", "INSERT INTO")
    text = re.sub(r"\bORDER BY\s+rowid\b", "ORDER BY 1", text, flags=re.I)
    text = re.sub(r"\bORDER BY\s+(\w+)\.rowid\b", r"ORDER BY \1.id", text, flags=re.I)
    text = re.sub(r"\bORDER BY\s+a\.rowid\b", "ORDER BY a.id", text, flags=re.I)
    text = re.sub(r"\bORDER BY\s+o\.rowid\b", "ORDER BY o.id", text, flags=re.I)
    # Convert ? placeholders, then escape literal % for psycopg (LIKE 'foo%').
    text = re.sub(r"(?<!')\?(?!')", "\0", text)
    text = text.replace("%", "%%").replace("\0", "%s")
    upper = text.upper()
    if upper.startswith("INSERT INTO PERSONAL"):
        text = (
            "INSERT INTO personal(person,kind,key,value) VALUES(%s,%s,%s,%s) "
            "ON CONFLICT (person, kind, key) DO UPDATE SET value = EXCLUDED.value"
        )
    if upper.startswith("INSERT INTO RECORDS"):
        text = (
            "INSERT INTO records(person,course,chapter,body) VALUES(%s,%s,%s,%s) "
            "ON CONFLICT (person,course,chapter) DO UPDATE SET body = EXCLUDED.body"
        )
    if "INSERT INTO notices" in text and "ON CONFLICT" not in text.upper():
        text = text.rstrip() + " ON CONFLICT (person, tag) DO NOTHING"
    if "INSERT INTO catalog" in text and "ON CONFLICT" not in text.upper():
        text = text.rstrip() + " ON CONFLICT (kind, name) DO NOTHING"
    if "INSERT INTO points" in text and "ON CONFLICT" not in text.upper():
        text = text.rstrip() + " ON CONFLICT (person, reason) DO NOTHING"
    if "INSERT INTO throttle" in text and "ON CONFLICT" in text.upper():
        text = text.replace("count=count+1", "count = throttle.count + 1")
    # SQLite JSON helper → PostgreSQL jsonb path lookup on text columns.
    text = re.sub(
        r"json_extract\(([^,]+),\s*'\$\.(\w+)'\)",
        r"(\1)::jsonb->>'\2'",
        text,
        flags=re.I,
    )
    return text


class Cursor:
    def __init__(self, conn):
        self.conn = conn
        self._cursor = conn.cursor(row_factory=dict_row)
        self.lastrowid = None
        self.rowcount = -1
        self.description = None

    def execute(self, sql, params=None):
        translated = translate_sql(sql)
        if translated is None:
            self._result = []
            self.rowcount = -1
            self.description = None
            return self
        if params is None:
            self._cursor.execute(translated)
        else:
            self._cursor.execute(translated, tuple(params) if not isinstance(params, tuple) else params)
        self.rowcount = self._cursor.rowcount
        self.description = self._cursor.description
        return self

    def executemany(self, sql, seq):
        translated = translate_sql(sql)
        if translated is None:
            return self
        self._cursor.executemany(translated, list(seq))
        self.rowcount = self._cursor.rowcount
        return self

    def executescript(self, script):
        for statement in script.split(";"):
            stmt = statement.strip()
            if not stmt:
                continue
            translated = translate_sql(stmt)
            if translated:
                self._cursor.execute(translated)
        return self

    def fetchone(self):
        row = self._cursor.fetchone()
        return Row(row) if row is not None else None

    def fetchall(self):
        return [Row(row) for row in self._cursor.fetchall()]

    def __iter__(self):
        for row in self._cursor:
            yield Row(row)


class Row(dict):
    """dict-like row that also mirrors sqlite3.Row value iteration."""

    def __getitem__(self, key):
        if isinstance(key, int):
            return list(self.values())[key]
        return super().__getitem__(key)

    def __iter__(self):
        return iter(self.values())

    def keys(self):
        return super().keys()


class Database:
    def __init__(self, conn, schema="public"):
        self.conn = conn
        self.schema = schema

    def execute(self, sql, params=None):
        cur = Cursor(self.conn)
        return cur.execute(sql, params)

    def executemany(self, sql, seq):
        cur = Cursor(self.conn)
        return cur.executemany(sql, seq)

    def executescript(self, script):
        cur = Cursor(self.conn)
        return cur.executescript(script)

    def commit(self):
        self.conn.commit()

    def rollback(self):
        self.conn.rollback()

    def close(self):
        self.conn.close()

    def cursor(self):
        return Cursor(self.conn)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc_type:
            self.conn.rollback()
        else:
            self.conn.commit()
        return False


def connect(url=None, schema=None):
    target = url or DATABASE_URL
    if isinstance(target, Path):
        schema = schema or schema_for_path(target)
        target = os.environ.get("DATABASE_URL") or DATABASE_URL
    schema = schema or ACTIVE_SCHEMA or "public"
    conn = psycopg.connect(target, autocommit=False)
    db = Database(conn, schema)
    if schema != "public":
        conn.execute(pgsql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(pgsql.Identifier(schema)))
        conn.execute(pgsql.SQL("SET search_path TO {}, public").format(pgsql.Identifier(schema)))
        conn.commit()
    return db


def reset_schema(url=None, schema=None):
    """Drop and recreate an isolated schema (used by tests)."""
    target = url or DATABASE_URL
    if isinstance(target, Path):
        schema = schema or schema_for_path(target)
        target = os.environ.get("DATABASE_URL") or DATABASE_URL
    if not schema or schema == "public":
        raise ValueError("refusing to reset the public schema")
    conn = psycopg.connect(target, autocommit=True)
    try:
        conn.execute(pgsql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(pgsql.Identifier(schema)))
        conn.execute(pgsql.SQL("CREATE SCHEMA {}").format(pgsql.Identifier(schema)))
    finally:
        conn.close()


def schema_columns(db, table):
    rows = db.execute(
        "SELECT column_name AS name FROM information_schema.columns "
        "WHERE table_schema=current_schema() AND table_name=?",
        (table,),
    ).fetchall()
    return {row["name"] for row in rows}


def schema_version(db):
    db.execute(
        "CREATE TABLE IF NOT EXISTS schema_meta (id INTEGER PRIMARY KEY CHECK (id=1), version INTEGER NOT NULL)"
    )
    row = db.execute("SELECT version FROM schema_meta WHERE id=1").fetchone()
    return row["version"] if row else 0


def set_schema_version(db, version):
    db.execute(
        "INSERT INTO schema_meta(id,version) VALUES(1,?) "
        "ON CONFLICT(id) DO UPDATE SET version=EXCLUDED.version",
        (version,),
    )


@contextmanager
def transaction(db):
    try:
        db.execute("BEGIN")
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
