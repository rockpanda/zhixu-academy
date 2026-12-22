"""Account-scoped WeChat binding and persistent learning notifications."""
import base64
import hashlib
import io
import json
import os
import re
import secrets
import tempfile
import time
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlsplit

from cryptography.fernet import Fernet, InvalidToken

import weixin
from model import Problem, access_for, dumps, notify, require, shared, task_completion, task_open, today

KEY = ".secrets/wechat.key"
ENABLED = os.environ.get("ACADEMY_WECHAT_NOTICES") == "1"
PUBLIC_URL = os.environ.get("ACADEMY_PUBLIC_ORIGIN", "").rstrip("/")
CHALLENGE_TTL = 300
SEND_TTL = 86400
TITLES = {"assigned": "收到新的学习任务", "due": "学习任务即将截止", "remind": "学习任务催办"}


def ensure_tables(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS wechat_challenges (
            person TEXT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
            id TEXT NOT NULL, secret TEXT NOT NULL, expires DOUBLE PRECISION NOT NULL,
            next_poll DOUBLE PRECISION NOT NULL
        );
        CREATE TABLE IF NOT EXISTS wechat_bindings (
            person TEXT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
            id TEXT NOT NULL UNIQUE, identity TEXT NOT NULL UNIQUE, secret TEXT NOT NULL,
            state TEXT NOT NULL, next_poll DOUBLE PRECISION NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS wechat_outbox (
            id TEXT PRIMARY KEY, person TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            binding TEXT NOT NULL, kind TEXT NOT NULL, task TEXT NOT NULL,
            due TEXT NOT NULL, title TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'pending',
            created DOUBLE PRECISION NOT NULL, touched DOUBLE PRECISION NOT NULL
        );
        CREATE INDEX IF NOT EXISTS wechat_outbox_pending ON wechat_outbox(state,created);
        CREATE INDEX IF NOT EXISTS wechat_outbox_person ON wechat_outbox(person,created DESC);
    """)


def cipher(root, create=False):
    path = Path(root) / KEY
    if create and not path.exists():
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path.parent) as temp:
            temp.write(Fernet.generate_key())
            temp.flush()
            try:
                os.link(temp.name, path)
            except FileExistsError:
                pass
    try:
        return Fernet(path.read_bytes().strip())
    except (OSError, ValueError):
        raise Problem(503, "微信连接密钥不可用，请联系管理员。") from None


def seal(root, value, create=False):
    return cipher(root, create).encrypt(dumps(value).encode()).decode()


def unseal(root, value):
    try:
        return json.loads(cipher(root).decrypt(value.encode()))
    except (InvalidToken, ValueError):
        raise Problem(503, "微信连接密钥不可用，请联系管理员。") from None


def qr_image(content):
    import qrcode
    from qrcode.image.svg import SvgPathImage

    require(isinstance(content, str) and 0 < len(content.encode()) <= 2000, "微信二维码无效。", 503)
    image = qrcode.make(content, image_factory=SvgPathImage, box_size=4)
    with io.BytesIO() as buffer:
        image.save(buffer)
        return "data:image/svg+xml;base64," + base64.b64encode(buffer.getvalue()).decode()


def status(db, person):
    binding = db.execute("SELECT id,state FROM wechat_bindings WHERE person=?", (person,)).fetchone()
    last = None
    if binding:
        last = db.execute("""SELECT kind,state FROM wechat_outbox
                             WHERE person=? AND binding=? AND state!='cancelled'
                             ORDER BY created DESC LIMIT 1""", (person, binding["id"])).fetchone()
    return {"enabled": ENABLED, "state": binding["state"] if binding else "unbound", "last": last}


def begin(db, person, root):
    now = time.time()
    # Serialize changes to this account, including opening a second QR tab.
    db.execute("SELECT id FROM users WHERE id=? FOR UPDATE", (person,)).fetchone()
    binding = db.execute("SELECT state FROM wechat_bindings WHERE person=?", (person,)).fetchone()
    require(not binding or binding["state"] == "expired", "请先断开当前微信连接。", 409)
    if not (Path(root) / KEY).is_file():
        require(not db.execute("SELECT 1 FROM wechat_bindings LIMIT 1").fetchone(),
                "微信连接密钥不可用，请联系管理员。", 503)
    previous = db.execute("SELECT expires FROM wechat_challenges WHERE person=?", (person,)).fetchone()
    require(not previous or previous["expires"] <= now + CHALLENGE_TTL - 10, "请稍后再生成二维码。", 429)
    try:
        response = weixin.new_qr()
    except weixin.WeixinError:
        raise Problem(503, "无法获取微信二维码，请稍后重试。") from None
    code = response.get("qrcode")
    require(isinstance(code, str) and 0 < len(code) <= 4096, "微信没有返回有效二维码。", 503)
    image = qr_image(response.get("qrcode_img_content"))
    challenge = secrets.token_hex(16)
    db.execute("""INSERT INTO wechat_challenges(person,id,secret,expires,next_poll) VALUES(?,?,?,?,?)
                  ON CONFLICT(person) DO UPDATE SET id=excluded.id,secret=excluded.secret,
                  expires=excluded.expires,next_poll=excluded.next_poll""",
               (person, challenge, seal(root, {"code": code, "origin": weixin.ORIGIN}, create=True),
                now + CHALLENGE_TTL, now))
    return {"id": challenge, "image": image}


def disconnect(db, person):
    db.execute("SELECT id FROM users WHERE id=? FOR UPDATE", (person,)).fetchone()
    db.execute("DELETE FROM wechat_challenges WHERE person=?", (person,))
    db.execute("DELETE FROM wechat_bindings WHERE person=?", (person,))
    db.execute("UPDATE wechat_outbox SET state='cancelled' WHERE person=? AND state='pending'", (person,))
    return {"ok": True}


def poll(db, person, root, data):
    pin = data.get("pin", "")
    require(isinstance(pin, str) and (not pin or re.fullmatch(r"[0-9]{1,12}", pin)), "请输入微信显示的数字验证码。")
    db.execute("SELECT id FROM users WHERE id=? FOR UPDATE", (person,)).fetchone()
    row = db.execute("SELECT * FROM wechat_challenges WHERE person=? AND id=?", (person, data.get("id"))).fetchone()
    now = time.time()
    if not row or row["expires"] <= now:
        return {"status": "expired"}
    if row["next_poll"] > now:
        return {"status": "wait"}
    db.execute("UPDATE wechat_challenges SET next_poll=? WHERE person=?", (now + 2, person))
    pending = unseal(root, row["secret"])
    try:
        result = weixin.poll_qr(pending["origin"], pending["code"], pin)
    except weixin.WeixinError:
        return {"status": "wait"}
    state = result.get("status")
    if state == "confirmed":
        try:
            origin = weixin.trusted_origin(result.get("baseurl") or weixin.ORIGIN)
        except weixin.WeixinError:
            raise Problem(503, "微信返回的服务地址无效。") from None
        account = dict(origin=origin, token=result.get("bot_token"), user=result.get("ilink_user_id"),
                       bot=result.get("ilink_bot_id"))
        require(all(isinstance(value, str) and 0 < len(value) <= 4096 for value in account.values()),
                "微信未返回完整绑定信息，请重新扫码。", 503)
        # The provider's user ID is kept in the encrypted record.
        identity = hashlib.sha256(account["user"].encode()).hexdigest()
        db.execute("DELETE FROM wechat_bindings WHERE person=? AND state='expired'", (person,))
        bound = db.execute("""INSERT INTO wechat_bindings(person,id,identity,secret,state) VALUES(?,?,?,?,?)
                              ON CONFLICT DO NOTHING RETURNING id""",
                           (person, secrets.token_hex(16), identity, seal(root, account), "needs-message")).fetchone()
        db.execute("DELETE FROM wechat_challenges WHERE person=?", (person,))
        return {"status": "confirmed" if bound else "already-bound"}
    if isinstance(state, str) and "need_verifycode" in state:
        return {"status": "pin"}
    if state == "scaned_but_redirect":
        try:
            pending["origin"] = weixin.trusted_origin("https://" + str(result.get("redirect_host", "")))
        except weixin.WeixinError:
            raise Problem(503, "微信返回的服务地址无效。") from None
        db.execute("UPDATE wechat_challenges SET secret=? WHERE person=?", (seal(root, pending), person))
    if state in ("expired", "verify_code_blocked", "binded_redirect"):
        db.execute("DELETE FROM wechat_challenges WHERE person=?", (person,))
        return {"status": "already-bound" if state == "binded_redirect" else "expired"}
    return {"status": "scanned" if state in ("scaned", "scaned_but_redirect") else "wait"}


def enqueue(db, person, kind, task, title, key):
    now = time.time()
    dedup = hashlib.sha256(dumps([person, key]).encode()).hexdigest()
    return db.execute("""INSERT INTO wechat_outbox(id,person,binding,kind,task,due,title,created,touched)
                         SELECT ?,person,id,?,?,?,?,?,? FROM wechat_bindings
                         WHERE person=? AND state IN ('ready','needs-message')
                         ON CONFLICT(id) DO NOTHING""",
                      (dedup, kind, task.get("id", ""), task.get("due", ""), title, now, now, person)).rowcount


def task_notice(db, person, kind, task, course, offset=0):
    title = TITLES[kind]
    course_title = course["title"]
    task_title = task.get("title") or course_title
    description = task_title if task_title == course_title else f"{task_title} · {course_title}"
    body = f"「{description}」截止日期为 {task['due']}。"
    if kind == "due":
        tag = f"{task['id']}:{task['due']}:{offset}"
    else:
        tag = None
    notify(db, person, title, body, tag)
    import ding_notices
    key = (kind, task["id"], task["due"], today() if kind == "remind" else offset)
    ding_notices.enqueue(db, person, kind, task, description, key)
    if ENABLED:
        enqueue(db, person, kind, task, description, key)


def test_message(db, person):
    binding = db.execute("SELECT state FROM wechat_bindings WHERE person=?", (person,)).fetchone()
    require(binding and binding["state"] == "ready", "请在微信中向 ClawBot 发一条消息，待连接就绪后再试。", 409)
    require(enqueue(db, person, "test", {}, "", ("test", int(time.time()) // 30)),
            "测试消息已排队，请稍后查看。", 409)
    return status(db, person)


def schedule_due(db):
    from operations import settings

    local_date = date.fromisoformat(today())
    dates = {(local_date + timedelta(days=n)).isoformat(): n for n in settings(db)["reminderDays"]}
    for row in db.execute("""SELECT t.body AS task,c.body AS course FROM tasks t
                            JOIN courses c ON c.id=t.body::jsonb->>'course'
                            WHERE c.deleted_at IS NULL AND t.body::jsonb->>'due'=ANY(?)""", (list(dates),)):
        task, course = json.loads(row["task"]), json.loads(row["course"])
        if not task_open(task):
            continue
        for user in db.execute("SELECT * FROM users WHERE id=ANY(?) AND status='active'", (task["people"],)):
            if shared(access_for(db, user), course) and not task_completion(db, user["id"], course, task):
                task_notice(db, user["id"], "due", task, course, dates[task["due"]])


def applicable(db, row):
    if row["kind"] == "test":
        return True
    task_row = db.execute("SELECT body FROM tasks WHERE id=?", (row["task"],)).fetchone()
    if not task_row:
        return False
    task = json.loads(task_row["body"])
    if not task_open(task) or row["person"] not in task["people"] or row["due"] != task["due"]:
        return False
    if task["due"] < today() and not (row["kind"] == "remind" and task["late"]):
        return False
    course_row = db.execute("SELECT body FROM courses WHERE id=? AND deleted_at IS NULL", (task["course"],)).fetchone()
    user = db.execute("SELECT * FROM users WHERE id=? AND status='active'", (row["person"],)).fetchone()
    if not course_row or not user:
        return False
    course = json.loads(course_row["body"])
    return shared(access_for(db, user), course) and not task_completion(db, row["person"], course, task)


def message(row):
    if row["kind"] == "test":
        return "【知序学堂】微信学习提醒已连接。"
    title = " ".join(row["title"].split())[:120]
    text = f"【知序学堂】{TITLES[row['kind']]}\n任务：{title}\n截止日期：{row['due']}"
    url = urlsplit(PUBLIC_URL)
    if url.scheme == "https" and url.hostname and not url.username and not url.password:
        text += "\n我的学习任务：" + PUBLIC_URL + "/#/tasks"
    return text
