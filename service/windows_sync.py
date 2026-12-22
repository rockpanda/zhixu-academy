"""One-way updates from a scheduled, explicitly scoped Windows roster."""
import hmac
import json
import re
import time

from accounts import save_account
from model import LEARNER, audit, catalog_names, generate_password, load_roles, require
from sso_windows import valid_bindings

ACTOR = {"id": "system:windows"}


def synchronize(db, root, env, origin, payload):
    require(origin.startswith("https://") and "https://" + env.get("HTTP_HOST", "").lower() == origin.lower(),
            "请使用学堂 HTTPS 地址。", 403)
    try:
        cfg = json.loads((root / "windows-login.json").read_text(encoding="utf-8-sig"))
        key = (root / ".secrets" / "windows-sync").read_text(encoding="ascii").strip()
    except (OSError, ValueError):
        cfg, key = {}, ""
    require(isinstance(cfg, dict) and cfg.get("syncEnabled") is True and
            re.fullmatch(r"[A-Za-z0-9_-]{43,128}", key), "未启用 Windows 同步。", 503)
    auth = env.get("HTTP_AUTHORIZATION", "")
    require(auth.isascii() and hmac.compare_digest(auth, "Bearer " + key), "同步服务未授权。", 403)
    bindings = cfg.get("bindings")
    require(valid_bindings(bindings), "请检查 SID 绑定。")
    require(isinstance(payload, dict) and set(payload) == {"timestamp", "rows"} and
            type(payload["timestamp"]) is int and abs(time.time()-payload["timestamp"]) <= 300,
            "同步请求已过期，请检查两台服务器时间。")
    rows = payload["rows"]
    require(isinstance(rows, list) and 0 < len(rows) <= 200, "每次同步 1–200 人。")
    seen = set()
    for row in rows:
        require(isinstance(row, dict) and set(row) == {"sid","name","dept","enabled"} and
                all(isinstance(row[k], str) and len(row[k]) <= 256 and row[k].isprintable()
                    for k in ("sid","name","dept")) and type(row["enabled"]) is bool, "人员字段无效。")
        require(row["sid"] in bindings and row["sid"] not in seen, "存在未授权或重复 SID。", 403)
        seen.add(row["sid"])
    depts = set(catalog_names(db, "department"))
    changes = []
    for row in sorted(rows, key=lambda r: bindings[r["sid"]]):
        uid = bindings[row["sid"]]
        db.execute("INSERT INTO windows_sync(sid,stamp) VALUES(?,0) ON CONFLICT DO NOTHING", (row["sid"],))
        fresh = db.execute("UPDATE windows_sync SET stamp=? WHERE sid=? AND stamp<?",
                           (payload["timestamp"], row["sid"], payload["timestamp"]))
        if not fresh.rowcount:
            continue
        old = db.execute("SELECT * FROM users WHERE id=? FOR UPDATE", (uid,)).fetchone()
        if old and (old["status"] != "active" or load_roles(old) != [LEARNER]):
            continue
        data = {"id":uid}
        if old:
            data["revision"] = old["revision"]
        if not row["enabled"]:
            if not old or cfg.get("syncDisable") is not True:
                continue
            data["status"] = "disabled"
        else:
            if not old and (cfg.get("syncCreate") is not True or db.execute(
                    "SELECT id FROM users WHERE lower(id)=lower(?)", (uid,)).fetchone()):
                continue
            dept = row["dept"].strip()
            name = row["name"].strip()
            if dept in depts and (not old or dept != old["dept"]):
                data["dept"] = dept
            if name and len(name) <= 30 and (not old or name != old["name"]):
                data["name"] = name
            if not old:
                if "dept" not in data:
                    continue
                data.setdefault("name", uid)
                data["password"] = generate_password()
            elif "name" not in data and "dept" not in data:
                continue
        save_account(db, ACTOR, data)
        changes.append(uid)
    if changes:
        audit(db, ACTOR, "Windows 人员同步", f"变更 {len(changes)} 人")
    return dict(changed=changes, skipped=len(rows)-len(changes))
