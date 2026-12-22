"""Optional IIS Windows login. Only the configured bridge can attest a local SID."""
import hashlib
import hmac
import json
import re
import secrets
import time
from http.cookies import CookieError, SimpleCookie
from urllib.parse import urlsplit

from model import ID, LEARNER, load_roles, require

COOKIE = "__Host-academy_windows"
TOKEN = re.compile(r"[A-Za-z0-9_-]{43}")
SID = re.compile(r"S-1-5-21-(?:[0-9]{1,10}-){3}[0-9]{1,10}")


def valid_bindings(mapping):
    return (isinstance(mapping, dict) and bool(mapping) and all(
            SID.fullmatch(sid) and int(sid.rsplit("-", 1)[1]) >= 1000
            and isinstance(uid, str) and ID.fullmatch(uid) and uid.lower() != "me"
            for sid, uid in mapping.items())
            and len({u.lower() for u in mapping.values()}) == len(mapping))


def configuration(root, origin):
    """Invalid or missing optional settings must not break password login."""
    try:
        if not re.fullmatch(r"https://[a-zA-Z0-9.-]+(?::[0-9]{1,5})?", origin):
            return None
        cfg = json.loads((root / "windows-login.json").read_text(encoding="utf-8-sig"))
        if not isinstance(cfg, dict) or cfg.get("enabled") is not True:
            return None
        endpoint = cfg.get("endpoint")
        mapping = cfg.get("bindings")
        if not isinstance(endpoint, str) or not re.fullmatch(
                r"https://[a-zA-Z0-9.-]+(?::[0-9]{1,5})?/[a-zA-Z0-9_/-]+\.ashx", endpoint):
            return None
        if urlsplit(endpoint).hostname == urlsplit(origin).hostname:
            return None
        if not valid_bindings(mapping):
            return None
        key = (root / ".secrets" / "windows-bridge").read_text(encoding="ascii").strip()
        if not re.fullmatch(r"[A-Za-z0-9_-]{43,128}", key):
            return None
        return dict(endpoint=endpoint, bindings=mapping, key=key)
    except (OSError, ValueError, RecursionError):
        return None


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def start(db, cfg):
    now = time.time()
    db.execute("DELETE FROM windows_login WHERE expires<=?", (now,))
    state, browser = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    db.execute("INSERT INTO windows_login(state_hash,browser_hash,expires) VALUES(?,?,?)",
               (digest(state), digest(browser), now + 180))
    cookie = f"{COOKIE}={browser}; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=180"
    return cfg["endpoint"] + "?state=" + state, ("Set-Cookie", cookie)


def attest(db, cfg, env, data):
    auth = env.get("HTTP_AUTHORIZATION", "")
    require(auth.isascii() and hmac.compare_digest(auth, "Bearer " + cfg["key"]), "认证服务未授权。", 403)
    require(isinstance(data, dict) and set(data) == {"state", "sid"} and
            all(isinstance(v, str) for v in data.values()) and TOKEN.fullmatch(data["state"]),
            "Windows 登录请求格式无效。")
    uid = cfg["bindings"].get(data["sid"])
    require(uid, "当前 Windows 用户未绑定。", 403)
    code = secrets.token_urlsafe(32)
    now = time.time()
    updated = db.execute("""UPDATE windows_login SET code_hash=?,sid=?,user_id=?,expires=LEAST(expires,?)
        WHERE state_hash=? AND code_hash IS NULL AND expires>?""",
        (digest(code), data["sid"], uid, now + 45, digest(data["state"]), now))
    require(updated.rowcount == 1, "Windows 登录已失效，请重新登录。", 401)
    return {"code": code}


def finish(db, cfg, env, code):
    cookies = SimpleCookie()
    try:
        cookies.load(env.get("HTTP_COOKIE", ""))
    except CookieError:
        return None
    browser = cookies.get(COOKIE)
    if not browser or not TOKEN.fullmatch(browser.value) or not TOKEN.fullmatch(code):
        return None
    row = db.execute("""DELETE FROM windows_login
        WHERE code_hash=? AND browser_hash=? AND expires>? RETURNING user_id,sid""",
        (digest(code), digest(browser.value), time.time())).fetchone()
    if not row or cfg["bindings"].get(row["sid"]) != row["user_id"]:
        return None
    user = db.execute("SELECT id,role,roles FROM users WHERE id=? AND status='active' FOR UPDATE",
                      (row["user_id"],)).fetchone()
    if user and load_roles(user) == [LEARNER]:
        return user
    return None
