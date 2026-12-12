"""DingTalk SSO login and department mapping."""
import hashlib
import hmac
import json
import os
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
from http.cookies import SimpleCookie
from pathlib import Path
from cryptography.fernet import Fernet, InvalidToken

from model import LEARNER, audit, catalog_names, dumps, generate_password, is_super, pw_hash, require

APP_KEY = os.environ.get("DINGTALK_APP_KEY", "").strip()
APP_SECRET = os.environ.get("DINGTALK_APP_SECRET", "").strip()
CORP_ID = os.environ.get("DINGTALK_CORP_ID", "").strip()
AGENT_ID = os.environ.get("DINGTALK_AGENT_ID", "").strip()
REDIRECT_URI = os.environ.get("DINGTALK_REDIRECT_URI", "").strip()
SSO_MOCK = os.environ.get("ACADEMY_SSO_MOCK", "").strip() in ("1", "true", "TRUE", "yes")
STATE_COOKIE = "academy_dingtalk_state"
STATE_MAX_AGE = 600


def _credentials(config=None):
    if config:
        return config.get("appKey") or "", config.get("appSecret") or "", config.get("corpId") or ""
    return APP_KEY, APP_SECRET, CORP_ID


SECRET_PREFIX = "fernet:v1:"


def _cipher(create=False):
    path = os.environ.get("ACADEMY_SECRET_KEY_FILE")
    key = Path(path) if path else Path(os.environ.get("ACADEMY_DATA", "runtime")) / ".secrets" / "dingtalk.key"
    if create and not path and not key.exists():
        key.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        try:
            with os.fdopen(os.open(key, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as output:
                output.write(Fernet.generate_key())
        except FileExistsError:
            pass
    try:
        return Fernet(key.read_bytes().strip())
    except (OSError, ValueError):
        raise RuntimeError("无法读取钉钉加密密钥，请恢复原密钥文件。") from None


def _encrypt(secret):
    if not secret:
        return ""
    return SECRET_PREFIX + _cipher(create=True).encrypt(secret.encode()).decode("ascii")


def _decrypt(value):
    if not value:
        return ""
    if not value.startswith(SECRET_PREFIX):
        raise RuntimeError("钉钉密钥尚未完成迁移。")
    try:
        return _cipher().decrypt(value[len(SECRET_PREFIX):].encode()).decode()
    except InvalidToken:
        raise RuntimeError("钉钉密钥无法解密，请核对部署密钥文件。") from None


def secure_config(db):
    row = db.execute("SELECT app_secret FROM sso_config WHERE id=1 FOR UPDATE").fetchone()
    if row and row["app_secret"]:
        value = row["app_secret"]
        if value.startswith(SECRET_PREFIX):
            _decrypt(value)
        else:
            db.execute("UPDATE sso_config SET app_secret=? WHERE id=1", (_encrypt(value),))


def active_config(db):
    ensure_sso_tables(db)
    row = db.execute("SELECT enabled, app_key, app_secret, corp_id FROM sso_config WHERE id=1").fetchone()
    if row:
        return {
            "fromDatabase": True,
            "enabled": bool(row["enabled"]),
            "appKey": row["app_key"] or "",
            "appSecret": _decrypt(row["app_secret"]),
            "corpId": row["corp_id"] or "",
        }
    return {
        "fromDatabase": False,
        "enabled": bool(APP_KEY and APP_SECRET),
        "appKey": APP_KEY,
        "appSecret": APP_SECRET,
        "corpId": CORP_ID,
    }


def configured(db=None):
    if SSO_MOCK:
        return True
    cfg = active_config(db) if db is not None else None
    if cfg is None:
        return bool(APP_KEY and APP_SECRET)
    return bool(cfg["enabled"] and cfg["appKey"] and cfg["appSecret"])


def public_status(db, public_origin=""):
    cfg = active_config(db)
    callback = REDIRECT_URI
    if not callback and public_origin:
        callback = public_origin.rstrip("/") + "/auth/dingtalk/callback"
    return {
        "enabled": cfg["enabled"],
        "mock": SSO_MOCK,
        "hasSecret": bool(cfg["appSecret"]),
        "appKey": cfg["appKey"],
        "corpId": cfg["corpId"],
        "redirectUri": callback,
    }


def new_state():
    return secrets.token_urlsafe(24)


def state_cookie(state, env, public_origin=""):
    secure = ""
    scheme = env.get("wsgi.url_scheme", "http")
    if scheme == "https" or (public_origin or "").startswith("https://"):
        secure = "; Secure"
    return (
        "Set-Cookie",
        f"{STATE_COOKIE}={state}; Path=/; HttpOnly; SameSite=Lax; Max-Age={STATE_MAX_AGE}{secure}",
    )


def clear_state_cookie():
    return ("Set-Cookie", f"{STATE_COOKIE}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0")


def read_state_cookie(env):
    jar = SimpleCookie()
    raw = env.get("HTTP_COOKIE", "")
    if not raw:
        return ""
    try:
        jar.load(raw)
    except Exception:
        return ""
    morsel = jar.get(STATE_COOKIE)
    return morsel.value if morsel else ""


def state_matches(env, presented):
    saved = read_state_cookie(env)
    presented = presented or ""
    if not saved or not presented or len(presented) > 200 or len(saved) > 200:
        return False
    return hmac.compare_digest(saved, presented)


def redirect_uri(public_origin=""):
    if REDIRECT_URI:
        return REDIRECT_URI
    origin = (public_origin or "").rstrip("/")
    require(origin, "请用员工实际打开的网址进入后再试。")
    return origin + "/auth/dingtalk/callback"


def authorize_url(public_origin="", state="", config=None):
    require(state, "缺少登录状态。")
    if SSO_MOCK:
        q = urllib.parse.urlencode({"mock": "1", "state": state})
        return "/auth/dingtalk/callback?" + q
    key, _, corp = _credentials(config)
    require(key, "未启用钉钉登录。", 503)
    if config is not None:
        require(config.get("enabled"), "未启用钉钉登录。", 503)
    params = {
        "redirect_uri": redirect_uri(public_origin),
        "response_type": "code",
        "client_id": key,
        "scope": "openid corpid",
        "state": state,
        "prompt": "consent",
    }
    if corp:
        params["corpId"] = corp
    return "https://login.dingtalk.com/oauth2/auth?" + urllib.parse.urlencode(params)


def _http_json(url, data=None, headers=None, method=None):
    body = None if data is None else json.dumps(data).encode()
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json", **(headers or {})},
        method=method or ("POST" if body is not None else "GET"),
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            payload = json.loads(resp.read().decode())
    except urllib.error.HTTPError as err:
        err.read()
        raise RuntimeError("钉钉接口失败") from err
    except urllib.error.URLError as err:
        raise RuntimeError("无法连接钉钉") from err
    code = payload.get("code", payload.get("errcode")) if isinstance(payload, dict) else None
    if code not in (None, 0, "0"):
        raise RuntimeError("钉钉接口返回错误")
    return payload


def _app_token(config=None):
    key, secret, _ = _credentials(config)
    try:
        payload = _http_json(
            "https://oapi.dingtalk.com/gettoken?" + urllib.parse.urlencode({"appkey": key, "appsecret": secret})
        )
    except RuntimeError:
        return ""
    return payload.get("access_token") or ""


def _require_token(config):
    key, secret, _ = _credentials(config)
    payload = _http_json(
        "https://oapi.dingtalk.com/gettoken?" + urllib.parse.urlencode({"appkey": key, "appsecret": secret})
    )
    token = payload.get("access_token") or ""
    require(token, "没有连上钉钉。请核对应用 Key 和应用密钥。")
    return token


def _userid_by_union(app_token, union_id):
    try:
        payload = _http_json(
            "https://oapi.dingtalk.com/topapi/user/getbyunionid?" + urllib.parse.urlencode({"access_token": app_token}),
            {"unionid": union_id},
        )
    except RuntimeError:
        return ""
    result = payload.get("result") or {}
    return str(result.get("userid") or "")


def _corp_user(app_token, userid):
    try:
        payload = _http_json(
            "https://oapi.dingtalk.com/topapi/v2/user/get?" + urllib.parse.urlencode({"access_token": app_token}),
            {"userid": userid, "language": "zh_CN"},
        )
    except RuntimeError:
        return {}
    result = payload.get("result") or {}
    return result if isinstance(result, dict) else {}


def _dept_name(app_token, dept_id):
    try:
        body = {"dept_id": int(dept_id) if str(dept_id).isdigit() else dept_id, "language": "zh_CN"}
        payload = _http_json(
            "https://oapi.dingtalk.com/topapi/v2/department/get?" + urllib.parse.urlencode({"access_token": app_token}),
            body,
        )
    except RuntimeError:
        return ""
    result = payload.get("result") or {}
    return str(result.get("name") or "")[:40]


def exchange_user(code, config=None):
    if SSO_MOCK:
        return {
            "userid": "ding-mock-user",
            "unionId": "ding-mock-union",
            "name": "钉钉演示学员",
            "dept_id": "1001",
            "dept_name": "解决方案部",
        }
    key, secret, _ = _credentials(config)
    token = _http_json(
        "https://api.dingtalk.com/v1.0/oauth2/userAccessToken",
        {"clientId": key, "clientSecret": secret, "code": code, "grantType": "authorization_code"},
    )
    access = token.get("accessToken")
    require(access, "钉钉没有返回登录信息，请稍后再试。")
    me = _http_json(
        "https://api.dingtalk.com/v1.0/contact/users/me",
        headers={"x-acs-dingtalk-access-token": access},
    )
    union_id = str(me.get("unionId") or "")
    userid = str(me.get("userid") or "")
    app_token = _app_token(config)
    if not userid and union_id and app_token:
        userid = _userid_by_union(app_token, union_id)
    require(userid, "暂时不能用钉钉登录，请联系管理员检查钉钉应用权限。")
    corp = _corp_user(app_token, userid) if app_token else {}
    name = (corp.get("name") or me.get("nick") or me.get("name") or "钉钉用户")[:40]
    depts = corp.get("dept_id_list") or corp.get("deptIdList") or []
    dept_id = str(depts[0]) if depts else ""
    dept_name = _dept_name(app_token, dept_id) if app_token and dept_id else ""
    return {
        "userid": userid,
        "unionId": union_id or userid,
        "name": name,
        "dept_id": dept_id,
        "dept_name": dept_name,
    }


def ensure_sso_tables(db):
    db.execute("""
        CREATE TABLE IF NOT EXISTS sso_dept_map (
            ding_dept_id TEXT PRIMARY KEY,
            dept_name TEXT NOT NULL
        )
    """)
    db.execute("""
        CREATE TABLE IF NOT EXISTS sso_identities (
            provider TEXT NOT NULL,
            external_id TEXT NOT NULL,
            user_id TEXT NOT NULL REFERENCES users(id),
            PRIMARY KEY(provider, external_id)
        )
    """)
    db.execute("""
        CREATE TABLE IF NOT EXISTS sso_login_states (
            state_hash TEXT PRIMARY KEY,
            expires DOUBLE PRECISION NOT NULL
        )
    """)
    db.execute("""
        CREATE TABLE IF NOT EXISTS sso_config (
            id INTEGER PRIMARY KEY CHECK (id=1),
            enabled INTEGER NOT NULL DEFAULT 0,
            app_key TEXT NOT NULL DEFAULT '',
            app_secret TEXT NOT NULL DEFAULT '',
            corp_id TEXT NOT NULL DEFAULT ''
        )
    """)


def remember_state(db, state):
    ensure_sso_tables(db)
    now = time.time()
    db.execute("DELETE FROM sso_login_states WHERE expires<=?", (now,))
    db.execute(
        "INSERT INTO sso_login_states(state_hash, expires) VALUES(?,?)",
        (hashlib.sha256(state.encode()).hexdigest(), now + STATE_MAX_AGE),
    )


def consume_state(db, state):
    ensure_sso_tables(db)
    row = db.execute(
        "DELETE FROM sso_login_states WHERE state_hash=? AND expires>? RETURNING state_hash",
        (hashlib.sha256(state.encode()).hexdigest(), time.time()),
    ).fetchone()
    return row is not None


def _clip(value, limit):
    text = str(value or "").strip()
    require(len(text) <= limit, "填写的内容太长。")
    return text


def save_config(db, actor, data):
    require(is_super(actor), "仅超级管理员可以配置钉钉登录。", 403)
    require(isinstance(data, dict), "钉钉配置格式无效。")
    ensure_sso_tables(db)
    current = active_config(db)
    enabled = bool(data.get("enabled"))
    app_key = _clip(data.get("appKey"), 128)
    secret = _clip(data.get("appSecret"), 256)
    corp_id = _clip(data.get("corpId"), 128)
    if not secret:
        secret = current["appSecret"]
    if enabled:
        require(app_key, "请填写应用 Key。")
        require(secret, "请填写应用密钥。")
    db.execute(
        "INSERT INTO sso_config(id, enabled, app_key, app_secret, corp_id) VALUES(1,?,?,?,?) "
        "ON CONFLICT(id) DO UPDATE SET enabled=excluded.enabled, app_key=excluded.app_key, "
        "app_secret=excluded.app_secret, corp_id=excluded.corp_id",
        (1 if enabled else 0, app_key, _encrypt(secret), corp_id),
    )
    audit(db, actor, "更新钉钉登录", "开启" if enabled else "关闭")
    return {"ok": True}


def test_connection(db, actor, data=None):
    require(is_super(actor), "仅超级管理员可以配置钉钉登录。", 403)
    if SSO_MOCK:
        return {"ok": True, "message": "当前是演示，不会连接真正的钉钉。"}
    cfg = active_config(db)
    require(cfg["appKey"] and cfg["appSecret"], "请先填写应用 Key 和应用密钥，并保存。")
    try:
        _require_token(cfg)
    except RuntimeError:
        require(False, "没有连上钉钉。请核对应用 Key 和应用密钥。")
    return {"ok": True, "message": "已连上钉钉。"}


def fetch_departments(app_token):
    found = []
    seen = set()
    queue = [1]
    calls = 0
    while queue and len(found) < 200 and calls < 80:
        dept_id = queue.pop(0)
        if dept_id in seen:
            continue
        seen.add(dept_id)
        calls += 1
        if dept_id == 1:
            found.append({"id": "1", "name": _dept_name(app_token, "1") or "公司"})
        payload = _http_json(
            "https://oapi.dingtalk.com/topapi/v2/department/listsub?" + urllib.parse.urlencode({"access_token": app_token}),
            {"dept_id": dept_id, "language": "zh_CN"},
        )
        for item in payload.get("result") or []:
            if not isinstance(item, dict) or item.get("dept_id") is None:
                continue
            child = item.get("dept_id")
            found.append({"id": str(child), "name": str(item.get("name") or "未命名部门")[:40]})
            queue.append(child)
            if len(found) >= 200:
                break
    return found[:200]


def list_remote_departments(db, actor, data=None):
    require(is_super(actor), "仅超级管理员可以配置钉钉登录。", 403)
    if SSO_MOCK:
        return {"departments": [{"id": "1001", "name": "解决方案部"}]}
    cfg = active_config(db)
    require(cfg["appKey"] and cfg["appSecret"], "请先填写应用 Key 和应用密钥，并保存。")
    try:
        departments = fetch_departments(_require_token(cfg))
    except RuntimeError:
        require(False, "没有连上钉钉，或还不能读取部门。请核对应用 Key、应用密钥，并在钉钉应用里打开通讯录权限。")
    require(departments, "钉钉里还没有可以读取的部门。")
    return {"departments": departments}


def list_dept_map(db):
    ensure_sso_tables(db)
    return [dict(row) for row in db.execute("SELECT ding_dept_id, dept_name FROM sso_dept_map ORDER BY ding_dept_id")]


def save_dept_map(db, actor, data):
    require(is_super(actor), "仅超级管理员可以维护钉钉部门映射。", 403)
    ensure_sso_tables(db)
    items = data.get("items")
    require(isinstance(items, list) and len(items) <= 500, "部门映射格式无效。")
    departments = set(catalog_names(db, "department"))
    cleaned = []
    seen = set()
    for item in items:
        require(isinstance(item, dict), "部门映射格式无效。")
        ding_id = str(item.get("ding_dept_id", "")).strip()
        dept = str(item.get("dept_name", "")).strip()
        require(ding_id and len(ding_id) <= 64, "钉钉部门 ID 无效。")
        require(dept in departments, f"部门「{dept}」不在分类与标签中。")
        require(ding_id not in seen, "钉钉部门 ID 重复。")
        seen.add(ding_id)
        cleaned.append((ding_id, dept))
    db.execute("DELETE FROM sso_dept_map")
    for ding_id, dept in cleaned:
        db.execute("INSERT INTO sso_dept_map(ding_dept_id, dept_name) VALUES(?,?)", (ding_id, dept))
    audit(db, actor, "更新钉钉部门映射", str(len(cleaned)))
    return {"ok": True, "items": [{"ding_dept_id": a, "dept_name": b} for a, b in cleaned]}


def resolve_department(db, ding_dept_id, fallback_name=""):
    ensure_sso_tables(db)
    if ding_dept_id:
        row = db.execute("SELECT dept_name FROM sso_dept_map WHERE ding_dept_id=?", (ding_dept_id,)).fetchone()
        if row:
            return row["dept_name"]
    departments = catalog_names(db, "department")
    if fallback_name and fallback_name in departments:
        return fallback_name
    require(False, "钉钉部门尚未映射，请联系管理员在钉钉设置中配置。", 403)


def upsert_user(db, profile):
    ensure_sso_tables(db)
    external = profile["userid"]
    linked = db.execute(
        "SELECT user_id FROM sso_identities WHERE provider=? AND external_id=?",
        ("dingtalk", external),
    ).fetchone()
    dept = resolve_department(db, profile.get("dept_id", ""), profile.get("dept_name", ""))
    if linked:
        user_id = linked["user_id"]
        db.execute("UPDATE users SET name=?, dept=? WHERE id=? AND status!='removed'",
                   (profile["name"], dept, user_id))
        user = db.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
        require(user and user["status"] == "active", "账号已停用，请联系管理员。", 403)
        return user
    # Stable login id derived from DingTalk userid.
    digest = hashlib.sha1(external.encode()).hexdigest()[:10]
    user_id = "dd_" + digest
    existing = db.execute("SELECT id FROM users WHERE id=?", (user_id,)).fetchone()
    if existing:
        owner = db.execute(
            "SELECT external_id FROM sso_identities WHERE provider=? AND user_id=?",
            ("dingtalk", user_id),
        ).fetchone()
        if not owner or owner["external_id"] != external:
            user_id = "dd_" + digest + "_" + secrets.token_hex(3)
            existing = None
    if not existing:
        salt = secrets.token_hex(16)
        # Password login disabled for SSO-provisioned accounts until admin resets.
        db.execute(
            "INSERT INTO users(id,name,dept,role,roles,salt,pw,status,revision) VALUES(?,?,?,?,?,?,?,?,1)",
            (user_id, profile["name"], dept, LEARNER, dumps([LEARNER]), salt, pw_hash(generate_password(), salt), "active"),
        )
    db.execute(
        "INSERT INTO sso_identities(provider,external_id,user_id) VALUES(?,?,?) "
        "ON CONFLICT(provider,external_id) DO UPDATE SET user_id=excluded.user_id",
        ("dingtalk", external, user_id),
    )
    user = db.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    require(user and user["status"] == "active", "账号不可用。", 403)
    return user


def create_session(db, user, env, public_origin=""):
    now = time.time()
    db.execute("DELETE FROM sessions WHERE expires<=?", (now,))
    token = secrets.token_urlsafe(36)
    db.execute(
        "INSERT INTO sessions(token,user_id,expires,via_sso) VALUES(?,?,?,TRUE)",
        (hashlib.sha256(token.encode()).hexdigest(), user["id"], now + 12 * 3600),
    )
    audit(db, user, "钉钉登录", user["id"])
    secure = ""
    scheme = env.get("wsgi.url_scheme", "http")
    if scheme == "https" or (public_origin or "").startswith("https://"):
        secure = "; Secure"
    return [
        ("Set-Cookie", "academy_session=" + token + "; Path=/; HttpOnly; SameSite=Lax; Max-Age=43200" + secure)
    ]
