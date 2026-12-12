"""Container first-boot imports a legacy SQLite file when PostgreSQL has no users."""
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "service"))
import db as dbapi
from bootstrap import bootstrap
from model import database


class BootstrapImport(unittest.TestCase):
    def setUp(self):
        self.schema = "bootstrap_import"
        self.previous = dbapi.ACTIVE_SCHEMA
        dbapi.reset_schema(schema=self.schema)
        dbapi.ACTIVE_SCHEMA = self.schema
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        dbapi.ACTIVE_SCHEMA = self.previous
        self.tmp.cleanup()
        dbapi.reset_schema(schema=self.schema)

    def test_empty_database_imports_sqlite_and_keeps_sequences(self):
        with sqlite3.connect(self.root / "academy.sqlite3") as src:
            src.executescript("""
                CREATE TABLE users(
                    id TEXT PRIMARY KEY, name TEXT, dept TEXT, role TEXT,
                    salt TEXT, pw TEXT, status TEXT, revision INTEGER
                );
                INSERT INTO users VALUES('legacy','旧管理员','解决方案部','超级管理员','ab','cd','active',3);
                CREATE TABLE sessions(token TEXT PRIMARY KEY, user TEXT, expires REAL);
                INSERT INTO sessions VALUES('tok','legacy', 4102444800);
                CREATE TABLE events(id INTEGER PRIMARY KEY, actor TEXT, action TEXT, object TEXT, created TEXT);
                INSERT INTO events VALUES(7,'legacy','登录','legacy','2026-01-01T00:00:00Z');
            """)

        accounts = bootstrap(self.root, demo=False)
        self.assertEqual(accounts, [])
        with closing(database()) as db:
            user = db.execute("SELECT revision FROM users WHERE id='legacy'").fetchone()
            self.assertEqual(user["revision"], 3)
            session = db.execute("SELECT user_id FROM sessions WHERE token='tok'").fetchone()
            self.assertEqual(session["user_id"], "legacy")
            db.execute(
                "INSERT INTO events(actor,action,object,created) VALUES(?,?,?,?)",
                ("next", "继续", "legacy", "2026-01-02T00:00:00Z"),
            )
            db.commit()
            new_id = db.execute("SELECT id FROM events WHERE actor='next'").fetchone()["id"]
        self.assertEqual(new_id, 8)

        self.assertEqual(bootstrap(self.root, demo=True), [])
        with closing(database()) as db:
            self.assertEqual(db.execute("SELECT count(*) AS c FROM users").fetchone()["c"], 1)

    def test_without_sqlite_creates_the_administrator(self):
        import io
        from contextlib import redirect_stdout
        output = io.StringIO()
        with redirect_stdout(output):
            accounts = bootstrap(self.root, demo=False)
        initial = self.root / "initial-passwords" / "admin.txt"
        self.assertEqual(initial.stat().st_mode & 0o777, 0o600)
        self.assertEqual(initial.read_text().strip(), accounts[0][3])
        self.assertNotIn(accounts[0][3], output.getvalue())
        with closing(database()) as db:
            self.assertTrue(db.execute("SELECT must_change_password FROM users WHERE id='admin'").fetchone()[0])
        self.assertEqual([item[0] for item in accounts], ["admin"])
        self.assertEqual(bootstrap(self.root, demo=False), [])
