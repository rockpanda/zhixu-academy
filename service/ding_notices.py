"""Opt-in, one-recipient DingTalk work notifications and read receipts."""
import hashlib
import json
import os
import re
import time
from contextlib import closing
from pathlib import Path
from urllib.parse import urlencode

import sso_dingtalk as ding
from model import ID, Problem, database, dumps

ROOT = Path(os.environ.get("ACADEMY_DATA", "/data"))
API = "https://oapi.dingtalk.com/topapi/message/corpconversation/"
TTL = 86400
LABELS = {"pending":"待发送", "sending":"发送中", "accepted":"已受理", "read":"已读",
          "unread":"未读", "failed":"失败", "unknown":"结果未知", "cancelled":"已取消"}


def settings():
    try:
        cfg = json.loads((ROOT / "dingtalk-notices.json").read_text(encoding="utf-8-sig"))
        if not isinstance(cfg, dict) or cfg.get("enabled") is not True or ding.SSO_MOCK:
            return None
        users = cfg.get("recipients")
        agent = cfg.get("agentId")
        if type(agent) is not int or agent <= 0 or not isinstance(users, dict) or not users:
            return None
        if not all(ID.fullmatch(uid) and isinstance(v, str) and re.fullmatch(r"[a-zA-Z0-9_.@-]{1,128}", v)
                   for uid, v in users.items()) or len(set(users.values())) != len(users):
            return None
        if not all(isinstance(cfg.get(k), str) and cfg[k].strip() for k in ("corpId", "appKey")):
            return None
        cfg["scope"] = dumps([agent, cfg["corpId"], cfg["appKey"]])
        return cfg
    except (OSError, ValueError, RecursionError):
        return None


def enqueue(db, person, kind, task, title, key):
    cfg = settings()
    if not cfg or person not in cfg["recipients"]:
        return
    uid = cfg["recipients"][person]
    dedup = hashlib.sha256(dumps([person, key]).encode()).hexdigest()
    now = time.time()
    db.execute("""INSERT INTO ding_outbox(id,person,recipient,scope,kind,task,due,title,created,next_check)
        VALUES(?,?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO NOTHING""",
        (dedup, person, uid, cfg["scope"], kind, task["id"], task["due"], title, now, now))


def status(db):
    cfg = settings()
    app = ding.active_config(db) if cfg else None
    ready = bool(cfg and app["enabled"] and app["appSecret"] and all(app[k] == cfg[k] for k in ("appKey","corpId")))
    rows = db.execute("""SELECT person,title,state,created,kind FROM ding_outbox
                         ORDER BY created DESC LIMIT 20""")
    return dict(enabled=bool(cfg), ready=ready, count=len(cfg["recipients"]) if cfg else 0,
                rows=[dict(person=r["person"], kind={"assigned":"指派","due":"到期","remind":"催办","backup":"备份异常"}[r["kind"]], title=r["title"], state=LABELS[r["state"]],
                           created=r["created"]) for r in rows])


def maintain(db, now):
    db.execute("UPDATE ding_outbox SET state='unknown' WHERE state='sending' AND next_check<?", (now-120,))
    db.execute("UPDATE ding_outbox SET state='cancelled' WHERE state='pending' AND created<?", (now-TTL,))
    db.execute("DELETE FROM ding_outbox WHERE created<?", (now-30*TTL,))


def receipt(result, uid):
    if uid in (result.get("read_user_id_list") or []):
        return "read"
    if uid in (result.get("unread_user_id_list") or []):
        return "unread"
    if any(uid in (result.get(k) or []) for k in ("invalid_user_id_list", "failed_user_id_list")) or result.get("forbidden_list"):
        return "failed"
    return None


def process_one():
    import wechat
    now = time.time()
    with closing(database()) as db, db:
        row = db.execute("""SELECT * FROM ding_outbox WHERE state IN ('pending','accepted','unread')
            AND next_check<=? AND created>? ORDER BY next_check LIMIT 1 FOR UPDATE SKIP LOCKED""",
            (now, now-TTL)).fetchone()
        if not row:
            return False
        cfg = settings()
        person, uid = row["person"], row["recipient"]
        sending = row["state"] == "pending"
        if sending and row["kind"] == "backup":
            from model import is_super
            account = db.execute("SELECT * FROM users WHERE id=? AND status='active'", (person,)).fetchone()
            valid = account and is_super(account)
        else:
            valid = not sending or wechat.applicable(db, row)
        if not cfg or cfg["scope"] != row["scope"] or cfg["recipients"].get(person) != uid or (
                not valid):
            db.execute("UPDATE ding_outbox SET state='cancelled' WHERE id=?", (row["id"],))
            return True
        app = ding.active_config(db)
        if not app["enabled"] or not app["appSecret"] or any(app[k] != cfg[k] for k in ("appKey","corpId")):
            db.execute("UPDATE ding_outbox SET state='failed' WHERE id=?", (row["id"],))
            return True
        db.execute("UPDATE ding_outbox SET state=?,next_check=? WHERE id=?",
                   ("sending" if sending else row["state"], now + 90, row["id"]))

    state, remote = row["state"], row["remote"]
    delay = min(3600, 30 * 2**min(row["attempts"], 7))
    try:
        token = ding._require_token(app)
        query = "?" + urlencode({"access_token": token})
        payload = {"agent_id":cfg["agentId"]}
        if sending:
            payload.update(userid_list=uid, to_all_user=False,
                           msg={"msgtype":"text","text":{"content":("【知序学堂】备份异常：" + row["title"] if row["kind"] == "backup" else wechat.message(row))}})
            # Do not repeat a POST whose response may have been lost.
            state = "unknown"
            response = ding._http_json(API + "asyncsend_v2" + query, payload)
            task_id = str(response.get("task_id", ""))
            if task_id.isdecimal() and int(task_id) > 0:
                state, remote, delay = "accepted", task_id, 15
        else:
            payload["task_id"] = int(remote)
            result = ding._http_json(API + "getsendresult" + query, payload)
            state = receipt(result["send_result"], uid) or state
    except ding.ProviderRejected:
        if sending and state == "unknown":
            state = "failed"
    except (Problem, RuntimeError, OSError, ValueError, KeyError, TypeError, AttributeError):
        pass
    if state == "pending" and row["attempts"] >= 3:
        state = "failed"
    with closing(database()) as db, db:
        db.execute("""UPDATE ding_outbox SET state=?,remote=?,next_check=?,attempts=attempts+1
                      WHERE id=?""", (state, remote, time.time()+delay, row["id"]))
    return True
