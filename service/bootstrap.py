"""First-boot setup used by the academy and media-worker containers.

An empty database is created and seeded on startup. When the data directory
still contains academy.sqlite3 and PostgreSQL has no users yet, that file is
imported before any default account is created.
"""
import os
import tempfile
from contextlib import closing
from pathlib import Path

from migrate_sqlite_to_pg import migrate
from model import database, initialize

LOCK_KEY = 41042026


def _has_users():
    with closing(database()) as db:
        return db.execute("SELECT 1 FROM users LIMIT 1").fetchone() is not None


def bootstrap(data_dir, *, demo=False, admin_password=None):
    root = Path(data_dir).resolve()
    root.mkdir(parents=True, exist_ok=True)
    media = root / "media"
    rendered = root / "rendered"
    media.mkdir(exist_ok=True)
    rendered.mkdir(exist_ok=True)
    sqlite_path = root / "academy.sqlite3"
    with closing(database()) as lock:
        lock.execute("SELECT pg_advisory_lock(?)", (LOCK_KEY,))
        lock.commit()
        try:
            initialize(demo=False, seed=False, media_root=media)
            imported = False
            if sqlite_path.is_file() and not _has_users():
                totals = migrate(sqlite_path)
                imported = True
                copied = sum(totals.values())
                print(f"已从 {sqlite_path.name} 导入 PostgreSQL（{copied} 行）。", flush=True)
            accounts = initialize(demo=demo, admin_password=admin_password, media_root=media)
        finally:
            lock.execute("SELECT pg_advisory_unlock(?)", (LOCK_KEY,))
            lock.commit()
    if accounts:
        write_initial_passwords(root, accounts)
    elif imported:
        print("已使用 SQLite 中的账号，未再生成初始密码。", flush=True)
    return accounts


def write_initial_passwords(root, accounts):
    if not accounts:
        return
    directory = root / "initial-passwords"
    directory.mkdir(mode=0o700, exist_ok=True)
    for account, _, _, password in accounts:
        with tempfile.NamedTemporaryFile(dir=directory, mode="w", delete=False) as temp:
            temp.write(password + "\n")
        os.replace(temp.name, directory / (account + ".txt"))
    print("临时密码已保存到数据目录 initial-passwords 下的各账号文件，请单独安全分发。", flush=True)


def clear_initial_password(root, account):
    from model import ID
    if ID.fullmatch(account):
        try:
            (root / "initial-passwords" / (account + ".txt")).unlink(missing_ok=True)
        except OSError:
            print("请检查 initial-passwords 目录权限并清理已失效的临时密码文件。", flush=True)
