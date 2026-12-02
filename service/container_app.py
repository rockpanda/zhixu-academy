"""Initialize the persistent data volume once before Gunicorn forks."""
import os
from pathlib import Path

import server
from model import initialize, password_error

server.CONFIG = Path(os.environ.get("ACADEMY_DATA", "/data")).resolve()
server.CONFIG.mkdir(parents=True, exist_ok=True)
(server.CONFIG / "media").mkdir(exist_ok=True)

password = None
password_file = os.environ.get("ACADEMY_ADMIN_PASSWORD_FILE")
db_path = server.CONFIG / "academy.sqlite3"
if password_file and not db_path.exists():
    password = Path(password_file).read_text().rstrip("\r\n")
    error = password_error(password)
    if error:
        raise ValueError("初始管理员密码无效。"+error)

accounts = initialize(db_path, demo=os.environ.get("ACADEMY_DEMO") == "1", admin_password=password)
if accounts:
    print("初次启动生成了以下账号，请保存初始密码。", flush=True)
    for account, _, role, initial_password in accounts:
        print(f"{account}  {role}  {initial_password}", flush=True)
    print("可在用户管理中重置初始密码。", flush=True)
app = server.app
