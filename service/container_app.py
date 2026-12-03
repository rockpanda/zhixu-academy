"""Initialize the persistent data volume once before Gunicorn forks."""
import os
from pathlib import Path

import server
from bootstrap import bootstrap
from model import password_error

server.CONFIG = Path(os.environ.get("ACADEMY_DATA", "/data")).resolve()

password = None
password_file = os.environ.get("ACADEMY_ADMIN_PASSWORD_FILE")
if password_file:
    password = Path(password_file).read_text().rstrip("\r\n")
    error = password_error(password)
    if error:
        raise ValueError("初始管理员密码无效。"+error)

bootstrap(
    server.CONFIG,
    demo=os.environ.get("ACADEMY_DEMO") == "1",
    admin_password=password,
)
app = server.app
