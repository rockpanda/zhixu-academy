"""DingTalk login state, identity resolution, and department mapping."""
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
import urllib.parse
from pathlib import Path
from wsgiref.util import setup_testing_defaults

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "service"))
import server
import sso_dingtalk
from model import initialize


class DingTalkLogin(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        from unittest.mock import patch
        from cryptography.fernet import Fernet
        key = Path(cls.tmp.name) / "key"
        key.write_bytes(Fernet.generate_key())
        env = patch.dict(os.environ, ACADEMY_SECRET_KEY_FILE=str(key))
        env.start()
        cls.addClassCleanup(env.stop)
        cls.previous_config = server.CONFIG
        server.CONFIG = Path(cls.tmp.name)
        (server.CONFIG / "media").mkdir()
        cls.creds = {key: pw for key, _, _, pw in initialize(server.CONFIG / "academy.sqlite3")}
        cls.saved = {
            "SSO_MOCK": sso_dingtalk.SSO_MOCK,
            "APP_KEY": sso_dingtalk.APP_KEY,
            "APP_SECRET": sso_dingtalk.APP_SECRET,
            "CORP_ID": sso_dingtalk.CORP_ID,
            "REDIRECT_URI": sso_dingtalk.REDIRECT_URI,
        }

    @classmethod
    def tearDownClass(cls):
        for key, value in cls.saved.items():
            setattr(sso_dingtalk, key, value)
        server.CONFIG = cls.previous_config
        cls.tmp.cleanup()

    def setUp(self):
        import db as dbapi
        dbapi.ACTIVE_SCHEMA = dbapi.schema_for_path(server.CONFIG / "academy.sqlite3")
        from contextlib import closing
        from model import database
        with closing(database()) as db:
            sso_dingtalk.ensure_sso_tables(db)
            db.execute("DELETE FROM sso_config")
            db.commit()
        sso_dingtalk.SSO_MOCK = True
        sso_dingtalk.APP_KEY = ""
        sso_dingtalk.APP_SECRET = ""
        sso_dingtalk.CORP_ID = ""
        sso_dingtalk.REDIRECT_URI = ""

    def req(self, path, method="GET", cookie="", data=None):
        env = {}
        setup_testing_defaults(env)
        body = json.dumps(data).encode() if data is not None else b""
        page, _, query = path.partition("?")
        env.update(
            PATH_INFO=page,
            QUERY_STRING=query,
            REQUEST_METHOD=method,
            CONTENT_LENGTH=str(len(body)),
            CONTENT_TYPE="application/json",
            HTTP_HOST="test.local",
        )
        env["wsgi.input"] = io.BytesIO(body)
        if cookie:
            env["HTTP_COOKIE"] = cookie
        result = {}

        def start(status, headers):
            result["status"] = int(status.split()[0])
            result["headers"] = list(headers)

        payload = b"".join(server.app(env, start))
        return result["status"], result["headers"], payload

    def header(self, headers, name):
        return next(value for key, value in headers if key.lower() == name.lower())

    def set_cookies(self, headers):
        return [value for key, value in headers if key.lower() == "set-cookie"]

    def begin(self):
        status, headers, _ = self.req("/auth/dingtalk")
        self.assertEqual(status, 303)
        location = self.header(headers, "Location")
        state = urllib.parse.parse_qs(urllib.parse.urlparse(location).query)["state"][0]
        cookie = next(item for item in self.set_cookies(headers) if item.startswith("academy_dingtalk_state="))
        cookie = cookie.split(";", 1)[0]
        return location, cookie, state

    def test_secret_migration_and_wrong_key(self):
        from contextlib import closing
        from cryptography.fernet import Fernet
        from model import database
        with closing(database()) as db, db:
            db.execute("INSERT INTO sso_config(id,enabled,app_secret) VALUES(1,1,?)", ("legacy-secret",))
            sso_dingtalk.secure_config(db)
            sso_dingtalk.secure_config(db)
            value = db.execute("SELECT app_secret FROM sso_config").fetchone()[0]
            self.assertNotIn("legacy-secret", value)
            self.assertEqual(sso_dingtalk.active_config(db)["appSecret"], "legacy-secret")
            key = Path(os.environ["ACADEMY_SECRET_KEY_FILE"])
            original = key.read_bytes()
            try:
                key.write_bytes(Fernet.generate_key())
                with self.assertRaises(RuntimeError):
                    sso_dingtalk.secure_config(db)
            finally:
                key.write_bytes(original)

    def test_disabled_login_returns_503(self):
        sso_dingtalk.SSO_MOCK = False
        status, _, body = self.req("/auth/dingtalk")
        self.assertEqual(status, 503)
        self.assertIn("未启用钉钉登录", body.decode())

    def test_callback_rejects_missing_or_mismatched_state(self):
        status, headers, body = self.req("/auth/dingtalk/callback?mock=1&state=nope")
        self.assertEqual(status, 401)
        self.assertIn("请从登录页重新进入", body.decode())
        cleared = "\n".join(self.set_cookies(headers))
        self.assertIn("Max-Age=0", cleared)
        self.assertNotIn("academy_session", cleared)
        _, cookie, state = self.begin()
        status, _, body = self.req("/auth/dingtalk/callback?mock=1&state=other", cookie=cookie)
        self.assertEqual(status, 401)
        self.assertNotIn(state, body.decode())

    def test_mock_login_maps_department_and_does_not_take_an_existing_id(self):
        from contextlib import closing
        from model import database
        digest = hashlib.sha1(b"ding-mock-user").hexdigest()[:10]
        occupied = "dd_" + digest
        with closing(database()) as db:
            admin = db.execute("SELECT salt, pw, dept, roles FROM users WHERE id='admin'").fetchone()
            db.execute(
                "INSERT INTO users(id,name,dept,role,roles,salt,pw,status,revision) VALUES(?,?,?,?,?,?,?,?,1)",
                (occupied, "已被占用", admin["dept"], "超级管理员", admin["roles"], admin["salt"], admin["pw"], "active"),
            )
            db.commit()
        _, cookie, state = self.begin()
        location = f"/auth/dingtalk/callback?mock=1&state={urllib.parse.quote(state)}"
        status, headers, body = self.req(location, cookie=cookie)
        self.assertEqual(status, 303, body)
        issued = "\n".join(self.set_cookies(headers))
        self.assertIn("academy_session=", issued)
        self.assertIn("Max-Age=0", issued)
        session = next(item for item in self.set_cookies(headers) if "academy_session=" in item)
        session = session.split("academy_session=", 1)[1].split(";", 1)[0]
        status, _, body = self.req("/api/state", cookie="academy_session=" + session)
        user = json.loads(body)["user"]
        self.assertEqual(user["name"], "钉钉演示学员")
        self.assertEqual(user["dept"], "解决方案部")
        self.assertEqual(user["role"], "普通用户")
        self.assertNotEqual(user["id"], occupied)
        status, _, _ = self.req(location, cookie=cookie)
        self.assertEqual(status, 401)
        from contextlib import closing
        from model import database
        with closing(database()) as db:
            kept = db.execute("SELECT name, role FROM users WHERE id=?", (occupied,)).fetchone()
        self.assertEqual(kept["name"], "已被占用")
        self.assertEqual(kept["role"], "超级管理员")

    def test_unmapped_department_stays_on_the_login_page(self):
        original = sso_dingtalk.exchange_user
        sso_dingtalk.exchange_user = lambda code, config=None: {
            "userid": "ding-other",
            "unionId": "ding-other-union",
            "name": "未映射学员",
            "dept_id": "9999",
            "dept_name": "外部部门",
        }
        try:
            _, cookie, state = self.begin()
            status, _, body = self.req(
                f"/auth/dingtalk/callback?mock=1&state={urllib.parse.quote(state)}",
                cookie=cookie,
            )
        finally:
            sso_dingtalk.exchange_user = original
        text = body.decode()
        self.assertEqual(status, 403)
        self.assertIn("钉钉设置", text)
        self.assertNotIn("全站设置", text)
        self.assertIn("登录", text)

    def test_exchange_resolves_union_id_and_hides_upstream_bodies(self):
        sso_dingtalk.SSO_MOCK = False
        sso_dingtalk.APP_KEY = "key"
        sso_dingtalk.APP_SECRET = "secret"
        seen = []

        def fake(url, data=None, headers=None, method=None):
            seen.append(url)
            if "userAccessToken" in url:
                return {"accessToken": "user-token"}
            if "contact/users/me" in url:
                self.assertEqual(headers["x-acs-dingtalk-access-token"], "user-token")
                return {"unionId": "U1", "openId": "O1", "nick": "阿宁"}
            if "gettoken" in url:
                self.assertIn("appsecret=secret", url)
                return {"errcode": 0, "access_token": "app-token"}
            if "getbyunionid" in url:
                self.assertEqual(data["unionid"], "U1")
                return {"errcode": 0, "result": {"userid": "staff-9"}}
            if "topapi/v2/user/get" in url:
                self.assertEqual(data["userid"], "staff-9")
                return {"errcode": 0, "result": {"name": "阿宁", "dept_id_list": [42]}}
            if "department/get" in url:
                self.assertEqual(data["dept_id"], 42)
                return {"errcode": 0, "result": {"name": "解决方案部"}}
            raise AssertionError(url)

        original = sso_dingtalk._http_json
        sso_dingtalk._http_json = fake
        try:
            profile = sso_dingtalk.exchange_user("auth-code")
        finally:
            sso_dingtalk._http_json = original
        self.assertEqual(profile["userid"], "staff-9")
        self.assertEqual(profile["unionId"], "U1")
        self.assertEqual(profile["dept_id"], "42")
        self.assertEqual(profile["dept_name"], "解决方案部")
        self.assertTrue(any("getbyunionid" in url for url in seen))
        import urllib.error
        import urllib.request
        opener = urllib.request.urlopen

        def http_error(req, timeout=15):
            raise urllib.error.HTTPError(req.full_url, 400, "Bad", {}, io.BytesIO(b"secret-body"))

        urllib.request.urlopen = http_error
        try:
            with self.assertRaises(RuntimeError) as caught:
                sso_dingtalk._http_json("https://api.dingtalk.com/v1.0/oauth2/userAccessToken", {})
        finally:
            urllib.request.urlopen = opener
        self.assertEqual(str(caught.exception), "钉钉接口失败")
        self.assertNotIn("secret-body", str(caught.exception))

        def error_json(req, timeout=15):
            class Resp:
                def read(self):
                    return b'{"errcode":40078,"errmsg":"token leaked in body"}'
                def __enter__(self):
                    return self
                def __exit__(self, *args):
                    return False
            return Resp()

        urllib.request.urlopen = error_json
        try:
            with self.assertRaises(RuntimeError) as caught:
                sso_dingtalk._http_json("https://oapi.dingtalk.com/gettoken")
        finally:
            urllib.request.urlopen = opener
        self.assertEqual(str(caught.exception), "钉钉接口返回错误")
        self.assertNotIn("leaked", str(caught.exception))

    def test_super_admin_sees_status_without_secrets(self):
        sso_dingtalk.SSO_MOCK = False
        sso_dingtalk.APP_KEY = "ding-key"
        sso_dingtalk.APP_SECRET = "ding-secret"
        sso_dingtalk.CORP_ID = "corp-1"
        sso_dingtalk.REDIRECT_URI = "https://academy.example/auth/dingtalk/callback"
        body = urllib.parse.urlencode({"username": "admin", "password": self.creds["admin"]}).encode()
        env = {}
        setup_testing_defaults(env)
        env.update(
            PATH_INFO="/login",
            QUERY_STRING="",
            REQUEST_METHOD="POST",
            CONTENT_LENGTH=str(len(body)),
            CONTENT_TYPE="application/x-www-form-urlencoded",
            HTTP_HOST="test.local",
        )
        env["wsgi.input"] = io.BytesIO(body)
        result = {}

        def start(code, header):
            result["status"] = int(code.split()[0])
            result["headers"] = list(header)

        server.app(env, start)
        self.assertEqual(result["status"], 303)
        cookie = self.header(result["headers"], "Set-Cookie").split(";", 1)[0]
        status, _, payload = self.req("/api/state", cookie=cookie)
        self.assertEqual(status, 200)
        text = payload.decode()
        state = json.loads(payload)["state"]["dingtalkStatus"]
        self.assertTrue(state["enabled"])
        self.assertFalse(state["mock"])
        self.assertEqual(state["appKey"], "ding-key")
        self.assertEqual(state["corpId"], "corp-1")
        self.assertTrue(state["hasSecret"])
        self.assertEqual(state["redirectUri"], "https://academy.example/auth/dingtalk/callback")
        self.assertNotIn("ding-secret", text)
        self.assertNotIn("appSecret", text)

    def login(self, username):
        body = urllib.parse.urlencode({"username": username, "password": self.creds[username]}).encode()
        env = {}
        setup_testing_defaults(env)
        env.update(
            PATH_INFO="/login",
            QUERY_STRING="",
            REQUEST_METHOD="POST",
            CONTENT_LENGTH=str(len(body)),
            CONTENT_TYPE="application/x-www-form-urlencoded",
            HTTP_HOST="test.local",
        )
        env["wsgi.input"] = io.BytesIO(body)
        result = {}

        def start(code, header):
            result["status"] = int(code.split()[0])
            result["headers"] = list(header)

        server.app(env, start)
        self.assertEqual(result["status"], 303)
        return self.header(result["headers"], "Set-Cookie").split(";", 1)[0]

    def test_saved_settings_turn_on_login_and_keep_the_secret(self):
        sso_dingtalk.SSO_MOCK = False
        cookie = self.login("admin")
        status, _, body = self.req("/api/dingtalk-config", "POST", cookie, {
            "enabled": True, "appKey": "ui-key", "appSecret": "ui-secret", "corpId": "ui-corp",
        })
        self.assertEqual(status, 200, body)
        self.assertNotIn(b"ui-secret", body)
        status, _, payload = self.req("/api/state", cookie=cookie)
        state = json.loads(payload)["state"]["dingtalkStatus"]
        self.assertEqual(state["appKey"], "ui-key")
        self.assertEqual(state["corpId"], "ui-corp")
        self.assertTrue(state["hasSecret"])
        self.assertTrue(state["redirectUri"].endswith("/auth/dingtalk/callback"))
        self.assertNotIn("ui-secret", payload.decode())
        status, headers, _ = self.req("/auth/dingtalk")
        self.assertEqual(status, 303)
        self.assertIn("client_id=ui-key", self.header(headers, "Location"))
        self.assertIn("corpId=ui-corp", self.header(headers, "Location"))
        status, _, body = self.req("/api/dingtalk-config", "POST", cookie, {
            "enabled": True, "appKey": "ui-key", "appSecret": "", "corpId": "ui-corp",
        })
        self.assertEqual(status, 200, body)
        seen = []

        def fake(url, data=None, headers=None, method=None):
            seen.append(url)
            return {"errcode": 0, "access_token": "tok"}

        original = sso_dingtalk._http_json
        sso_dingtalk._http_json = fake
        try:
            status, _, body = self.req("/api/dingtalk-test", "POST", cookie, {})
        finally:
            sso_dingtalk._http_json = original
        self.assertEqual(status, 200, body)
        self.assertIn("已连上钉钉", body.decode())
        self.assertTrue(any("appsecret=ui-secret" in url for url in seen))
        student = self.login("student")
        status, _, body = self.req("/api/dingtalk-config", "POST", student, {
            "enabled": True, "appKey": "other", "appSecret": "nope", "corpId": "",
        })
        self.assertEqual(status, 403, body)
        status, _, body = self.req("/api/dingtalk-config", "POST", cookie, {
            "enabled": False, "appKey": "ui-key", "appSecret": "", "corpId": "",
        })
        self.assertEqual(status, 200, body)
        status, _, body = self.req("/auth/dingtalk")
        self.assertEqual(status, 503)
        self.assertIn("未启用钉钉登录", body.decode())

    def test_department_choices_come_from_dingtalk(self):
        cookie = self.login("admin")
        status, _, body = self.req("/api/dingtalk-departments", "POST", cookie, {})
        self.assertEqual(status, 200, body)
        self.assertEqual(json.loads(body)["departments"], [{"id": "1001", "name": "解决方案部"}])

        def fake(url, data=None, headers=None, method=None):
            if "department/get" in url:
                return {"errcode": 0, "result": {"name": "知序"}}
            if "listsub" in url:
                if data["dept_id"] == 1:
                    return {"errcode": 0, "result": [{"dept_id": 2, "name": "解决方案部"}]}
                return {"errcode": 0, "result": []}
            raise AssertionError(url)

        original = sso_dingtalk._http_json
        sso_dingtalk._http_json = fake
        try:
            rows = sso_dingtalk.fetch_departments("token")
        finally:
            sso_dingtalk._http_json = original
        self.assertEqual(rows, [{"id": "1", "name": "知序"}, {"id": "2", "name": "解决方案部"}])
