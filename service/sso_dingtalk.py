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

from model import LEARNER, SUPER, audit, catalog_names, dumps, generate_password, is_super, pw_hash, require

APP_KEY = os.environ.get("DINGTALK_APP_KEY", "").strip()
APP_SECRET = os.environ.get("DINGTALK_APP_SECRET", "").strip()
CORP_ID = os.environ.get("DINGTALK_CORP_ID", "").strip()
AGENT_ID = os.environ.get("DINGTALK_AGENT_ID", "").strip()
REDIRECT_URI = os.environ.get("DINGTALK_REDIRECT_URI", "").strip()
SSO_MOCK = os.environ.get("ACADEMY_SSO_MOCK", "").strip() in ("1", "true", "TRUE", "yes")


def configured():
    return SSO_MOCK or bool(APP_KEY and APP_SECRET)


def redirect_uri(public_origin=""):
    if REDIRECT_URI:
        return REDIRECT_URI
    origin = (public_origin or "").rstrip("/")
    require(origin, "未配置钉钉回调地址（DINGTALK_REDIRECT_URI 或 ACADEMY_PUBLIC_ORIGIN）。")
    return origin + "/auth/dingtalk/callback"


OAUTH_COOKIE = "academy_oauth_state"


def https_cookie(env, public_origin=""):
    scheme = env.get("wsgi.url_scheme", "http") if env else "http"
    return scheme == "https" or (public_origin or "").startswith("https://")


def oauth_cookie(value, max_age, secure=False):
    flag = "; Secure" if secure else ""
    return f"{OAUTH_COOKIE}={value}; Path=/auth/dingtalk; HttpOnly; SameSite=Lax; Max-Age={max_age}{flag}"


def begin_login(public_origin="", secure=False):
    state = secrets.token_urlsafe(24)
    url = authorize_url(public_origin, state)
    return url, oauth_cookie(state, 600, secure)


def clear_state_cookie(secure=False):
    return ("Set-Cookie", oauth_cookie("", 0, secure))


def verify_state(cookie_header, query_state):
    from http.cookies import SimpleCookie
    saved = ""
    jar = SimpleCookie()
    try:
        jar.load(cookie_header or "")
    except Exception:
        saved = ""
    else:
        morsel = jar.get(OAUTH_COOKIE)
        saved = morsel.value if morsel else ""
    sent = query_state or ""
    require(sent and saved and len(sent) == len(saved) and hmac.compare_digest(sent, saved),
            "钉钉登录已失效，请重新发起。", 400)


def authorize_url(public_origin="", state=""):
    require(configured(), "未启用钉钉登录。", 503)
    if SSO_MOCK:
        q = urllib.parse.urlencode({"mock": "1", "state": state or secrets.token_urlsafe(12)})
        return "/auth/dingtalk/callback?" + q
    params = {
        "redirect_uri": redirect_uri(public_origin),
        "response_type": "code",
        "client_id": APP_KEY,
        "scope": "openid corpid",
        "state": state or secrets.token_urlsafe(16),
        "prompt": "consent",
    }
    if CORP_ID:
        params["corpId"] = CORP_ID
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
        detail = err.read().decode(errors="replace")[:300]
        raise RuntimeError(f"钉钉接口失败：{err.code} {detail}") from err
    except urllib.error.URLError as err:
        raise RuntimeError(f"无法连接钉钉：{err.reason}") from err
    if isinstance(payload, dict) and payload.get("code") not in (None, 0, "0"):
        raise RuntimeError(payload.get("message") or payload.get("errmsg") or "钉钉接口返回错误")
    return payload


def exchange_user(code):
    if SSO_MOCK:
        return {
            "userid": "ding-mock-user",
            "unionId": "ding-mock-union",
            "name": "钉钉演示学员",
            "dept_id": "1001",
            "dept_name": "解决方案部",
        }
    token = _http_json(
        "https://api.dingtalk.com/v1.0/oauth2/userAccessToken",
        {"clientId": APP_KEY, "clientSecret": APP_SECRET, "code": code, "grantType": "authorization_code"},
    )
    access = token.get("accessToken")
    require(access, "钉钉未返回用户令牌。")
    me = _http_json(
        "https://api.dingtalk.com/v1.0/contact/users/me",
        headers={"x-acs-dingtalk-access-token": access},
    )
    userid = me.get("userid") or me.get("openId") or me.get("unionId")
    require(userid, "钉钉未返回用户标识。")
    dept_id, dept_name = "", ""
    try:
        app_token = _http_json(
            "https://oapi.dingtalk.com/gettoken?" + urllib.parse.urlencode({"appkey": APP_KEY, "appsecret": APP_SECRET})
        ).get("access_token")
        if app_token and userid:
            detail = _http_json(
                "https://oapi.dingtalk.com/topapi/v2/user/get?" + urllib.parse.urlencode({"access_token": app_token}),
                {"userid": userid},
            )
            result = detail.get("result") or {}
            depts = result.get("dept_id_list") or result.get("deptIdList") or []
            if depts:
                dept_id = str(depts[0])
    except RuntimeError:
        dept_id = ""
    return {
        "userid": str(userid),
        "unionId": str(me.get("unionId") or userid),
        "name": (me.get("nick") or me.get("name") or "钉钉用户")[:40],
        "dept_id": str(dept_id),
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
    if SSO_MOCK and "解决方案部" in departments:
        return "解决方案部"
    require(False, "钉钉部门尚未映射，请联系管理员在全站设置中配置。", 403)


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
        "INSERT INTO sessions VALUES(?,?,?)",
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
