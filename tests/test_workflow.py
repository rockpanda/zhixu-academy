"""Integration tests use independent authenticated WSGI sessions and a temporary database."""
import copy
import io
import json
import os
import sys
import tempfile
import time
import unittest
import urllib.parse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo
from wsgiref.util import setup_testing_defaults

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"service"))
import server
from model import initialize,today

class PilotWorkflow(unittest.TestCase):
    def setUp(self):
        import db as dbapi
        from unittest.mock import patch
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        config = patch.object(server, "CONFIG", Path(self.tmp.name))
        config.start()
        self.addCleanup(config.stop)
        schema = patch.object(dbapi, "ACTIVE_SCHEMA", None)
        schema.start()
        self.addCleanup(schema.stop)
        (server.CONFIG/"media").mkdir()
        self.creds={key:pw for key,_,_,pw in initialize(server.CONFIG/"academy.sqlite3")}
        self.cookies={}

    def begin_study(self, person, data, elapsed):
        from contextlib import closing
        from model import database
        self.post(person, "study-start", data)
        with closing(database()) as db, db:
            db.execute("UPDATE study_clock SET checked_at=checked_at-? WHERE person=?", (elapsed, person))

    def req(self,path,person=None,method="GET",data=None,raw=None,mime=None,headers=None,source=None):
        env={};setup_testing_defaults(env)
        body=raw if raw is not None else (json.dumps(data).encode() if data is not None else b"")
        pp,_,q=path.partition("?")
        env.update(PATH_INFO=pp,QUERY_STRING=q,REQUEST_METHOD=method,CONTENT_LENGTH=str(os.fstat(source.fileno()).st_size if source is not None else len(body)),CONTENT_TYPE=mime or "application/json",HTTP_HOST="test.local")
        env["wsgi.input"]=source if source is not None else io.BytesIO(body)
        if person and person in self.cookies:env["HTTP_COOKIE"]=self.cookies[person]
        env.update(headers or {})
        result=[]
        def start(s,h):result.extend([int(s.split()[0]),dict(h)])
        b=b"".join(server.app(env,start))
        return result[0],result[1],b

    def login(self,p, *, change=True):
        s,h,_=self.req("/login",method="POST",raw=urllib.parse.urlencode(dict(username=p,password=self.creds[p])).encode(),mime="application/x-www-form-urlencoded")
        self.assertEqual(s,303);self.cookies[p]=h["Set-Cookie"].split(";")[0]

        if change and h["Location"] == "/change-password":
            from model import generate_password
            new = generate_password()
            payload = dict(current=self.creds[p], password=new, confirmation=new)
            result = self.req("/change-password",p,"POST",raw=urllib.parse.urlencode(payload).encode(),
                              mime="application/x-www-form-urlencoded")
            self.assertEqual(result[0],303)
            self.creds[p] = new
            self.login(p, change=False)
        return h["Location"]

    def state(self,p):
        s,_,b=self.req("/api/state",p);self.assertEqual(s,200);return json.loads(b)["state"]

    def post(self,p,name,data,code=200):
        s,_,b=self.req("/api/"+name,p,"POST",data);self.assertEqual(s,code,b);return json.loads(b)

    def bind_fixture_wechat(self, person, identity, *, verify_pin=False):
        from contextlib import closing
        from unittest.mock import patch
        import weixin
        from model import database

        with patch.object(weixin, "new_qr", return_value={
            "qrcode": "qr-ticket-fixture",
            "qrcode_img_content": "https://ilinkai.weixin.qq.com/qr-test",
        }):
            qr = self.post(person, "wechat/bind", {})
        self.assertTrue(qr["image"].startswith("data:image/svg+xml;base64,"))
        fields = {"id": qr["id"]}
        if verify_pin:
            self.assertEqual(self.post("engineer", "wechat/poll", fields)["status"], "expired")
            with patch.object(weixin, "poll_qr", return_value={"status": "confirmed_but_need_verifycode"}):
                self.assertEqual(self.post(person, "wechat/poll", fields)["status"], "pin")
            with closing(database()) as db, db:
                db.execute("UPDATE wechat_challenges SET next_poll=0 WHERE person=?", (person,))
            fields["pin"] = "1234"
        with patch.object(weixin, "poll_qr", return_value={
            "status": "confirmed", "bot_token": "fixture-token-"+identity,
            "ilink_bot_id": "bot-"+identity, "ilink_user_id": identity,
        }) as remote:
            result = self.post(person, "wechat/poll", fields)
            if verify_pin:
                self.assertEqual(remote.call_args.args[-1], "1234")
        self.assertNotIn("fixture-token", json.dumps(result))
        return result["status"]

    def activate_fixture_wechat(self, person, identity):
        from contextlib import closing
        from unittest.mock import patch
        from model import database
        import notification_worker
        import weixin

        with closing(database()) as db:
            row = db.execute("SELECT * FROM wechat_bindings WHERE person=?", (person,)).fetchone()
        self.assertNotIn("fixture-token", row["secret"])
        for sender in ("unrelated-fixture", identity):
            with patch.object(weixin, "receive", return_value={"msgs": [
                {"message_type": 1, "from_user_id": sender, "to_user_id": "bot-"+identity,
                 "context_token": "conversation-"+sender},
            ]}):
                notification_worker.refresh_context(server.CONFIG, row)
            payload = json.loads(self.req("/api/wechat/status", person)[2])
            self.assertEqual(payload["state"], "ready" if sender == identity else "needs-message")
            self.assertNotIn("conversation-", json.dumps(payload))

    def test_wechat_binding_delivery_and_disconnect_are_scoped(self):
        from contextlib import closing
        from unittest.mock import patch
        import notification_worker
        import wechat
        import weixin
        from model import database

        for person in ("student","engineer","admin"):
            self.login(person)
        self.assertEqual(self.req("/api/wechat/status", "student")[0],404)
        with patch.object(wechat,"ENABLED",True):
            self.assertEqual(self.req("/api/wechat/status")[0],401)
            self.assertEqual(self.bind_fixture_wechat("student","student-wx",verify_pin=True),"confirmed")
            self.assertEqual(self.bind_fixture_wechat("engineer","student-wx"),"already-bound")
            self.assertEqual(self.bind_fixture_wechat("engineer","engineer-wx"),"confirmed")
            self.activate_fixture_wechat("student","student-wx")
            self.activate_fixture_wechat("engineer","engineer-wx")
            self.post("student", "wechat/test", {}, 202)
            self.post("engineer", "wechat/test", {}, 202)
            with closing(database()) as db, db:
                queued = notification_worker.claim_message(db,time.time())
            self.assertEqual(queued["person"], "student")
            with patch.object(weixin, "send", return_value="accepted") as outbound:
                notification_worker.deliver(server.CONFIG, queued)
            self.assertEqual(outbound.call_args.args[0]["user"], "student-wx")
            self.assertEqual(outbound.call_args.args[0]["context"], "conversation-student-wx")
            with closing(database()) as db, db:
                second = notification_worker.claim_message(db,time.time())
            self.assertEqual(second["person"], "engineer")
            self.post("engineer", "wechat/disconnect", {})
            with patch.object(weixin, "send") as outbound:
                notification_worker.deliver(server.CONFIG, second)
            outbound.assert_not_called()
            with closing(database()) as db, db:
                self.assertIsNone(notification_worker.claim_message(db,time.time()))
            self.assertEqual(json.loads(self.req("/api/wechat/status","student")[2])["last"]["state"], "accepted")
            self.post("student", "wechat/disconnect", {})
            state = json.loads(self.req("/api/wechat/status", "student")[2])
            self.assertEqual(state["state"], "unbound")
            self.assertIsNone(state["last"])
            self.assertEqual(self.bind_fixture_wechat("student", "student-wx"), "confirmed")
            state = json.loads(self.req("/api/wechat/status", "student")[2])
            self.assertEqual(state["state"], "needs-message")
            self.assertIsNone(state["last"])

    def test_wechat_task_due_and_remind_dedupe_and_skip_completed(self):
        from contextlib import closing
        from datetime import date,timedelta
        from unittest.mock import patch
        import notification_worker
        import wechat
        import weixin
        from model import database

        self.login("student")
        self.login("admin")
        due = (date.fromisoformat(today())+timedelta(days=1)).isoformat()
        args = dict(id="wx-assignment",course="cloud",people=["student"],due=due)
        with patch.object(wechat,"ENABLED",True):
            self.assertEqual(self.bind_fixture_wechat("student","student-wx"),"confirmed")
            self.activate_fixture_wechat("student","student-wx")
            self.post("admin","task",args)
            self.post("admin","task",args)
            self.post("admin","remind",{"id":args["id"]})
            self.post("admin","remind",{"id":args["id"]})
            with closing(database()) as db, db:
                wechat.schedule_due(db)
                wechat.schedule_due(db)
                self.assertEqual({r[0] for r in db.execute(
                    "SELECT kind FROM wechat_outbox WHERE task=?",(args["id"],))}, {"assigned","remind","due"})
                self.assertEqual(db.execute(
                    "SELECT count(*) FROM wechat_outbox WHERE task=?",(args["id"],)).fetchone()[0],3)
                first = notification_worker.claim_message(db,time.time())
            with patch.object(weixin,"send",side_effect=weixin.WeixinError()):
                notification_worker.deliver(server.CONFIG, first)
            with closing(database()) as db, db:
                self.assertEqual(db.execute("SELECT state FROM wechat_outbox WHERE id=?",(first["id"],)).fetchone()[0],"unknown")
                course = json.loads(db.execute("SELECT body FROM courses WHERE id='cloud'").fetchone()[0])
                for chapter in course["chapters"]:
                    db.execute("INSERT OR REPLACE INTO records VALUES(?,?,?,?)",
                               ("student","cloud",chapter["id"],json.dumps({"done":True,"completedAt":today()})))
                self.assertIsNone(notification_worker.claim_message(db,time.time()))
                self.assertIsNone(notification_worker.claim_message(db,time.time()))
                self.assertEqual(db.execute("SELECT count(*) FROM wechat_outbox WHERE state='cancelled' AND task=?",
                                            (args["id"],)).fetchone()[0],2)

    def test_wechat_transport_accepts_only_provider_origins(self):
        import weixin

        self.assertEqual(weixin.trusted_origin("https://ilinkai.weixin.qq.com/"), weixin.ORIGIN)
        for origin in ("http://ilinkai.weixin.qq.com", "https://ilinkai.weixin.qq.com:444",
                       "https://example.org", "https://ilinkai.weixin.qq.com/unexpected"):
            with self.assertRaises(weixin.WeixinError):
                weixin.trusted_origin(origin)

    def test_onboarding_pack_assigns_tasks_within_scope_and_keeps_history(self):
        for person in ("admin", "manager", "student"):
            self.login(person)
        path = "/api/onboarding-packs"
        self.assertEqual(self.req(path, "student")[0], 403)
        pack = dict(id="starter", title="新人入职", days=14, courses=["cloud", "ai"], revision=0)
        self.post("manager", "onboarding-pack", pack, 403)
        self.post("admin", "onboarding-pack", dict(pack, days=True), 400)
        self.post("admin", "onboarding-pack", pack)
        view = json.loads(self.req(path, "manager")[2])
        self.assertFalse(view["canManage"])
        stored, = view["packs"]
        self.assertEqual((stored["days"], stored["revision"], stored["usable"]), (14, 1, True))
        selection = dict(pack=pack["id"], packRevision=1, courses=pack["courses"],
                         people=["student"], due=today(), title=pack["title"])
        self.post("manager", "task-assignment-preview", dict(selection, people=["engineer"]), 409)
        self.post("manager", "task-assignment-preview", dict(selection, courses=["cloud"]), 409)
        result = self.post("manager", "task-assignment-preview", selection)
        self.assertEqual((result["people"], result["assignments"]), (1, 2))
        data = dict(selection, id="onboarding-assignment", token=result["token"])
        created = self.post("manager", "task-assignment", data)
        self.assertEqual(self.post("manager", "task-assignment-preview", selection)["assignments"], 0)
        self.assertEqual(len(created["tasks"]), 2)

        self.post("manager", "onboarding-pack-archive", dict(id="starter", revision=1, archived=True), 403)
        self.post("admin", "onboarding-pack-archive", dict(id="starter", revision=1, archived=True))
        self.assertEqual(json.loads(self.req(path, "manager")[2])["packs"], [])
        self.post("manager", "task-assignment", dict(data, id="new-archived-pack-attempt"), 409)
        self.assertEqual(self.post("manager", "task-assignment", data), created)
        tasks = [task for task in self.state("student")["tasks"] if task["id"] in created["tasks"]]
        self.assertEqual({task["course"] for task in tasks}, {"cloud", "ai"})
        self.assertTrue(all(task["onboardingPack"] == {"id": "starter", "title": "新人入职"} for task in tasks))
        self.post("admin", "onboarding-pack-archive", dict(id="starter", revision=2, archived=False))
        self.assertEqual(json.loads(self.req(path, "manager")[2])["packs"][0]["revision"], 3)

    def test_onboarding_pack_changes_invalidate_preview_and_hide_unavailable_courses(self):
        from contextlib import closing
        from model import database

        for person in ("admin", "manager"):
            self.login(person)
        pack = dict(id="starter", title="新人入职", days=7, courses=["cloud", "ai"], revision=0)
        self.post("admin", "onboarding-pack", pack)
        selection = dict(pack="starter", packRevision=1, courses=pack["courses"], people=["student"], due=today())
        preview = self.post("admin", "task-assignment-preview", selection)
        self.post("admin", "onboarding-pack", dict(pack, revision=1, days=21))
        self.post("admin", "onboarding-pack", dict(pack, revision=1), 409)
        self.post("admin", "task-assignment", dict(selection, id="stale-pack", token=preview["token"]), 409)

        with closing(database()) as db, db:
            row = db.execute("SELECT body FROM courses WHERE id='ai'").fetchone()
            db.execute("UPDATE courses SET body=? WHERE id='ai'",
                       (json.dumps(dict(json.loads(row["body"]), visible="培训中心")),))
        self.assertEqual(json.loads(self.req("/api/onboarding-packs", "manager")[2])["packs"], [])
        self.post("manager", "task-assignment-preview", dict(selection, packRevision=2), 409)
        with closing(database()) as db, db:
            db.execute("UPDATE courses SET deleted_at=? WHERE id='ai'", (today(),))
        stored, = json.loads(self.req("/api/onboarding-packs", "admin")[2])["packs"]
        self.assertFalse(stored["usable"])
        missing, = [item for item in stored["courses"] if not item["available"]]
        self.assertEqual(missing["id"], "ai")
        self.post("admin", "task-assignment-preview", dict(selection, packRevision=2), 409)
        self.post("admin", "onboarding-pack", dict(pack, revision=2, courses=["cloud"]))
        restored, = json.loads(self.req("/api/onboarding-packs", "manager")[2])["packs"]
        self.assertTrue(restored["usable"])

    def test_batch_assignment_preview_scope_deduplication_and_replay(self):
        from contextlib import closing
        from model import database

        for person in ("admin", "manager", "student", "engineer"):
            self.login(person)
        state = self.state("admin")
        for account in ("student", "engineer"):
            user = next(row for row in state["accounts"] if row["id"] == account)
            self.post("admin", "account", dict(id=account, revision=user["revision"], jobTitle="顾问"))
            self.login(account)
        with closing(database()) as db, db:
            course = json.loads(db.execute("SELECT body FROM courses WHERE id='ops'").fetchone()[0])
            db.execute("UPDATE courses SET body=? WHERE id='ops'", (json.dumps(dict(course, visible="解决方案部")),))

        status, _, body = self.req("/api/task-assignment-options", "manager")
        self.assertEqual(status, 200)
        options = json.loads(body)
        self.assertNotIn("engineer", [person["id"] for person in options["people"]])
        self.assertIn("顾问", [person["jobTitle"] for person in options["people"]])
        self.assertEqual(self.req("/api/task-assignment-options", "student")[0], 403)
        self.post("student", "task-assignment-preview", {}, 403)
        selection = dict(courses=["ops", "cloud", "cloud"], departments=["解决方案部"], jobs=["顾问"],
                         people=["student", "engineer", "student"], title="顾问入门", due=today(),
                         required=False, late=False)
        self.post("manager", "task-assignment-preview", selection, 409)
        preview = self.post("admin", "task-assignment-preview", selection)
        self.assertEqual((preview["selectedPeople"], preview["people"], preview["assignments"]), (2, 2, 2))
        counts = {item["id"]: (item["assigned"], item["duplicate"], item["unavailable"]) for item in preview["courses"]}
        self.assertEqual(counts, {"cloud": (2, 0, 0), "ops": (0, 1, 1)})
        request = dict(selection, token=preview["token"], id="test-batch")
        self.post("admin", "task-assignment", dict(request, late=True), 409)
        outcome = self.post("admin", "task-assignment", request)
        self.assertEqual(self.post("admin", "task-assignment", request), outcome)
        task_id, = outcome["tasks"]
        student = self.state("student")
        task = next(item for item in student["tasks"] if item["id"] == task_id)
        self.assertEqual((task["course"], task["required"], task["late"]), ("cloud", False, False))
        self.assertEqual(len([notice for notice in student["notices"] if "顾问入门" in notice["body"]]), 1)
        self.post("admin", "task-assignment", dict(request, id="stale-batch"), 409)
        self.assertEqual(self.post("admin", "task-assignment-preview", selection)["assignments"], 0)

    def test_quiz_task_progress_reporting_and_reminders_share_completion_rule(self):
        from contextlib import closing
        from datetime import date, timedelta
        from model import database
        import xml.etree.ElementTree as ET

        for person in ("admin", "student"):
            self.login(person)
        selection = dict(courses=["cloud"], people=["student"], title="课后测验任务", criterion="quiz",
                         required=False, late=False, due=(date.fromisoformat(today()) + timedelta(days=1)).isoformat())
        self.post("admin", "task-assignment-preview", selection, 409)
        quiz = dict(course="cloud", revision=0, passing=80, maxAttempts=3, enabled=True,
                    questions=[dict(type="boolean", prompt="完成课程", options=["正确", "错误"], answers=[0])])
        self.post("admin", "quiz", quiz)
        preview = self.post("admin", "task-assignment-preview", selection)
        key, = self.post("admin", "task-assignment", dict(selection, token=preview["token"], id="quiz-batch"))["tasks"]
        self.post("admin", "quiz", dict(quiz, revision=1, enabled=False), 409)
        route = "/api/task-detail?task=" + key
        with closing(database()) as db, db:
            course = json.loads(db.execute("SELECT body FROM courses WHERE id='cloud'").fetchone()[0])
            for chapter in course["chapters"]:
                db.execute("INSERT INTO records VALUES(?,?,?,?)",
                           ("student", "cloud", chapter["id"], json.dumps(dict(done=True, completedAt=today()))))
        detail = lambda: json.loads(self.req(route, "admin")[2])
        self.assertEqual((detail()["people"][0]["state"], detail()["people"][0]["percent"]), ("started", 100))
        self.post("student", "take-quiz", dict(course="cloud", revision=1, attempt="failed-quiz", answers=[[1]]))
        self.assertEqual(detail()["people"][0]["state"], "started")
        self.post("admin", "remind", dict(id=key))
        self.post("student", "take-quiz", dict(course="cloud", revision=1, attempt="passed-quiz", answers=[[0]]))
        self.assertEqual(detail()["people"][0]["state"], "done")
        self.assertEqual(next(t for t in self.state("student")["tasks"] if t["id"] == key)["completedPeople"], ["me"])

        for path, expected in (("/api/report.xlsx?course=cloud", ["0", "0", "—"]),
                               ("/api/report.xlsx?task=" + key, ["1", "1", "100%"])):
            status, _, body = self.req(path, "admin")
            self.assertEqual(status, 200)
            with ZipFile(io.BytesIO(body)) as workbook:
                sheet = ET.fromstring(workbook.read("xl/worksheets/sheet1.xml"))
            rows = [[next(cell.itertext()) for cell in row] for row in sheet.findall(".//{*}row")]
            self.assertEqual(next(row for row in rows[1:] if row[0] == "解决方案部")[1:4], expected)

        with closing(database()) as db, db:
            db.execute("UPDATE quiz_attempts SET created=? WHERE id='passed-quiz'",
                       ((date.fromisoformat(selection["due"]) + timedelta(days=1)).isoformat(),))
        self.assertEqual(detail()["people"][0]["state"], "started")

    def test_task_roster_and_export_respect_permissions(self):
        from contextlib import closing
        from model import database
        from datetime import date, timedelta
        import xml.etree.ElementTree as ET

        for account in ("admin", "manager", "student", "engineer"):
            self.login(account)
        task = "roster-fixture"
        due = (date.fromisoformat(today()) + timedelta(days=4)).isoformat()
        self.post("admin", "task", dict(id=task, title="新人基础培训", course="cloud", due=due,
                                        people=["student", "engineer"], late=True))
        with closing(database()) as db, db:
            course = json.loads(db.execute("SELECT body FROM courses WHERE id='cloud'").fetchone()[0])
            db.execute("UPDATE users SET phone='13800001234' WHERE id='engineer'")
            for ch in course["chapters"]:
                db.execute("INSERT OR REPLACE INTO records VALUES(?,?,?,?)",
                           ("student", "cloud", ch["id"], json.dumps({"done": True, "completedAt": today()})))
            db.execute("INSERT OR REPLACE INTO records VALUES(?,?,?,?)",
                       ("engineer", "cloud", "v", json.dumps({"ranges": [[0, 6]], "seconds": 6, "done": False})))
        route = "/api/task-detail?task=" + task
        export = "/api/task-pending.xlsx?task=" + task
        for unauthorized in ("student", "manager"):
            self.assertEqual(self.req(route, unauthorized)[0], 403)
            self.assertEqual(self.req(export, unauthorized)[0], 403)
        status, _, body = self.req(route,"admin")
        self.assertEqual(status,200)
        detail = json.loads(body)
        self.assertEqual(detail["title"],"新人基础培训")
        self.assertEqual({p["id"]:p["state"] for p in detail["people"]}, {"student":"done","engineer":"started"})
        self.assertTrue(all("phone" not in p for p in detail["people"]))
        status, _, body = self.req(export,"admin")
        self.assertEqual(status,200)
        with ZipFile(io.BytesIO(body)) as file:
            sheet = ET.fromstring(file.read("xl/worksheets/sheet1.xml"))
            rows = [[next(cell.itertext()) for cell in row] for row in sheet.findall(".//{*}row")]
        self.assertEqual(rows[0],["姓名","手机号","部门","学习状态","学习进度"])
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[1][:4],["程远","13800001234","研发中心","进行中"])
        logs=json.loads(self.req("/api/audit","admin")[2])
        self.assertTrue(any(row["action"]=="导出任务未完成名单" for row in logs))

    def test_task_end_freezes_results_and_cancels_reminders(self):
        from contextlib import closing
        from datetime import date, timedelta
        from model import database

        self.login("admin")
        self.login("student")
        task = "ending-fixture"
        now = date.fromisoformat(today())
        due = (now+timedelta(days=4)).isoformat()
        self.post("admin", "task", dict(id=task, course="cloud", due=due, people=["student"], late=True))
        path = "/api/task-detail?task=" + task
        op = {"id":task, "revision":1, "operation":"reschedule", "due":(now-timedelta(days=1)).isoformat()}
        self.post("admin", "task-change", op, 400)
        later = (now+timedelta(days=6)).isoformat()
        self.post("admin", "task-change", dict(op, due=later))
        self.post("admin", "task-change", dict(op, due=due), 409)
        self.assertEqual(json.loads(self.req(path,"admin")[2])["due"], later)

        with closing(database()) as db, db:
            db.execute("""INSERT INTO wechat_outbox(id,person,binding,kind,task,due,title,created,touched)
                          VALUES(?,?,?,?,?,?,?,?,?)""", ("fixture-id","student","fixture-binding","due",
                                                        task,later,"fixture",time.time(),time.time()))
        end={"id":task, "revision":2, "operation":"end"}
        self.post("admin", "task-change", end, 400)
        self.post("admin", "task-change", dict(end, confirm=True))
        self.post("admin", "remind", {"id":task}, 409)
        self.post("admin", "task-change", dict(end, revision=3, confirm=True), 409)
        with closing(database()) as db, db:
            self.assertEqual(db.execute("SELECT state FROM wechat_outbox WHERE id='fixture-id'").fetchone()[0],"cancelled")
            course = json.loads(db.execute("SELECT body FROM courses WHERE id='cloud'").fetchone()[0])
            for ch in course["chapters"]:
                db.execute("INSERT OR REPLACE INTO records VALUES(?,?,?,?)",
                           ("student","cloud",ch["id"],json.dumps({"done":True,"completedAt":today()})))
        detail=json.loads(self.req(path,"admin")[2])
        self.assertEqual(detail["state"],"ended")
        self.assertEqual(detail["people"][0]["state"],"new")
        learner=next(row for row in self.state("student")["tasks"] if row["id"]==task)
        self.assertEqual(learner["completedPeople"],[])
        self.assertEqual(learner["myTaskProgress"],0)
        self.assertNotIn("results",learner)
        self.assertTrue(self.state("student")["records"]["me:cloud:v"]["done"])
        import xml.etree.ElementTree as ET
        query=urllib.parse.urlencode({"tab":"部门汇总","task":task})
        status, _, body=self.req("/api/report.xlsx?"+query,"admin")
        self.assertEqual(status,200)
        with ZipFile(io.BytesIO(body)) as book:
            sheet=ET.fromstring(book.read("xl/worksheets/sheet1.xml"))
            rows=[[next(cell.itertext()) for cell in row] for row in sheet.findall(".//{*}row")]
        student_department=next(row for row in rows if row[0]=="解决方案部")
        self.assertEqual(student_department[1:],["1","0","0%","0"])

    def test_task_withdrawal_removes_learner_assignment_without_deleting_history(self):
        self.login("admin")
        self.login("student")
        task = "withdrawal-fixture"
        self.post("admin", "task", dict(id=task, course="cloud", due=today(), people=["student"]))
        self.assertTrue(any(t["id"]==task for t in self.state("student")["tasks"]))
        change = {"id":task,"operation":"withdraw","revision":1,"confirm":True}
        self.post("student", "task-change", change, 403)
        self.post("admin", "task-change", change)
        self.assertFalse(any(t["id"]==task for t in self.state("student")["tasks"]))
        detail = json.loads(self.req("/api/task-detail?task="+task,"admin")[2])
        self.assertEqual(detail["state"],"withdrawn")
        self.assertEqual(detail["people"][0]["state"],"new")
        notices = self.state("student")["notices"]
        self.assertTrue(any(n["title"]=="撤回学习任务" for n in notices))

    def test_first_login_and_personal_password_change(self):
        self.login("admin")
        key = "new-student"
        self.creds[key] = "Start!example"
        self.post("admin","account",dict(id=key, name="首次登录", dept="解决方案部", password=self.creds[key]))
        self.assertEqual(self.login(key, change=False), "/change-password")
        self.assertEqual(self.req("/api/state",key)[0],403)
        self.assertEqual(self.req("/",key)[1]["Location"],"/change-password")
        self.assertIn("设置新密码", self.req("/change-password",key)[2].decode())
        self.post(key,"profile",dict(phone="", employeeNo="", revision=0),403)

        def change(current,new,confirm):
            data = urllib.parse.urlencode(dict(current=current,password=new,confirmation=confirm)).encode()
            return self.req("/change-password",key,"POST",raw=data,mime="application/x-www-form-urlencoded")[0]

        old = self.creds[key]
        new = "Secure!newpw"
        for params in [("incorrect",new,new),(old,"weak","weak"),(old,new,"wrong"),(old,old,old)]:
            self.assertEqual(change(*params),400)
        self.assertEqual(change(old,new,new),303)
        self.assertEqual(self.req("/api/state",key)[0],401)
        self.creds[key] = new
        self.assertEqual(self.login(key),"/")
        other = self.cookies[key]
        self.login(key)
        self.assertEqual(change(new,"Again!changed","Again!changed"),303)
        self.assertEqual(self.req("/api/state",key)[0],401)
        self.cookies[key] = other
        self.assertEqual(self.req("/api/state",key)[0],401)
        self.creds[key] = "Again!changed"
        self.assertEqual(self.login(key),"/")
        current = next(item for item in self.state("admin")["accounts"] if item["id"]==key)
        self.post("admin","account-password",dict(id=key,revision=current["revision"],password=old))
        self.creds[key] = old
        self.assertEqual(self.login(key,change=False),"/change-password")
        self.assertEqual(self.req("/api/state",key)[0],403)

    def test_progress_requires_elapsed_time_and_handles_replays(self):
        self.login("student")
        ref = dict(course="cloud",chapter="v",version=1)
        data = dict(**ref,record=dict(seconds=1, ranges=[[0,30]], done=True))
        self.post("student","progress",data,409)
        self.post("student","study-start",ref)
        self.post("student","progress",data,409)
        self.post("student","progress",dict(**ref,record=dict(seconds=10000)),409)
        self.assertNotIn("me:cloud:v", self.state("student")["records"])
        self.begin_study("student",ref,15)
        data["record"]["seconds"] = 15
        for _ in range(2):
            mark = self.post("student","progress",data)["record"]
            self.assertTrue(mark["done"])
            self.assertEqual(mark["seconds"],15)
        slides = dict(ref, chapter="p")
        self.post("student","progress",dict(**slides,record=dict(times=[0.1],seconds=0.1)),409)
        self.post("student","study-start",slides)
        self.post("student","progress",data,409)
        self.post("student","progress",dict(**slides,record=dict(times=[100],seconds=1)),409)

    def test_report_scope_dates_and_export_log(self):
        from contextlib import closing
        from datetime import datetime
        from model import database
        import xml.etree.ElementTree as ET
        for account in ("admin","author","student"):
            self.login(account)
        def export(person, start, end):
            query = urllib.parse.urlencode({"tab":"人员明细","from":start,"to":end,"dept":"","task":"","course":""})
            status, _, body = self.req("/api/report.xlsx?"+query, person)
            if status != 200:
                return status, []
            with ZipFile(io.BytesIO(body)) as book:
                sheet = ET.fromstring(book.read("xl/worksheets/sheet1.xml"))
                return status, [[next(c.itertext()) for c in r] for r in sheet.findall(".//{*}row")][1:]
        self.assertEqual(export("student","","")[0],403)
        self.assertEqual(export("admin","2026-12-10","2026-12-01")[0],400)
        policy = next(item for item in self.state("admin")["rolePolicies"] if item["role"]=="部门管理员")
        self.post("admin","role-policy",dict(policy, scope="own",permissions=["report.view"]))
        with closing(database()) as db, db:
            stamp = datetime.fromisoformat("2026-11-30T16:01:00+00:00").timestamp()
            for name, course in [("author","cloud"),("student","cloud"),("author","ops")]:
                db.execute("INSERT INTO records VALUES(?,?,?,?)",(name,course,"v",json.dumps(
                    dict(seconds=60,ranges=[[0,10]],updated=stamp,done=False))))
        self.assertEqual(self.state("author")["reportPeople"],["me"])
        status, rows = export("author","2026-12-01","2026-12-01")
        self.assertEqual(status,200)
        self.assertEqual([row[:3] for row in rows],[["周明","研发中心","云原生架构与实践"]])
        self.assertEqual(export("author","2026-11-01","2026-11-30"),(200,[]))
        events = json.loads(self.req("/api/audit","admin")[2])
        self.assertEqual(sum(e["action"]=="导出学习报表" for e in events),2)

    def test_personal_profile_is_private_persistent_and_versioned(self):
        import base64
        for person in ("student", "author"):
            self.login(person)
        def profile(person):
            status, _, body = self.req("/api/state", person)
            self.assertEqual(status, 200)
            return json.loads(body)["user"]["profile"]
        first = profile("student")
        image = (ROOT/"dist/assets/team.jpg").read_bytes()
        edit = dict(revision=first["revision"], phone="13800138000", employeeNo="ZX-010",
                    avatar=base64.b64encode(image).decode())
        saved = self.post("student", "profile", edit)
        self.login("student")
        self.assertEqual(profile("student"), saved)
        self.assertEqual(saved["phone"], edit["phone"])
        self.assertTrue(saved["hasAvatar"])
        self.assertEqual(self.req("/api/profile-avatar", "student")[2], image)
        self.assertEqual(self.req("/api/profile-avatar", "author")[0], 404)
        self.assertNotIn(edit["phone"].encode(), self.req("/api/state", "author")[2])
        self.post("student", "profile", edit, 409)
        self.post("author", "profile", dict(edit, revision=profile("author")["revision"], employeeNo="zx-010"), 409)
        edit.update(revision=saved["revision"], avatar=None)
        self.post("student", "profile", dict(edit, id="author"), 400)
        self.post("student", "profile", dict(edit, phone="123"), 400)
        self.post("student", "profile", dict(edit, phone="+8613800138000"), 400)
        self.post("student", "profile", dict(edit, avatar="not_an_image"), 400)
        reset = self.post("student", "profile", dict(edit, phone="", employeeNo=""))
        self.assertFalse(reset["hasAvatar"])
        self.assertEqual(self.req("/api/profile-avatar", "student")[0], 404)

    def test_audit_pagination_reaches_beyond_the_previous_limit(self):
        from contextlib import closing
        from unittest.mock import patch
        from model import database

        with tempfile.TemporaryDirectory() as folder, patch.object(server, "CONFIG", Path(folder)):
            path = Path(folder) / "academy.sqlite3"
            self.creds = {key: pw for key, _, _, pw in initialize(path)}
            for person in ("admin", "trainer"):
                self.login(person)
            status, _, body = self.req("/api/audit?page=1", "admin")
            self.assertEqual((status, json.loads(body)["total"]), (200, 2))

            with closing(database(path)) as db, db:
                db.executemany("INSERT INTO events (actor,action,object,created) VALUES (?,?,?,?)",
                               (("admin","测试分页",str(n),"2026-12-02T00:00:00Z") for n in range(323)))

            def get_page(number):
                status, _, body = self.req(f"/api/audit?page={number}", "admin")
                self.assertEqual(status, 200)
                return json.loads(body)

            first, second, last = get_page(1), get_page(2), get_page(99)
            self.assertEqual((first["page"],first["pageSize"],first["total"]),(1,20,325))
            self.assertEqual([int(row["object"]) for row in first["items"]], list(range(322,302,-1)))
            self.assertEqual([int(row["object"]) for row in second["items"]], list(range(302,282,-1)))
            self.assertEqual((last["page"],[row["object"] for row in last["items"][:3]]),(17,["2","1","0"]))
            self.assertEqual(len(last["items"]),5)
            self.assertEqual(len(json.loads(self.req("/api/audit","admin")[2])),300)
            self.assertEqual(self.req("/api/audit?page=0","admin")[0],400)
            self.assertEqual(self.req("/api/audit?page=1","trainer")[0],403)

    def test_course_trash_purge_and_automatic_retention(self):
        import datetime as dt
        from contextlib import closing
        from unittest.mock import patch

        from course_admin import purge_expired_courses
        from model import database

        for user in ("admin", "trainer", "student"):
            self.login(user)
        manual, expired, recent = "manual-trash", "expired-trash", "recent-trash"
        for key in (manual, expired, recent):
            course = dict(id=key, title=key, intro="回收站清理测试", author="讲师",
                          dept="研发中心", category="通用能力", visible="全公司",
                          chapters=[dict(id="lesson", kind="slides", title="课件", slides=[["开始"]])])
            self.post("admin", "course", dict(course=course, publish=True))

        def operate(user, operation, item, code=200, **options):
            payload = dict(operation=operation, items=[dict(id=item["id"], revision=item["revision"])], **options)
            return self.post(user, "course-organize", payload, code)

        active = {row["id"]: row for row in self.state("admin")["courses"]}
        operate("admin", "purge", active[manual], 409, confirm=True)
        self.post("student", "note", dict(course=manual, chapter="lesson", value="测试笔记"))
        self.post("student", "fav", dict(course=manual, value=True))
        self.begin_study("student",dict(course=manual,chapter="lesson",version=active[manual]["version"]),3)
        self.post("student", "progress", dict(course=manual, chapter="lesson", version=active[manual]["version"],
                                            record=dict(page=0, times=[3], seconds=3)))
        self.post("admin", "task", dict(id="purge-course-task", course=manual, people=["student"], due=today(), late=True))
        for key in (manual, expired, recent):
            operate("admin", "delete", active[key])
        trash = {row["id"]: row for row in self.state("admin")["deletedCourses"]}
        operate("trainer", "purge", trash[manual], 403, confirm=True)
        operate("admin", "purge", trash[manual], 400)
        operate("admin", "purge", trash[manual], confirm=True)
        operate("admin", "restore", trash[manual], 404)

        now = dt.datetime.now(dt.timezone.utc)
        with closing(database(server.CONFIG/"academy.sqlite3")) as db:
            self.assertIsNone(db.execute("SELECT 1 FROM records WHERE course=?", (manual,)).fetchone())
            self.assertIsNone(db.execute("SELECT 1 FROM personal WHERE key IN (?,?)", (manual, manual+":lesson")).fetchone())
            self.assertIsNone(db.execute("SELECT 1 FROM lesson_notes WHERE course=?", (manual,)).fetchone())
            self.assertIsNone(db.execute("SELECT 1 FROM tasks WHERE id='purge-course-task'").fetchone())
            with db:
                db.execute("UPDATE courses SET deleted_at=? WHERE id=?", ((now-dt.timedelta(days=8)).isoformat(), expired))
            self.assertEqual(purge_expired_courses(db, now), 0)
            with patch.object(server, "MEDIA_WORKER", True):
                settings = self.state("admin")["siteSettings"]
                self.post("trainer", "course-trash-settings", dict(days=7, revision=settings["revision"]), 403)
                self.post("admin", "course-trash-settings", dict(days=8, revision=settings["revision"]), 400)
                self.post("admin", "course-trash-settings", dict(days=7, revision=settings["revision"]))
                self.assertGreaterEqual(purge_expired_courses(db, now), 1)
                self.assertIsNone(db.execute("SELECT 1 FROM courses WHERE id=?", (expired,)).fetchone())
                self.assertIsNotNone(db.execute("SELECT 1 FROM courses WHERE id=?", (recent,)).fetchone())
                self.assertEqual(purge_expired_courses(db, now), 0)
                self.post("admin", "course-trash-settings", dict(days=0, revision=settings["revision"]+1))

    def test_course_management_accepts_one_course_and_preserves_records(self):
        for person in ("admin", "student", "manager"):
            self.login(person)

        def from_state(person, collection, course_id):
            return next((c for c in self.state(person).get(collection, []) if c["id"] == course_id), None)

        def operate(operation, courses, code=200, actor="admin"):
            entries = [dict(id=c["id"], revision=c["revision"]) for c in courses]
            return self.post(actor, "course-organize", dict(operation=operation, items=entries), code)

        template = dict(intro="管理操作测试", author="讲师", category="通用能力",
                        dept="研发中心", visible="全公司", dwell=2,
                        chapters=[dict(id="p", kind="slides", title="课件", slides=[["开始"]])])
        first, second = "organize-alpha", "organize-beta"
        for course_id in (first, second):
            self.post("admin", "course", dict(course=dict(template, id=course_id, title=course_id), publish=True))
        a, b = [from_state("admin", "courses", course_id) for course_id in (first, second)]
        record = dict(course=first, chapter="p", version=a["version"], record=dict(page=0, times=[3], seconds=3))
        self.begin_study("student",record,3)
        self.assertTrue(self.post("student", "progress", record)["record"]["done"])
        self.post("student", "note", dict(course=first, chapter="p", value="课件笔记"))
        self.post("admin", "task", dict(id="organize-task", course=first, people=["student"], due=today(), late=True))
        self.post("admin", "unpublish", dict(id=second, revision=b["revision"]))
        b = from_state("admin", "courses", second)

        operate("pin", [a], 403, "student")
        operate("delete", [a], 403, "manager")
        operate("delete", [a, b], 400)
        self.assertIsNone(from_state("admin", "deletedCourses", first))
        self.assertIsNone(from_state("admin", "deletedCourses", second))
        operate("pin", [a])
        pinned = from_state("admin", "courses", first)
        self.assertTrue(pinned["managementPinned"])
        self.assertFalse(pinned["featured"])
        self.assertEqual(pinned["version"], a["version"])
        self.assertNotIn("managementPinned", from_state("student", "courses", first))
        self.assertTrue(from_state("student", "courses", first)["recommendationPinned"])
        operate("delete", [a], 409)
        self.assertIsNotNone(from_state("student", "courses", first))
        self.assertIsNone(from_state("admin", "deletedCourses", first))

        operate("delete", [pinned])
        operate("delete", [b])
        trashed = [from_state("admin", "deletedCourses", course_id) for course_id in (first, second)]
        self.assertEqual([c["status"] for c in trashed], ["已发布", "已下架"])
        self.assertNotIn("deletedCourses", self.state("student"))
        self.assertIsNone(from_state("manager", "deletedCourses", first))
        hidden = self.state("student")
        self.assertNotIn(first, {c["id"] for c in hidden["courses"]})
        self.assertNotIn("organize-task", {t["id"] for t in hidden["tasks"]})
        self.assertNotIn("me:organize-alpha:p", hidden["records"])
        self.post("student", "progress", record, 404)
        self.post("admin", "course", dict(course=pinned, publish=True), 409)

        for item in trashed:
            operate("restore", [item])
        restored = from_state("admin", "courses", first)
        self.assertTrue(restored["managementPinned"])
        self.assertEqual(restored["version"], a["version"])
        self.assertEqual(from_state("admin", "courses", second)["status"], "已下架")
        self.assertIsNone(from_state("admin", "deletedCourses", first))
        visible = self.state("student")
        self.assertTrue(visible["records"]["me:organize-alpha:p"]["done"])
        self.assertEqual([note["value"] for note in visible["notes"]["organize-alpha:p"]], ["课件笔记"])
        self.assertIn("organize-task", {t["id"] for t in visible["tasks"]})
        operate("unpin", [restored])
        self.assertFalse(from_state("admin", "courses", first)["managementPinned"])
        self.assertFalse(from_state("student", "courses", first)["recommendationPinned"])

    def test_featured_updates_preserve_revision_and_visibility(self):
        for key in ("admin","student","engineer","manager"):
            self.login(key)
        data = dict(id="featured-internal",title="首页精选验证",intro="仅本部门可见",author="讲师",
                    category="通用能力", dept="研发中心", visible="研发中心",
                    chapters=[dict(id="p",kind="slides",title="课件",slides=[["开始"]])])
        self.post("admin","course",dict(course=data,publish=True))
        course=next(c for c in self.state("admin")["courses"] if c["id"]==data["id"])
        update=dict(id=course["id"],revision=course["revision"],featured=True)
        self.post("student","feature-course",update,403)
        self.post("manager","feature-course",update,403)
        self.post("admin","feature-course",dict(update,featured="true"),400)
        self.post("admin","feature-course",update)
        self.post("admin","feature-course",update,409)
        visible_course=next(c for c in self.state("engineer")["courses"] if c["id"]==course["id"])
        self.assertTrue(visible_course["featured"])
        self.assertEqual(visible_course["version"],course["version"])
        self.assertNotIn(course["id"],[c["id"] for c in self.state("student")["courses"]])
        self.post("admin","feature-course",dict(update,revision=visible_course["revision"],featured=False))
        self.assertEqual(initialize(server.CONFIG/"academy.sqlite3"),[])
        visible_course=next(c for c in self.state("engineer")["courses"] if c["id"]==course["id"])
        self.assertFalse(visible_course["featured"])

    def test_password_shortcut_changes_only_credentials(self):
        for key in ("admin", "student"):
            self.login(key)
        account = next(r for r in self.state("admin")["accounts"] if r["id"]=="student")
        password = "Reset!ab"
        update = dict(id="student", revision=account["revision"], password=password)
        self.post("student","account-password",update,403)
        for weak in ("", "Short!a", "lowercase!", "UPPERCASE!", "LettersOnly", "Letters  "):
            with self.subTest(weak=weak):
                self.post("admin","account-password",dict(update,password=weak),400)
        self.post("admin","account-password",dict(update,name="不应修改",dept="研发中心",role="超级管理员"))
        self.post("admin","account-password",update,409)
        self.assertEqual(self.req("/api/state","student")[0],401)
        current = next(r for r in self.state("admin")["accounts"] if r["id"]=="student")
        self.assertEqual(current,dict(account,revision=account["revision"]+1))
        previous = self.creds["student"]
        try:
            data = urllib.parse.urlencode(dict(username="student",password=previous)).encode()
            self.assertEqual(self.req("/login",method="POST",raw=data)[0],401)
            self.creds["student"]=password
            self.login("student", change=False)
        finally:
            self.creds["student"]=previous
            self.post("admin","account-password",dict(update,revision=current["revision"],password=previous))

    def test_custom_login_logo_upload_keep_and_restore(self):
        import base64
        self.login("admin")
        self.login("student")
        original = self.state("admin")["loginCopy"]
        payload = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO9ZWqkAAAAASUVORK5CYII="
        logo = dict(original,logoAction="upload",logoMime="image/png",logoData=payload)
        self.post("student","login-copy",logo,403)
        self.post("admin","login-copy",dict(logo,logoMime="image/svg+xml"),400)
        self.post("admin","login-copy",dict(logo,logoData="broken"),400)
        self.assertEqual(self.req("/login-logo")[0],404)
        self.post("admin","login-copy",logo)
        current = self.state("admin")["loginCopy"]
        self.assertTrue(current["hasLogo"])
        self.assertEqual(self.state("student")["brandLogo"], current["revision"])
        self.assertEqual(self.state("admin")["brandLogo"], current["revision"])
        self.assertNotIn("logoData",current)
        page=self.req("/login")[2].decode()
        self.assertIn(f'/login-logo?v={current["revision"]}',page)
        status,headers,content=self.req("/login-logo")
        self.assertEqual((status,headers["Content-Type"],content),(200,"image/png",base64.b64decode(payload)))
        self.post("admin","login-copy",dict(current,message="共学共进。"))
        self.assertEqual(self.req("/login-logo")[2],content)
        current=self.state("admin")["loginCopy"]
        self.post("admin","login-copy",dict(current,logoAction="reset"))
        self.assertFalse(self.state("admin")["loginCopy"]["hasLogo"])
        self.assertEqual(self.state("student")["brandLogo"], 0)
        self.assertEqual(self.req("/login-logo")[0],404)
        self.assertIn("语景橙 Orange English",self.req("/login")[2].decode())
        latest = self.state("admin")["loginCopy"]
        picture = dict(latest, panelAction="upload", panelMime="image/png", panelData=payload,
                       backdropAction="upload", backdropMime="image/png", backdropData=payload)
        self.post("admin", "login-copy", picture)
        shown = self.state("admin")["loginCopy"]
        self.assertTrue(shown["hasPanel"] and shown["hasBackdrop"])
        page = self.req("/login")[2].decode()
        self.assertIn(f'/login-panel.jpg?v={shown["revision"]}', page)
        self.assertIn(f'/login-bg.jpg?v={shown["revision"]}', page)
        png = base64.b64decode(payload)
        self.assertEqual(self.req("/login-panel.jpg")[2], png)
        self.assertEqual(self.req("/login-bg.jpg")[2], png)
        self.post("admin", "login-copy", dict(shown, panelAction="reset", backdropAction="reset"))
        cleared = self.state("admin")["loginCopy"]
        self.assertFalse(cleared["hasPanel"] or cleared["hasBackdrop"])
        self.assertNotEqual(self.req("/login-panel.jpg")[2][:8], b"\x89PNG\r\n\x1a\n")
        self.post("admin","login-copy",dict(original,revision=cleared["revision"]))

    def test_login_copy_defaults_permissions_and_rendering(self):
        self.login("admin")
        self.login("student")
        defaults = self.state("admin")["loginCopy"]
        self.assertEqual(defaults, dict(siteTitle="知序学堂", formTitle="登录知序学堂",
                                        message="欢迎回来，开始今天的学习。", revision=defaults["revision"],
                                        hasLogo=False, hasPanel=False, hasBackdrop=False))
        self.assertNotIn("loginCopy", self.state("student"))
        code, _, page = self.req("/login")
        self.assertEqual(code, 200)
        page_text = page.decode()
        for value in ("知序学堂", "登录知序学堂", "欢迎回来，开始今天的学习。"):
            self.assertIn(value, page_text)
        self.assertNotIn("账号登录", page_text)
        self.assertNotIn("<h1>", page_text)
        proposal = dict(defaults, siteTitle="知序学堂 & 语景橙", formTitle="欢迎来到知序学堂",
                        message="每天进步 < 一点点")
        self.post("student", "login-copy", proposal, 403)
        self.post(None, "login-copy", proposal, 401)
        self.post("admin", "login-copy", dict(proposal, message="  "), 400)
        self.post("admin", "login-copy", dict(proposal, formTitle="新" * 41), 400)
        self.post("admin", "login-copy", dict(proposal, formTitle="   "))
        blank = self.state("admin")["loginCopy"]
        self.assertEqual(blank["formTitle"], "")
        self.assertNotIn("<h2>", self.req("/login")[2].decode())
        self.post("admin", "login-copy", dict(blank, formTitle=proposal["formTitle"]))
        saved = self.state("admin")["loginCopy"]
        self.assertEqual(saved, dict(proposal, revision=defaults["revision"]+2))
        self.post("admin", "login-copy", proposal, 409)
        code, _, page = self.req("/login")
        self.assertEqual(code, 200)
        page_text = page.decode()
        for expected in ("<title>知序学堂 &amp; 语景橙</title>", "<h2>欢迎来到知序学堂</h2>", "每天进步 &lt; 一点点"):
            self.assertIn(expected, page_text)
        self.assertNotIn("<h1>", page_text)
        code, _, page = self.req("/login", method="POST", raw=b"username=unknown&password=wrong",
                                  mime="application/x-www-form-urlencoded")
        self.assertEqual(code, 401)
        self.assertIn("每天进步 &lt; 一点点", page.decode())
        self.assertIn("账号或密码有误。", page.decode())

    def test_review_assign_complete_and_revisions(self):
        self.login("admin")
        for p in ("author","trainer","student"):self.login(p)
        policy = next(item for item in self.state("admin")["rolePolicies"] if item["role"]=="部门管理员")
        self.post("admin", "role-policy", dict(policy, permissions=["course.edit", "report.view"]))
        try:
            self._review_assign_complete_and_revisions()
        finally:
            current = next(item for item in self.state("admin")["rolePolicies"] if item["role"]=="部门管理员")
            self.post("admin", "role-policy", dict(current, scope=policy["scope"], permissions=policy["permissions"]))

    def _review_assign_complete_and_revisions(self):
        c=copy.deepcopy(next(c for c in self.state("author")["courses"] if c["id"]=="cloud"))
        c.update(id="test-course",title="试点协作流程",intro="按页完成阅读",visible="解决方案部",dept="研发中心",chapters=[dict(id="slide",kind="slides",title="练习",slides=[["第一页","阅读"],["第二页","复盘"]])],dwell=2)
        c.pop("revision");self.post("author","course",dict(course=c,publish=True))
        self.assertNotIn(c["id"],[x["id"] for x in self.state("student")["courses"]])
        c=next(x for x in self.state("trainer")["courses"] if x["id"]==c["id"]);self.assertEqual(c["status"],"待审核")
        pending_args = dict(id=c["id"], revision=c["revision"])
        self.post("trainer", "unpublish", pending_args, 409)
        self.post("trainer", "republish", pending_args, 409)
        self.post("author", "course-review-publish", pending_args, 403)
        self.post("trainer", "course-review-publish", dict(pending_args, revision=c["revision"]-1), 409)
        self.assertEqual(self.post("trainer", "course-review-publish", pending_args)["status"], "已发布")
        self.post("trainer", "course-review-publish", pending_args, 409)
        live=next(x for x in self.state("student")["courses"] if x["id"]==c["id"])
        self.post("trainer", "course-review-publish", dict(id=c["id"], revision=live["revision"]), 409)
        task=dict(id="test-task",course=c["id"],people=["student"],due=today(),late=True)
        for _ in range(2):self.post("trainer","task",task)
        self.assertEqual(sum(x["id"]==task["id"] for x in self.state("student")["tasks"]),1)
        self.assertEqual(self.post("trainer","remind",dict(id=task["id"]))["count"],1)
        reading=dict(course=c["id"],chapter="slide",version=live["version"],record=dict(page=1,times=[0,3],done=True,seconds=3))
        self.begin_study("student",reading,6)
        self.assertFalse(self.post("student","progress",reading)["record"]["done"])
        reading["record"].update(page=0,times=[3,0],seconds=6)
        completed=self.post("student","progress",reading)["record"];self.assertTrue(completed["done"])
        self.post("student","progress",reading)
        self.assertEqual(self.post("trainer","remind",dict(id=task["id"]))["count"],0)
        self.assertEqual(self.state("trainer")["records"]["student:test-course:slide"]["seconds"],6)
        note_saved = self.post("student","note",dict(course=c["id"],chapter="slide",value="我的笔记"))
        self.assertIn("savedAt", note_saved)
        self.assertNotIn("test-course:slide",self.state("trainer")["notes"])
        self.post("student","fav",dict(course=c["id"],value=True))
        self.req("/logout","student","POST");self.login("student")
        self.assertIn(c["id"],self.state("student")["fav"])
        self.assertEqual(self.state("student")["notes"]["test-course:slide"], [
            dict(id=note_saved["id"], value="我的笔记", savedAt=note_saved["savedAt"])
        ])
        self.post("trainer", "unpublish", dict(id=c["id"], revision=live["revision"]))
        self.assertFalse(any(x["id"] == c["id"] for x in self.state("student")["courses"]))
        old = next(x for x in self.state("author")["courses"] if x["id"] == c["id"])
        old["title"] = "待审修订"
        self.post("author", "course", dict(course=old, publish=True))
        manager_view = self.state("trainer")
        off_shelf = next(x for x in manager_view["courses"] if x["id"] == c["id"])
        self.assertEqual(off_shelf["status"], "已下架")
        self.assertEqual(manager_view["edits"][c["id"]]["status"], "待审核")
        republish_args = dict(id=c["id"], revision=off_shelf["revision"])
        self.post("author", "republish", republish_args, 403)
        self.post("trainer", "republish", dict(id=c["id"], revision=live["revision"]), 409)
        self.post("trainer", "republish", republish_args)
        self.post("trainer", "republish", republish_args, 409)
        student_view = self.state("student")
        restored = next(x for x in student_view["courses"] if x["id"] == c["id"])
        self.assertEqual(restored["status"], "已发布")
        self.assertEqual(restored["version"], live["version"])
        self.assertEqual(restored["title"], "试点协作流程")
        self.assertEqual(restored["chapters"], live["chapters"])
        self.assertTrue(student_view["records"]["me:test-course:slide"]["done"])
        self.assertTrue(any(t["id"] == task["id"] for t in student_view["tasks"]))
        draft = self.state("trainer")["edits"][c["id"]]
        self.assertEqual(draft["title"], "待审修订")
        self.post("trainer","course-review-publish",dict(id=c["id"],revision=draft["revision"]))
        live=next(x for x in self.state("trainer")["courses"] if x["id"]==c["id"]);self.assertEqual(live["title"],"待审修订")
        self.assertIn("student:test-course:slide",self.state("trainer")["records"])
        self.post("trainer","unpublish",dict(id=c["id"],revision=live["revision"]))
        self.assertNotIn(c["id"],[x["id"] for x in self.state("student")["courses"]])

    def test_lesson_notes_append_and_keep_legacy_entries(self):
        from contextlib import closing
        from model import database

        for person in ("student", "admin"):
            self.login(person)
        published = next(c for c in self.state("student")["courses"] if c["id"] == "ops")
        first_chapter, second_chapter = (ch["id"] for ch in published["chapters"][:2])
        key = "ops:" + first_chapter
        saved_at = "2026-01-02T03:04:05+00:00"
        with closing(database(server.CONFIG/"academy.sqlite3")) as db, db:
            db.executemany("INSERT INTO personal VALUES(?,?,?,?)", [
                ("student", "note", key, "旧版笔记"),
                ("student", "note-saved-at", key, saved_at),
            ])
        lesson = dict(course="ops", chapter=first_chapter)
        first = self.post("student", "note", dict(lesson, requestId="note-first", value="第一条笔记"))
        second = self.post("student", "note", dict(lesson, requestId="note-second", value="第二条笔记\n第二行"))
        self.assertEqual(self.post("student", "note", dict(lesson, requestId="note-first", value="第一条笔记")), first)
        self.post("student", "note", dict(lesson, requestId="note-first", value="不同的内容"), 409)
        self.post("student", "note", dict(lesson, value="  "), 400)
        other = self.post("student", "note", dict(lesson, chapter=second_chapter, value="另一节的笔记"))
        notes = self.state("student")["notes"]
        self.assertEqual(notes[key], [
            dict(id=second["id"], value="第二条笔记\n第二行", savedAt=second["savedAt"]),
            dict(id=first["id"], value="第一条笔记", savedAt=first["savedAt"]),
            dict(id="legacy", value="旧版笔记", savedAt=saved_at),
        ])
        self.assertEqual([note["id"] for note in notes["ops:"+second_chapter]], [other["id"]])
        self.assertNotIn(key, self.state("admin")["notes"])

    def test_csv_import_is_atomic_and_preserves_password(self):
        from contextlib import closing
        from model import database, import_users, Problem
        content=Path(self.tmp.name)/"accounts.csv"
        content.write_text("账号,姓名,部门,角色\npilot-import,练习员,试点一部,普通用户\n")
        with closing(database(server.CONFIG/"academy.sqlite3")) as db:
            with db:new,_=import_users(db,content)
            self.assertEqual(len(new),1);self.creds["pilot-import"]=new[0][3]
            with db:new,changed=import_users(db,content)
            self.assertEqual((len(new),changed),(0,0))
            content.write_text("账号,姓名,部门,角色\nrolledback,练习员,试点一部,普通用户\nrolledback,练习员,试点一部,普通用户\n")
            with self.assertRaises(Problem):
                with db:import_users(db,content)
            self.assertFalse(db.execute("SELECT 1 FROM users WHERE id='rolledback'").fetchone())
        self.login("pilot-import")
        s,_,b=self.req("/","pilot-import");self.assertEqual(s,200)
        self.assertIn('id="app"',b.decode())
        self.assertIn("window.academyServer=",self.req("/legacy","pilot-import")[2].decode())
        self.assertIn("试点一部",self.req("/api/state","pilot-import")[2].decode())

    def test_windows_sync(self):
        import secrets
        from unittest.mock import patch
        self.login("admin")
        sid = "S-1-5-21-1-2-3-1001"
        other = "S-1-5-21-1-2-3-1002"
        cfg = dict(syncEnabled=True, bindings={sid:"student", other:"syncnew"})
        path = server.CONFIG/"windows-login.json"
        path.write_text(json.dumps(cfg))
        key = secrets.token_urlsafe(32)
        (server.CONFIG/".secrets").mkdir(exist_ok=True)
        (server.CONFIG/".secrets/windows-sync").write_text(key)
        row = dict(sid=sid, name="同步学员", dept="解决方案部", enabled=True)
        new = dict(row, sid=other, name="新人")
        def sync(rows, offset, code=200, auth=key):
            with patch.object(server,"PUBLIC_ORIGIN","https://test.local"):
                status,_,body = self.req("/integrations/windows/sync",method="POST",
                    data=dict(timestamp=int(time.time())+offset,rows=rows),
                    headers={"HTTP_AUTHORIZATION":"Bearer "+auth})
            self.assertEqual(status,code,body)
            return json.loads(body).get("changed")
        sync([row],0,403,"wrong")
        sync([row],-400,400)
        sync([row,dict(new,sid="unknown")],0,403)
        self.assertEqual(sync([row,new],0),["student"])
        self.assertEqual(sync([dict(row,name="过期")],-10),[])
        cfg.update(syncCreate=True,syncDisable=True)
        path.write_text(json.dumps(cfg))
        self.assertEqual(sync([row,new],10),["syncnew"])
        self.assertEqual(sync([dict(new,enabled=False)],20),["syncnew"])
        self.assertEqual(sync([new],30),[])
        cfg["bindings"][other]="admin"
        path.write_text(json.dumps(cfg))
        self.assertEqual(sync([dict(new,enabled=False)],40),[])
        accounts={a["id"]:a for a in self.state("admin")["accounts"]}
        self.assertEqual(accounts["student"]["name"],"同步学员")
        self.assertEqual(accounts["syncnew"]["status"],"disabled")

    def test_ding_notices(self):
        from contextlib import closing
        from datetime import date,timedelta
        from unittest.mock import patch
        import ding_notices as queue
        import wechat
        from model import database
        self.login("admin")
        self.login("student")
        self.assertEqual(self.req("/api/ding-notices","student")[0],403)
        cfg=dict(enabled=True,corpId="demo-corp",appKey="demo-app",agentId=42,recipients={"student":"staff1"})
        path=server.CONFIG/"dingtalk-notices.json"
        path.write_text(json.dumps(cfg))
        due=(date.fromisoformat(today())+timedelta(days=1)).isoformat()
        args=dict(id="ding-assignment",course="cloud",people=["student"],due=due)
        app=dict(cfg,appSecret="demo-secret")
        with patch.object(queue,"ROOT",server.CONFIG), patch.object(queue.ding,"SSO_MOCK",False), \
             patch.object(queue.ding,"active_config",return_value=app), patch.object(queue.ding,"_http_json") as api:
            self.post("admin","task",args)
            for _ in range(2):
                self.post("admin","remind",{"id":args["id"]})
            with closing(database()) as db,db:
                wechat.schedule_due(db)
                wechat.schedule_due(db)
                self.assertEqual(db.execute("SELECT count(*) FROM ding_outbox").fetchone()[0],3)
            api.side_effect=[{"access_token":"test"},{"task_id":123}]
            self.assertTrue(queue.process_one())
            payload=api.call_args.args[1]
            self.assertEqual(payload["userid_list"],"staff1")
            self.assertFalse(payload["to_all_user"])
            for flag in ("unread","read"):
                with closing(database()) as db,db:
                    db.execute("UPDATE ding_outbox SET next_check=0 WHERE remote='123'")
                api.side_effect=[{"access_token":"test"},{"send_result":{flag+"_user_id_list":["staff1"]}}]
                self.assertTrue(queue.process_one())
                with closing(database()) as db,db:
                    self.assertEqual(db.execute("SELECT state FROM ding_outbox WHERE remote='123'").fetchone()[0],flag)
            api.side_effect=[{"access_token":"test"},TimeoutError()]
            self.assertTrue(queue.process_one())
            cfg["recipients"]["student"]="changed"
            path.write_text(json.dumps(cfg))
            api.reset_mock()
            self.assertTrue(queue.process_one())
            self.assertFalse(queue.process_one())
            api.assert_not_called()
            status,_,body=self.req("/api/ding-notices","admin")
            self.assertEqual(status,200)
            self.assertEqual({item["state"] for item in json.loads(body)["rows"]},{"已读","结果未知","已取消"})
            self.assertNotIn(b"staff1",body)

    def test_windows_login(self):
        from unittest.mock import patch
        import secrets
        import sso_windows
        sid = "S-1-5-21-111-222-333-1001"
        cfg = dict(enabled=True, endpoint="https://files.test/Login.ashx",bindings={sid:"student"})
        settings = server.CONFIG/"windows-login.json"
        settings.write_text(json.dumps(cfg))
        key = secrets.token_urlsafe(32)
        (server.CONFIG/".secrets").mkdir(exist_ok=True)
        (server.CONFIG/".secrets"/"windows-bridge").write_text(key)
        callback = "/auth/windows/callback?code="
        origin = "/auth/windows"
        self.assertEqual(self.req(origin)[0],503)
        def start():
            status,headers,_ = self.req(origin)
            self.assertEqual(status,303)
            self.assertTrue(headers["Location"].startswith(cfg["endpoint"]+"?state="))
            self.assertIn("Secure", headers["Set-Cookie"])
            return headers["Location"].split("state=")[1], headers["Set-Cookie"].split(";")[0]

        def attest(state, status=200, auth=key):
            result,_,body = self.req(origin+"/attest",method="POST",data=dict(sid=sid,state=state),
                                     headers={"HTTP_AUTHORIZATION":"Bearer "+auth})
            self.assertEqual(result,status,body)
            return json.loads(body).get("code")

        with patch.object(server,"PUBLIC_ORIGIN","https://test.local"):
            page = self.req("/login")[2]
            self.assertIn(b"/auth/windows",page)
            self.assertNotIn(key.encode(),page)
            state,cookie = start()
            cfg["bindings"] = {sid+"2":"student"}
            settings.write_text(json.dumps(cfg))
            attest(state,403)
            cfg["bindings"] = {sid:"student"}
            settings.write_text(json.dumps(cfg))
            attest(state,403,"invalid")
            code = attest(state)
            attest(state,401)
            self.assertEqual(self.req(callback+code)[0],401)
            headers = {"HTTP_COOKIE":cookie}
            status,result,_ = self.req(callback+code,headers=headers)
            self.assertEqual(status,303)
            self.cookies["student"]=result["Set-Cookie"].split(";")[0]
            self.assertEqual(json.loads(self.req("/api/state","student")[2])["user"]["id"],"student")
            self.assertEqual(self.req(callback+code,headers=headers)[0],401)
            state,cookie = start()
            code = attest(state)
            with patch.object(sso_windows.time,"time",return_value=time.time()+60):
                self.assertEqual(self.req(callback+code,headers={"HTTP_COOKIE":cookie})[0],401)
            state,cookie = start()
            code = attest(state)
            cfg["bindings"][sid]="admin"
            settings.write_text(json.dumps(cfg))
            self.assertEqual(self.req(callback+code,headers={"HTTP_COOKIE":cookie})[0],401)
            state,cookie = start()
            self.assertEqual(self.req(callback+attest(state),headers={"HTTP_COOKIE":cookie})[0],401)
            cfg["bindings"][sid]="student"
            settings.write_text(json.dumps(cfg))
            state,cookie = start()
            code = attest(state)
            self.login("admin")
            current = next(a for a in self.state("admin")["accounts"] if a["id"]=="student")
            self.post("admin","account",dict(id="student",revision=current["revision"],status="disabled"))
            self.assertEqual(self.req(callback+code,headers={"HTTP_COOKIE":cookie})[0],401)
            settings.write_text("{")
            self.assertNotIn(b"/auth/windows",self.req("/login")[2])
            self.assertEqual(self.req(origin)[0],503)
            self.login("engineer")

    def test_personnel_windows(self):
        import base64
        self.login("admin")
        self.login("student")
        text = ("名称\t全名\t描述\r\nGuest\t\t来宾\r\nADMIN\t\t\r\n"
                "case1\t\t解决方案部\r\ncase2\t小李\t\r\nrepeat\t\t\r\nREPEAT\t\t\r\n")
        def encoded(text, encoding="utf-16"):
            return base64.b64encode(text.encode(encoding)).decode()
        content = encoded(text)
        lookup = dict(action="windows-list", content=content)
        self.post("student","personnel",lookup,403)
        for encoding in ("utf-16","utf-8-sig","gb18030"):
            rows = self.post("admin","personnel",dict(lookup,content=encoded(text,encoding)))["rows"]
            self.assertEqual([bool(r["reason"]) for r in rows],[True,True,False,False,True,True])
            self.assertEqual(rows[2]["dept"],"解决方案部")
            self.assertEqual(rows[2]["name"],"case1")
            self.assertEqual(rows[3]["dept"],"")
        bad = encoded("Name,FullName,Description,Enabled\ncase1,Test,Sales,False")
        self.assertTrue(self.post("admin","personnel",dict(lookup,content=bad))["rows"][0]["reason"])
        self.post("admin","personnel",dict(lookup,content=encoded("名称,全名,描述,密码")),400)
        data = dict(action="preview", content=content, windows={"4":"解决方案部","5":"解决方案部"})
        self.post("admin","personnel",dict(data,windows={"2":"解决方案部"}),409)
        self.post("admin","personnel",dict(data,windows={"4":""}),400)
        self.post("admin","personnel",dict(data,windows={"50":"解决方案部"}),400)
        check = self.post("admin","personnel",data)
        self.assertEqual([r["action"] for r in check["rows"]],["新增","新增"])
        confirm = dict(data,action="apply",token=check["token"])
        self.post("admin","personnel",dict(confirm,windows={"4":"解决方案部"}),409)
        self.post("admin","personnel",confirm)
        self.post("admin","personnel",confirm,409)
        self.assertTrue(all(row["reason"] for row in self.post("admin","personnel",lookup)["rows"]))
        user = next(u for u in self.state("admin")["accounts"] if u["id"]=="case2")
        self.assertEqual((user["name"],user["roles"]),("小李",["普通用户"]))

    def test_personnel(self):
        import base64
        from unittest.mock import patch
        import personnel
        from model import Problem
        from personnel_file import read_rows
        self.login("admin")
        self.login("student")
        self.post("student","personnel",{"action":"export","ids":["admin"]},403)

        def request(action, code=200, **params):
            return self.post("admin","personnel",dict(action=action, **params),code)

        def sheet(body):
            return base64.b64encode(("账号,姓名,部门,岗位,角色,管辖部门,状态\n"+body).encode()).decode()

        def account(uid):
            return next((r for r in self.state("admin")["accounts"] if r["id"] == uid), None)

        original_file = request("export",ids=["manager","author","student"])["content"]
        self.assertEqual([r["action"] for r in request("preview", content=original_file)["rows"]], ["跳过"]*3)
        request("preview",400,content=sheet("one,一,解决方案部\n"*201))
        request("preview",400,content=base64.b64encode(b"PK broken").decode())
        bad = sheet("one,一,解决方案部\nONE,二,解决方案部\nthree,三,不存在\nfour,四,解决方案部")
        view = request("preview",content=bad)
        self.assertEqual([i["action"] for i in view["rows"]],["错误","错误","错误","新增"])
        request("apply",400,content=bad,token=view["token"])
        self.assertIsNone(account("four"))
        source = sheet("one,一,解决方案部\ntwo,二,解决方案部,助理")
        token = request("preview",content=source)["token"]
        self.assertIsNone(account("one"))
        original = personnel.save_account

        def fail_second(db, actor, data, **kwargs):
            if data["id"] == "two" and not kwargs.get("validate_only"):
                raise Problem(409,"模拟并发修改")
            return original(db,actor,data,**kwargs)

        with patch.object(personnel,"save_account",fail_second):
            request("apply",409,content=source,token=token)
        self.assertIsNone(account("one"))
        request("apply",content=source,token=token)
        exported = request("export",ids=["one","two"])["content"]
        self.assertEqual(read_rows(exported)[1][1]["岗位"], "助理")
        self.assertTrue(all(i["action"]=="跳过" for i in request("preview",content=exported)["rows"]))
        edit = sheet("two,新名字,解决方案部")
        stale = request("preview",content=edit)["token"]
        batch = dict(ids=["one","two"],batch={"状态":"停用"})
        request("apply",token=request("preview",**batch)["token"],**batch)
        request("apply",409,content=edit,token=stale)
        self.assertEqual(account("two")["status"],"disabled")
        request("apply",content=edit,token=request("preview",content=edit)["token"])
        self.assertEqual(account("two")["name"],"新名字")
        self.assertEqual(account("two")["jobTitle"],"助理")
        request("preview",400,ids=["admin"],batch={"状态":"停用"})

    def test_account_and_department_boundaries(self):
        s,_,_=self.req("/api/state");self.assertEqual(s,401)
        for p in ("student","auditor","manager","trainer"):self.login(p)
        target=dict(id="scope-test",course="ops",people=["engineer"],due=today(),late=True)
        for p in ("student","auditor","manager"):self.post(p,"task",target,403)
        c=next(x for x in self.state("manager")["courses"] if x["id"]=="cloud")
        self.post("manager","course",dict(course=c,publish=True),403)
        self.post("student","course",dict(course=c,publish=True),403)
        res=json.loads(self.req("/api/state","student")[2])
        self.assertEqual([p[0] for p in res["people"]],["me"]);self.assertTrue(all(k.startswith("me:") for k in res["state"]["records"]))
        self.assertTrue(all(p[2]=="解决方案部" for p in json.loads(self.req("/api/state","manager")[2])["people"]))
        self.login("admin")
        leader = next(a for a in self.state("admin")["accounts"] if a["id"]=="manager")
        self.post("admin", "account", dict(id="manager", revision=leader["revision"], roles=["部门管理员"],
                                            managedDepts=["解决方案部", "研发中心"]))
        self.login("manager")
        seen = {p[2] for p in json.loads(self.req("/api/state","manager")[2])["people"]}
        self.assertIn("研发中心", seen)
        self.assertIn("解决方案部", seen)
        self.assertNotIn("培训中心", seen)
        leader = next(a for a in self.state("admin")["accounts"] if a["id"]=="manager")
        self.post("admin", "account", dict(id="manager", revision=leader["revision"], roles=["部门管理员"],
                                            managedDepts=["解决方案部"]))
        self.assertEqual(self.req("/logout","student","POST")[0],303)
        self.assertEqual(self.req("/api/state","student")[0],401)

    def test_user_management_keeps_history_and_revokes_sessions(self):
        for person in ("admin", "trainer", "student"):
            self.login(person)
        key = "lifecycle-learner"
        original = "Trial!ab"
        new = dict(id=key, name="新员工", dept="解决方案部", role="普通用户", password=original)
        self.post("trainer", "account", new, 403)
        self.assertNotIn("accounts", self.state("trainer"))
        for weak in ("Short!a", "lowercase!", "UPPERCASE!", "Letters123"):
            with self.subTest(weak=weak):
                rejected = self.post("admin", "account", dict(new, password=weak), 400)
                self.assertIn("至少 8 位", rejected["error"])
        self.post("admin", "account", new)
        self.post("admin", "account", new, 409)

        def account():
            return next(a for a in self.state("admin")["accounts"] if a["id"] == key)

        self.assertEqual(set(account()), {"id", "name", "dept", "role", "roles", "managedDepts", "status", "revision", "jobTitle"})
        self.assertEqual(account()["roles"], ["普通用户"])
        self.assertEqual(account()["managedDepts"], ["解决方案部"])
        self.creds[key] = original
        self.login(key)
        task = dict(id="account-history", course="ops", due=today(), people=[key], late=True)
        self.post("trainer", "task", task)
        c = next(c for c in self.state(key)["courses"] if c["id"] == "ops")
        ch = next(ch for ch in c["chapters"] if ch["kind"] == "video")
        self.begin_study(key,dict(course=c["id"],chapter=ch["id"],version=c["version"]),1)
        self.post(key, "progress", dict(course=c["id"], chapter=ch["id"], version=c["version"],
                                        record=dict(position=1, ranges=[[0, 1]], seconds=1)))

        self.post("admin", "account", dict(id=key, revision=account()["revision"], status="disabled"))
        self.assertEqual(self.req("/api/state", key)[0], 401)
        rejected = urllib.parse.urlencode(dict(username=key, password=original)).encode()
        self.assertEqual(self.req("/login", method="POST", raw=rejected)[0], 401)
        self.assertNotIn(key, self.state("trainer")["assignable"])
        self.post("trainer", "task", dict(task, id="no-disabled"), 403)
        self.assertEqual(self.post("trainer", "remind", dict(id=task["id"]))["count"], 0)

        redacted = account()
        self.post("admin", "account", dict(id=key, revision=redacted["revision"], status="removed"))
        self.post("admin", "account", dict(id=key, revision=redacted["revision"], status="active"), 409)
        current = account()
        self.assertEqual(current["status"], "removed")
        reports = self.state("trainer")
        self.assertIn(f"{key}:{c['id']}:{ch['id']}", reports["records"])
        self.assertIn(key, next(t for t in reports["tasks"] if t["id"] == task["id"])["people"])
        self.post("admin", "account", dict(id=key, revision=current["revision"], status="active"))
        self.login(key)
        self.creds[key] = "Updated-password-29"
        self.post("admin", "account", dict(id=key, revision=account()["revision"], name="更新姓名",
                                          dept="研发中心", role="部门管理员", password=self.creds[key]))
        self.assertEqual(self.req("/api/state", key)[0], 401)
        self.assertEqual(self.req("/login", method="POST", raw=rejected)[0], 401)
        self.login(key)
        self.assertEqual(self.state(key)["role"], "部门管理员")
        self.assertEqual(account()["dept"], "研发中心")
        own = next(a for a in self.state("admin")["accounts"] if a["id"] == "admin")
        self.post("admin", "account", dict(id="admin", revision=own["revision"], status="removed"), 409)
        self.post("admin", "account", dict(id="admin", revision=own["revision"], role="普通用户"), 409)

    def test_account_can_learn_and_teach_without_widening_audit(self):
        self.login("admin")
        self.login("engineer")
        key = "teacher-auditor"
        self.post("admin", "account", dict(
            id=key, name="既学又讲", dept="研发中心", roles=["部门管理员", "审计只读"], password="Teach!audit1"))
        self.creds[key] = "Teach!audit1"
        self.login(key)
        state = self.state(key)
        self.assertEqual(state["role"], "部门管理员")
        self.assertEqual(state["roles"], ["部门管理员", "审计只读", "普通用户"])
        self.assertIn("course.edit", state["permissions"])
        self.assertIn("report.view", state["permissions"])
        audit = next(grant for grant in state["grants"] if grant["role"]=="审计只读")
        self.assertEqual(audit["permissions"], ["report.view"])
        own = {
            "id": "dual-course", "title": "研发内训", "intro": "自己的课程",
            "author": "既学又讲", "category": "技术研发", "dept": "研发中心", "visible": "研发中心",
            "art": "cloud", "chapters": [{"id": "dual-note", "kind": "slides", "title": "笔记", "slides": [["第一页"]]}],
        }
        saved = self.post(key, "course", {"course": own})
        self.assertEqual(saved["status"], "草稿")
        after = self.state(key)
        foreign = next(item for item in after["courses"] if item["dept"] != "研发中心")
        self.post(key, "course", {"course": dict(foreign, title="不该改到别人的课")}, 403)
        mine = next(item for item in after["courses"] if item["id"] == "dual-course")
        self.post(key, "course", {"course": dict(mine, dept="解决方案部")}, 403)
        learning = {item["id"] for item in self.state(key)["courses"]}
        self.assertIn("dual-course", learning)
        self.assertGreater(len(learning), 1)

    def test_role_policy_controls_operations_and_data_scope(self):
        for person in ("admin", "manager", "trainer", "student"):
            self.login(person)
        roles = self.state("admin")["rolePolicies"]
        global_role = next(r for r in roles if r["role"] == "超级管理员")
        trainer = next(r for r in roles if r["role"] == "培训管理员")
        self.post("admin", "role-policy", global_role, 403)
        self.post("manager", "role-policy", trainer, 403)
        self.post("admin", "role-policy", dict(trainer, permissions=["course.publish"]), 400)
        limited = dict(trainer, scope="department", permissions=["course.edit", "task.assign", "report.view"])
        live = next(c for c in self.state("trainer")["courses"] if c["id"] == "ops")
        task = dict(id="role-limited", course="ops", people=["student"], due=today(), late=True)

        def update(permissions, **extra):
            active = next(r for r in self.state("admin")["rolePolicies"] if r["role"] == trainer["role"])
            self.post("admin", "role-policy", dict(active, permissions=permissions, **extra))

        try:
            self.post("admin", "role-policy", limited)
            self.post("admin", "role-policy", limited, 409)
            self.assertEqual(self.state("trainer")["dataScope"], "department")
            self.assertTrue(all(p[2] == "培训中心" for p in json.loads(self.req("/api/state","trainer")[2])["people"]))
            self.post("trainer", "task", task, 403)
            self.post("trainer", "course", dict(course=live, publish=True), 403)
            c = next(c for c in self.state("trainer")["courses"] if c["dept"] == "培训中心")
            self.post("trainer", "unpublish", dict(id=c["id"], revision=c["revision"]), 403)
            draft = dict(c, id="role-policy-review", title="权限配置演练")
            draft.pop("revision")
            self.post("trainer", "course", dict(course=draft, publish=True))
            self.assertEqual(next(c for c in self.state("trainer")["courses"] if c["id"] == draft["id"])["status"], "待审核")
            update([])
            self.assertNotIn(draft["id"], [c["id"] for c in self.state("trainer")["courses"]])
            self.post("trainer", "course", dict(course=draft, publish=True), 403)
            self.post("trainer", "task", dict(task, people=["me"]), 403)
            self.post("trainer", "remind", {"id":"pilot-intro"}, 403)
            self.assertFalse(any(not k.startswith("me:") for k in self.state("trainer")["records"]))
        finally:
            update(trainer["permissions"], scope=trainer["scope"])

    def test_existing_user_schema_migrates_without_reseeding(self):
        from contextlib import closing
        from model import database, pw_hash
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "legacy.sqlite3"
            salt = "aba1" * 8
            digest = pw_hash("Old-password-29", salt)
            with closing(database(path)) as db, db:
                db.execute("CREATE TABLE users(id TEXT PRIMARY KEY,name TEXT,dept TEXT,role TEXT,salt TEXT,pw TEXT)")
                db.execute("INSERT INTO users VALUES(?,?,?,?,?,?)",
                           ("legacy", "既有超管", "试点部", "超级管理员", salt, digest))
            self.assertEqual(initialize(path), [])
            self.assertEqual(initialize(path), [])
            with closing(database(path)) as db:
                row = db.execute("SELECT id,pw,status,revision FROM users").fetchone()
                self.assertEqual(tuple(row), ("legacy", digest, "active", 1))

    def test_course_uploads_share_the_configured_limit(self):
        from unittest.mock import patch

        self.login("trainer")
        path = "/api/upload"
        limit = server.COURSE_UPLOAD_MAX_BYTES
        self.assertEqual(json.loads(self.req("/api/state", "trainer")[2])["courseUploadMaxBytes"], limit)
        _, _, page = self.req("/legacy", "trainer")
        self.assertIn(f'"courseUploadMaxBytes":{limit}'.encode(), page)
        before = set((server.CONFIG/"media").iterdir())
        with patch.object(server, "MEDIA_WORKER", True):
            for ext in ("mp4", "webm", "pptx", "pdf"):
                with self.subTest(extension=ext):
                    headers = {"HTTP_X_FILE_NAME": f"lesson.{ext}"}
                    for size in (min(1024 ** 3 + 1, limit), limit):
                        headers["CONTENT_LENGTH"] = str(size)
                        status, _, body = self.req(path, "trainer", "POST", raw=b"", headers=headers)
                        self.assertEqual(status, 400)
                        self.assertIn("上传中断", json.loads(body)["error"])
                    headers["CONTENT_LENGTH"] = str(limit + 1)
                    status, _, body = self.req(path, "trainer", "POST", raw=b"", headers=headers)
                    self.assertEqual(status, 413)
                    self.assertIn(f"{limit // 1024 ** 3} GiB", json.loads(body)["error"])
            for ext, maximum in (("png", 5 * 1024 ** 2), ("vtt", 1024 ** 2)):
                headers = {"HTTP_X_FILE_NAME": f"asset.{ext}", "CONTENT_LENGTH": str(maximum + 1)}
                self.assertEqual(self.req(path, "trainer", "POST", raw=b"", headers=headers)[0], 413)
        self.assertEqual(set((server.CONFIG/"media").iterdir()), before)

    def test_asset_size_accepts_more_than_two_gibibytes(self):
        import db as dbapi
        with dbapi.connect(server.CONFIG/"academy.sqlite3") as db:
            row = db.execute(
                "SELECT data_type FROM information_schema.columns "
                "WHERE table_schema=current_schema() AND table_name=? AND column_name='size'",
                ("assets",),
            ).fetchone()
            self.assertEqual(row["data_type"], "bigint")
            db.execute("INSERT INTO assets(id,owner,filename,type,size) VALUES(?,?,?,?,?)",
                       ("over-2gib", "admin", "over-2gib.mp4", "video/mp4", 3 * 1024 ** 3))
            stored = db.execute("SELECT size FROM assets WHERE id=?", ("over-2gib",)).fetchone()
            self.assertEqual(stored["size"], 3 * 1024 ** 3)
            db.execute("DELETE FROM assets WHERE id=?", ("over-2gib",))

    def test_chunked_upload_assembles_the_file_and_rejects_a_gap(self):
        self.login("author")
        video = (ROOT/"dist/assets/cloud.webm").read_bytes()
        upload_id = "a" * 32
        headers = {
            "HTTP_X_FILE_NAME": "lesson.webm",
            "HTTP_X_UPLOAD_ID": upload_id,
            "HTTP_X_UPLOAD_TOTAL": str(len(video)),
        }
        status, _, body = self.req("/api/upload", "author", "POST", raw=video[:20],
                                   headers={**headers, "HTTP_X_UPLOAD_OFFSET": "0"})
        self.assertEqual((status, json.loads(body)["received"]), (202, 20))
        status, _, body = self.req("/api/upload", "author", "POST", raw=b"gap",
                                   headers={**headers, "HTTP_X_UPLOAD_OFFSET": "5"})
        self.assertEqual((status, json.loads(body)["received"]), (409, 20))
        status, _, body = self.req("/api/upload", "author", "POST", raw=video[20:],
                                   headers={**headers, "HTTP_X_UPLOAD_OFFSET": "20"})
        self.assertEqual(status, 201, body)
        asset = json.loads(body)["id"]
        self.assertEqual((server.CONFIG/"media"/asset).read_bytes(), video)
        listed = next(item for item in json.loads(self.req("/api/library", "author")[2]) if item["id"] == asset)
        self.assertRegex(listed["created"], r"^\d{4}-\d{2}-\d{2}T")

    def test_finished_upload_survives_a_replayed_last_chunk(self):
        self.login("author")
        video = (ROOT/"dist/assets/cloud.webm").read_bytes()
        upload_id = "b" * 32
        headers = {
            "HTTP_X_FILE_NAME": "lesson.webm",
            "HTTP_X_UPLOAD_ID": upload_id,
            "HTTP_X_UPLOAD_TOTAL": str(len(video)),
        }
        status, _, body = self.req("/api/upload", "author", "POST", raw=video[:20],
                                   headers={**headers, "HTTP_X_UPLOAD_OFFSET": "0"})
        self.assertEqual(status, 202, body)
        part = server.CONFIG/"media"/f".part-{upload_id}"
        part.write_bytes(video)
        status, _, body = self.req("/api/upload", "author", "POST", raw=video[20:],
                                   headers={**headers, "HTTP_X_UPLOAD_OFFSET": "20"})
        self.assertEqual(status, 201, body)
        asset = json.loads(body)["id"]
        self.assertEqual((server.CONFIG/"media"/asset).read_bytes(), video)
        status, _, again = self.req("/api/upload", "author", "POST", raw=video[20:],
                                    headers={**headers, "HTTP_X_UPLOAD_OFFSET": "20"})
        self.assertEqual(status, 201, again)
        self.assertEqual(json.loads(again)["id"], asset)

    def test_chunked_upload_above_two_gibibytes(self):
        self.login("author")
        size = 2 * 1024 ** 3 + 1
        chunk = 256 * 1024 * 1024
        upload_id = "c" * 32
        headers = {
            "HTTP_X_FILE_NAME": "over-2gib.webm",
            "HTTP_X_UPLOAD_ID": upload_id,
            "HTTP_X_UPLOAD_TOTAL": str(size),
        }
        with tempfile.TemporaryFile() as source:
            source.truncate(size)
            offset = 0
            asset = None
            while offset < size:
                piece = min(chunk, size - offset)
                source.seek(offset)
                status, _, body = self.req(
                    "/api/upload", "author", "POST", source=source,
                    headers={**headers, "HTTP_X_UPLOAD_OFFSET": str(offset), "CONTENT_LENGTH": str(piece)},
                )
                offset += piece
                if offset < size:
                    self.assertEqual((status, json.loads(body)["received"]), (202, offset), body)
                else:
                    self.assertEqual(status, 201, body)
                    asset = json.loads(body)["id"]
        stored = server.CONFIG/"media"/asset
        self.assertEqual(stored.stat().st_size, size)
        stored.unlink()

    def test_video_upload_above_the_previous_pilot_limit(self):
        self.login("trainer")
        size = 100 * 1024 ** 2 + 1
        with tempfile.TemporaryFile() as source:
            source.write((ROOT/"dist/assets/cloud.webm").read_bytes())
            source.truncate(size)
            source.seek(0)
            status, _, body = self.req("/api/upload", "trainer", "POST", source=source,
                                       headers={"HTTP_X_FILE_NAME": "large-lesson.webm"})
        self.assertEqual(status, 201)
        self.assertEqual((server.CONFIG/"media"/json.loads(body)["id"]).stat().st_size, size)

    def test_media_upload_share_and_seek(self):
        for p in ("author","trainer","student","engineer"):self.login(p)
        video=(ROOT/"dist/assets/cloud.webm").read_bytes()
        path="/api/upload";headers={"HTTP_X_FILE_NAME":"lesson.webm"}
        s,_,b=self.req(path,"student","POST",raw=video,headers=headers);self.assertEqual(s,403)
        s,_,b=self.req(path,"author","POST",raw=video,headers=headers);self.assertEqual(s,201);k=json.loads(b)["id"]
        s,_,_=self.req("/api/media/"+k,"student");self.assertEqual(s,403)
        c=dict(id="media-test",author="周明",category="技术研发",dept="研发中心",intro="视频试学",art="cloud",visible="解决方案部",title="上传视频",chapters=[dict(id="v",kind="video",title="导读",asset=k,duration=30)],threshold=90,dwell=2)
        self.post("author","course",dict(course=c,publish=True))
        c=next(item for item in self.state("trainer")["courses"] if item["id"]=="media-test")
        self.post("trainer","course",dict(course=c,publish=True))
        s,h,b=self.req("/api/media/"+k,"student",headers={"HTTP_RANGE":"bytes=7-31"})
        self.assertEqual((s,b),(206,video[7:32]));self.assertIn("7-31/",h["Content-Range"])
        self.assertEqual(self.req("/api/media/"+k,"engineer")[0],403)
        self.assertEqual(self.req("/api/media/"+k+"?download=1","student")[0],403)
        live=next(x for x in self.state("student")["courses"] if x["id"]=="media-test")
        key=dict(course=live["id"],chapter="v",version=live["version"])
        self.begin_study("student",key,30)
        for num in range(2):
            mark=self.post("student","progress",dict(**key,record=dict(position=30,ranges=[[22,30]],seconds=8)))["record"]
            self.assertFalse(mark["done"])
        mark=self.post("student","progress",dict(**key,record=dict(position=23,ranges=[[0,23]],seconds=30)))["record"]
        self.assertTrue(mark["done"]);self.assertEqual(mark["ranges"],[[0,30]])

    def test_large_pptx_previews_and_blocks_original_download(self):
        from contextlib import closing
        from unittest.mock import patch
        from model import database
        from media import PPTX
        from worker import process_one

        for person in ("trainer", "student", "engineer"):
            self.login(person)
        path = Path(self.tmp.name) / "training.pptx"
        ns_p = "http://schemas.openxmlformats.org/presentationml/2006/main"
        ns_a = "http://schemas.openxmlformats.org/drawingml/2006/main"
        ns_r = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
        with ZipFile(path, "w", ZIP_DEFLATED) as slides:
            slides.writestr("ppt/presentation.xml",
                f'<p:presentation xmlns:p="{ns_p}" xmlns:r="{ns_r}" xmlns:p14="http://schemas.microsoft.com/office/powerpoint/2010/main">'
                '<p:sldIdLst><p:sldId r:id="r2"/><p:sldId r:id="r1"/></p:sldIdLst>'
                '<p:extLst><p:ext><p14:sectionLst><p14:section><p14:sldIdLst>'
                '<p14:sldId id="256"/><p14:sldId id="257"/>'
                '</p14:sldIdLst></p14:section></p14:sectionLst></p:ext></p:extLst></p:presentation>')
            slides.writestr("ppt/_rels/presentation.xml.rels",
                '<Relationships><Relationship Id="r1" Target="/ppt/slides/slide1.xml"/><Relationship Id="r2" Target="slides/slide2.xml"/></Relationships>')
            slides.writestr("ppt/slides/slide1.xml",
                f'<p:sld xmlns:p="{ns_p}" xmlns:a="{ns_a}"><a:p><a:r><a:t>大页文字预览成功</a:t></a:r></a:p><!--' + 'x'*(5*1024*1024) + '--></p:sld>')
            slides.writestr("ppt/slides/slide2.xml",
                f'<p:sld xmlns:p="{ns_p}" xmlns:a="{ns_a}" xmlns:r="{ns_r}"><a:blip r:embed="pic"/></p:sld>')
            slides.writestr("ppt/slides/_rels/slide2.xml.rels",
                '<Relationships><Relationship Id="pic" Target="../media/picture.jpg"/></Relationships>')
            image = (ROOT/"dist/assets/cloud.jpg").read_bytes()
            slides.writestr("ppt/media/picture.jpg", image)
            member = ZipInfo("ppt/media/video.mp4")
            member.compress_type = ZIP_STORED
            with slides.open(member, "w") as embedded:
                block = bytes(1024*1024)
                for _ in range(128):
                    embedded.write(block)
        self.assertGreater(path.stat().st_size, 100*1024*1024)
        headers = {"HTTP_X_FILE_NAME": "training.pptx"}
        with patch.object(server, "MEDIA_WORKER", True), path.open("rb") as original:
            status, _, body = self.req("/api/upload", "trainer", "POST", source=original, headers=headers)
        self.assertEqual(status, 201, body)
        preview = json.loads(body)
        self.assertEqual(preview["slides"], [["第 1 页"], ["大页文字预览成功"]])
        self.assertEqual(preview["pptImages"], [1, 0])
        self.assertEqual(preview["status"], "queued")
        self.assertTrue(preview["quickPreview"])
        asset = preview["id"]
        self.assertEqual((server.CONFIG/"media"/asset).stat().st_size, path.stat().st_size)

        image_url = f"/api/slide-image/{asset}/0/0"
        original_url = "/api/media/" + asset
        self.assertEqual(self.req(image_url, "student")[0], 403)
        self.assertEqual(self.req(original_url, "trainer")[0], 403)
        course = {
            "id": "large-pptx", "title": "大课件培训", "intro": "查看带图片的课件",
            "author": "陈思", "category": "通用能力", "dept": "培训中心", "visible": "解决方案部",
            "art": "cloud", "threshold": 90, "dwell": 2, "download": True, "chapters": [{
                "id": "large-slides", "kind": "slides", "title": "培训课件", "asset": asset,
                "slides": preview["slides"], "pptImages": preview["pptImages"],
            }]
        }
        saved = self.post("trainer", "course", {"course": course, "publish": True})
        self.assertEqual((saved["status"], saved["conversion"]), ("已发布", None))
        visible = next(item for item in self.state("student")["courses"] if item["id"] == course["id"])
        self.assertEqual(visible["chapters"][0]["pptImages"], [1, 0])
        self.assertEqual(self.req(image_url, "student")[2], image)
        self.assertEqual(self.req(image_url, "engineer")[0], 403)
        for suffix in ("", "?download=1"):
            self.assertEqual(self.req(original_url+suffix, "student")[0], 403)
        status, download_headers, _ = self.req(original_url+"?download=1", "trainer", "HEAD")
        self.assertEqual(status, 200)
        self.assertIn("attachment", download_headers["Content-Disposition"])
        self.assertEqual(self.req(original_url, "trainer")[0], 403)
        self.assertEqual(self.req(image_url, "student", "HEAD")[0], 200)
        self.assertEqual(self.req(f"/api/slide-image/{asset}/1/0", "student")[0], 404)

        before = set((server.CONFIG/"media").iterdir())
        oversized = {**headers, "CONTENT_LENGTH": str(server.COURSE_UPLOAD_MAX_BYTES + 1)}
        self.assertEqual(self.req("/api/upload", "trainer", "POST", raw=b"", headers=oversized)[0], 413)
        incomplete = {**headers, "CONTENT_LENGTH": "5000"}
        self.assertEqual(self.req("/api/upload", "trainer", "POST", raw=b"short", headers=incomplete)[0], 400)
        self.assertEqual(set((server.CONFIG/"media").iterdir()), before)

        (server.CONFIG/"rendered").mkdir(exist_ok=True)

        def rendered(source, mime, output, progress):
            self.assertEqual((source.name, mime), (asset, PPTX))
            for page in (1, 2):
                (output/f"page-{page}.jpg").write_bytes(image)
            return dict(kind="slides", pages=2)

        with closing(database(server.CONFIG/"academy.sqlite3")) as db, patch("worker.render_slides", rendered):
            self.assertTrue(process_one(db, server.CONFIG))
        self.assertEqual(self.state("student")["renditions"][asset], dict(kind="slides", pages=2))
        self.assertEqual(self.req(f"/api/stream/{asset}/page-2.jpg", "student")[2], image)

    def test_course_covers_follow_publication_and_visibility(self):
        for person in ("author", "trainer", "student", "engineer"):
            self.login(person)
        photo = (ROOT / "dist/assets/cloud.jpg").read_bytes()
        self.assertEqual(self.req("/assets/cloud.jpg", "student")[2], photo)
        headers = {"HTTP_X_FILE_NAME": "cover.jpg"}
        self.assertEqual(self.req("/api/upload", "author", "POST", raw=b"not an image", headers=headers)[0], 400)
        self.assertEqual(self.req("/api/upload", "student", "POST", raw=photo, headers=headers)[0], 403)

        def upload_image():
            status, _, body = self.req("/api/upload", "author", "POST", raw=photo, headers=headers)
            self.assertEqual(status, 201)
            return json.loads(body)["id"]

        poster, cover = upload_image(), upload_image()
        cover_url = "/api/media/" + cover
        self.assertEqual(self.req(cover_url, "student")[0], 403)
        draft = dict(
            id="cover-test", author="周明", category="技术研发", dept="研发中心",
            intro="从示例视频取帧", art="cloud", visible="解决方案部", title="封面测试",
            cover=cover, chapters=[dict(id="v", kind="video", title="导读",
                                        src="assets/cloud.webm", duration=30, poster=poster)],
            threshold=90, dwell=2, download=False,
        )
        self.post("author", "course", dict(course=draft, publish=False))
        self.assertEqual(self.req(cover_url, "student")[0], 403)
        pending = next(c for c in self.state("trainer")["courses"] if c["id"] == "cover-test")
        self.post("trainer", "course", dict(course=pending, publish=True))
        status, response_headers, body = self.req(cover_url, "student")
        self.assertEqual((status, response_headers["Content-Type"], body), (200, "image/jpeg", photo))
        listed = json.loads(self.req("/api/library", "author")[2])
        self.assertFalse(any(item["id"] in {cover, poster} for item in listed))
        self.assertEqual(self.req(cover_url, "engineer")[0], 403)
        self.assertEqual(self.req("/api/media/" + poster, "student")[2], photo)

        published = next(c for c in self.state("trainer")["courses"] if c["id"] == "cover-test")
        published.pop("cover")
        self.post("trainer", "course", dict(course=published, publish=True))
        updated = next(c for c in self.state("student")["courses"] if c["id"] == "cover-test")
        self.assertNotIn("cover", updated)
        self.assertEqual(updated["chapters"][0]["poster"], poster)
        self.assertEqual(self.req(cover_url, "student")[0], 403)

    def test_managed_catalog_renames_all_references_atomically(self):
        for login in ("admin", "trainer", "student"):
            self.login(login)
        category, department, tag = "内部课程", "工程试点部", "入职推荐"
        for kind, name in (("category", category), ("department", department), ("tag", tag)):
            payload = dict(kind=kind, action="create", name=name)
            self.post("student", "catalog", payload, 403)
            self.post("admin", "catalog", payload)
        self.post("trainer","catalog",dict(kind="department",action="create",name="无权新增"),403)
        self.post("admin","account",dict(id="catalog-learner",dept=department,role="普通用户",name="试点学员",
                                         password="Catalog-learner-30"))
        self.creds["catalog-learner"]="Catalog-learner-30"
        self.login("catalog-learner")
        c = dict(id="catalog-course", title="分类和部门维护", intro="测试改名同步", author="林悦",
                 dept=department, visible=department, category=category, tags=[tag],
                 chapters=[dict(id="p",kind="slides",title="欢迎",slides=[["学堂"]])])
        self.post("admin","course",dict(course=dict(c,category="不存在分类"),publish=True),400)
        self.post("admin","course",dict(course=c,publish=True))
        self.assertIn(c["id"], [i["id"] for i in self.state("catalog-learner")["courses"]])
        blocked = self.post("admin","catalog",dict(kind="category",action="delete",old=category),409)
        self.assertIn("分类和部门维护", blocked["error"])
        self.assertIn("已发布", blocked["error"])
        listed = json.loads(self.req("/api/catalog-references?kind=category&name="+urllib.parse.quote(category), "admin")[2])
        self.assertIn({"label": "分类和部门维护", "detail": "已发布"}, listed)
        for kind,name,new in (("category",category,"业务训练"),("department",department,"工程实施部"),("tag",tag,"必看推荐")):
            self.post("admin","catalog",dict(kind=kind,action="delete",old=name),409)
            self.post("admin","catalog",dict(kind=kind,action="rename",old=name,name=new))
        snapshot = json.loads(self.req("/api/state","catalog-learner")[2])
        self.assertEqual(snapshot["user"]["dept"],"工程实施部")
        self.assertIn("工程实施部",snapshot["depts"])
        self.assertNotIn(department,snapshot["depts"])
        current = next(i for i in snapshot["state"]["courses"] if i["id"]==c["id"])
        self.assertEqual((current["dept"],current["visible"],current["category"],current["tags"]),
                         ("工程实施部","工程实施部","业务训练",["必看推荐"]))
        self.assertEqual(current["version"],1)
        self.assertNotIn(c["id"], [i["id"] for i in self.state("student")["courses"]])

    def test_removed_account_does_not_keep_a_department(self):
        self.login("admin")
        name = "待清理部门"
        self.post("admin", "catalog", dict(kind="department", action="create", name=name))
        self.post("admin", "account", dict(id="gone-user", name="已删学员", dept=name, role="普通用户",
                                            password="Gone-user-30"))
        account = next(item for item in self.state("admin")["accounts"] if item["id"] == "gone-user")
        self.post("admin", "account", dict(id="gone-user", revision=account["revision"], status="removed"))
        listed = json.loads(self.req("/api/catalog-references?kind=department&name="+urllib.parse.quote(name), "admin")[2])
        self.assertEqual(listed, [])
        self.post("admin", "catalog", dict(kind="department", action="delete", old=name))
        snapshot = json.loads(self.req("/api/state", "admin")[2])
        removed = next(item for item in snapshot["state"]["accounts"] if item["id"] == "gone-user")
        self.assertNotEqual(removed["dept"], name)
        self.assertNotIn(name, snapshot["depts"])

    def test_announcements_reach_users_created_after_publication(self):
        self.login("admin")
        bulletin = dict(title="新增账号公告验证", content="公告内容", published=True)
        self.post("admin", "announcement", dict(bulletin, id="new-user-company", audience="全公司"))
        self.post("admin", "announcement", dict(bulletin, id="new-user-dept", title="其他部门公告", audience="研发中心"))
        self.post("admin", "announcement", dict(bulletin, id="new-user-draft", title="公告草稿", audience="全公司", published=False))
        self.post("admin", "announcement", dict(bulletin, id="new-user-company", audience="全公司", revision=1))

        person = "announcements-new-user"
        self.creds[person] = "Announcement#NewUser"
        self.post("admin", "account", dict(id=person, name="测试新学员", dept="解决方案部", role="普通用户",
                                          password=self.creds[person]))
        self.login(person)
        self.assertIn(bulletin["title"], [item["title"] for item in self.state(person)["announcements"]])
        self.assertIn(bulletin["title"].encode(), self.req("/legacy", person)[2])
        def relevant_notices():
            titles = {bulletin["title"], "其他部门公告", "公告草稿"}
            return [item for item in self.state(person)["notices"] if item["title"] in titles]

        notices = relevant_notices()
        self.assertEqual([item["title"] for item in notices], [bulletin["title"]])
        self.assertFalse(notices[0]["read"])
        self.post(person, "read", {"id": notices[0]["id"]})
        self.post("admin", "announcement", dict(bulletin, id="new-user-company", audience="全公司", revision=2))
        self.assertEqual(relevant_notices(), [dict(notices[0], read=True)])

    def test_announcement_live_and_discussion_scopes(self):
        for account in ("admin","manager","student","engineer"):
            self.login(account)
        c = dict(id="ops-social", title="课程运营演练", intro="学习社区", author="顾言",
                 dept="解决方案部",visible="解决方案部",category="产品方案",
                 chapters=[dict(id="a",kind="slides",title="课件",slides=[["问答"]])])
        self.post("admin","course",dict(course=c,publish=True))
        bulletin = dict(id="qa-news",title="课程运营公告",content="查看新课程",audience="解决方案部",published=True,pinned=True)
        self.post("student","announcement",bulletin,403)
        self.post("admin","announcement",bulletin)
        self.assertIn(bulletin["id"],{r["id"] for r in self.state("student")["announcements"]})
        self.assertNotIn(bulletin["id"],{r["id"] for r in self.state("engineer")["announcements"]})
        live = dict(id="qa-live",title="培训直播", intro="", presenter="顾言", audience="解决方案部",
                    starts="2026-11-30T10:00",ends="2026-11-30T11:00",published=True,
                    joinUrl="https://example.com/meeting")
        self.post("admin","live",dict(live,joinUrl="javascript:alert(1)"),400)
        self.post("admin","live",live)
        self.assertIn(live["id"], {r["id"] for r in self.state("student")["liveSessions"]})
        self.assertNotIn(live["id"], {r["id"] for r in self.state("engineer")["liveSessions"]})
        self.post("admin","path",dict(id="map-qa",title="解决方案入职",audience="解决方案部",
                                      courseIds=[c["id"]],published=True,revision=0))
        student_paths={row["id"] for row in self.state("student")["paths"]}
        self.assertIn("map-qa",student_paths)
        self.assertIn("map-qa",{row["id"] for row in self.state("admin")["managedPaths"]})
        self.assertNotIn("map-qa",{row["id"] for row in self.state("engineer")["paths"]})
        self.post("student","discussion",dict(course=c["id"],text="如何使用？"))
        self.post("engineer","discussion",dict(course=c["id"],text="跨部门内容"),403)
        url="/api/discussions?course="+c["id"]
        item=json.loads(self.req(url,"manager")[2])["items"][0]
        self.assertEqual(item["state"],"pending")
        self.post("student","moderation",dict(id=item["id"],state="approved"),403)
        self.post("manager","moderation",dict(id=item["id"],state="approved",reply="请参见第一节。"))
        entry=json.loads(self.req(url,"student")[2])["items"][0]
        self.assertEqual((entry["state"],entry["reply"]),("approved","请参见第一节。"))
        self.assertEqual(self.req(url,"engineer")[0],403)
        self.assertEqual(self.req("/api/audit","student")[0],403)
        self.assertEqual(self.req("/api/audit","admin")[0],200)

    def test_quiz_and_reward_redemption(self):
        for account in ("admin","student","engineer"):
            self.login(account)
        c = dict(id="assess-course",title="可测验课程",intro="测验准备",author="陈思",
                 dept="培训中心",visible="全公司",category="通用能力",
                 chapters=[dict(id="lesson",kind="slides",title="章",slides=[["课件"]])])
        self.post("admin","course",dict(course=c,publish=True))
        quiz = dict(course=c["id"],revision=0,passing=65,maxAttempts=2,enabled=True,certificate=True,
                    questions=[dict(type="single",prompt="1 + 1?", options=["1","2"],answers=[1]),
                               dict(type="multiple",prompt="单数",options=["1","2","3"],answers=[0,2]),
                               dict(type="boolean",prompt="可以学习",options=["正确","错误"],answers=[0])])
        self.post("student","quiz",quiz,403)
        self.post("admin","quiz",quiz)
        learner_path="/api/quiz?course="+c["id"]
        self.post("admin","quiz",dict(quiz,revision=1,enabled=False,questions=quiz["questions"][:1]))
        stored=json.loads(self.req(learner_path+"&edit=1","admin")[2])
        self.assertEqual((stored["enabled"],len(stored["questions"]),stored["questions"][0]["prompt"]),(False,1,"1 + 1?"))
        self.assertEqual(json.loads(self.req(learner_path,"student")[2]),{"enabled":False})
        self.post("admin","quiz",dict(quiz,revision=stored["revision"]))
        quiz_output=json.loads(self.req(learner_path,"student")[2])
        self.assertTrue(all("answers" not in q for q in quiz_output["questions"]))
        self.assertNotIn("certificate",quiz_output)
        self.assertNotIn("certificate",json.loads(self.req(learner_path+"&edit=1","admin")[2]))
        self.assertEqual(self.req(learner_path+"&edit=1","student")[0],403)
        submission=dict(course=c["id"],revision=quiz_output["revision"],attempt="answers-a",answers=[[0],[0,2],[1]])
        self.post("student","take-quiz",submission,403)
        live = next(i for i in self.state("student")["courses"] if i["id"]==c["id"])
        reading=dict(course=c["id"],chapter="lesson",version=live["version"],
                     record=dict(page=0,times=[3],seconds=3))
        self.begin_study("student",reading,3)
        for _ in range(2):
            self.post("student","progress",reading)
        self.assertEqual(self.post("student","take-quiz",submission)["score"],33)
        success=dict(submission,attempt="answers-b",answers=[[1],[0,2],[0]])
        self.assertEqual(self.post("student","take-quiz",success),{"score":100,"passed":True})
        self.post("student","take-quiz",success)
        self.post("student","take-quiz",dict(success,attempt="answers-c"),409)
        self.assertEqual(self.state("student")["certificates"], [])
        self.post("admin","quiz",dict(quiz,revision=quiz_output["revision"],issueCertificate=True))
        enabled=json.loads(self.req(learner_path,"student")[2])
        self.assertTrue(enabled["issueCertificate"])
        self.assertEqual(self.state("student")["certificates"], [])
        certified=dict(success,revision=enabled["revision"],attempt="certificate-pass")
        self.post("student","take-quiz",certified)
        self.post("student","take-quiz",certified)
        certificates=self.state("student")["certificates"]
        self.assertEqual(len(certificates),1)
        self.assertEqual(certificates[0]["title"],c["title"])
        self.assertEqual(self.state("engineer")["certificates"],[])
        self.assertEqual(json.loads(self.req(learner_path,"student")[2])["earnedCertificate"],certificates[0])
        reward=dict(id="mug",title="纪念品",cost=10,stock=1,published=True)
        self.post("admin","reward",reward)
        view=json.loads(self.req("/api/rewards","student")[2])
        earned=[x for x in view["history"] if x["reason"]=="course:"+c["id"]]
        self.assertEqual(len(earned),1)
        order=dict(id="mug-redemption",reward=reward["id"],revision=1)
        self.post("engineer","redeem",dict(order,id="insufficient-balance"),409)
        self.post("student","redeem",order)
        self.post("student","redeem",order)
        self.post("student","redeem",dict(order,id="new-mug-order"),409)
        self.post("student","fulfill",dict(id=order["id"]),403)
        self.post("admin","fulfill",dict(id=order["id"]))
        after=json.loads(self.req("/api/rewards","student")[2])
        self.assertEqual(after["balance"],view["balance"]-10)
        self.assertEqual(next(r for r in after["orders"] if r["id"]==order["id"])["state"],"fulfilled")

    def test_direct_video_publish_and_optional_renditions(self):
        from contextlib import closing
        from unittest.mock import patch
        from media import details, save_details
        from model import database
        from worker import process_one

        for person in ("admin", "student", "engineer"):
            self.login(person)

        probe_output = {
            "format": {"duration": "35.5", "tags": {"major_brand": "isom"}},
            "streams": [
                {"codec_type": "video", "codec_name": "h264", "pix_fmt": "yuv420p"},
                {"codec_type": "audio", "codec_name": "aac"},
            ],
        }
        fixture = b"mp4-fixture-for-probing"
        headers = {"HTTP_X_FILE_NAME": "edited.mp4", "HTTP_X_VIDEO_DURATION": "30"}
        with patch.object(server, "MEDIA_WORKER", True), patch("worker.run", return_value=json.dumps(probe_output)):
            status, _, raw = self.req("/api/upload", "admin", "POST", raw=fixture, headers=headers)
        self.assertEqual(status, 201)
        uploaded = json.loads(raw)
        asset = uploaded["id"]
        self.assertEqual((uploaded["status"], uploaded["duration"]), ("direct", 35.5))

        def stored_asset():
            return next(item for item in json.loads(self.req("/api/library", "admin")[2]) if item["id"] == asset)

        self.assertTrue(stored_asset()["direct"])
        self.assertEqual(stored_asset()["storage"], "direct")
        course = dict(
            id="media-direct-test", title="原画直播", author="陈思", intro="播放剪辑成片",
            dept="解决方案部", category="产品方案", visible="解决方案部", download=False,
            chapters=[dict(id="v", kind="video", title="原画", asset=asset)],
        )
        self.assertEqual(self.post("admin", "course", dict(course=course, publish=True))["status"], "已发布")
        self.assertNotIn(asset, self.state("student")["renditions"])
        stream = "/api/media/" + asset
        self.assertEqual(self.req(stream, "student", headers={"HTTP_RANGE": "bytes=0-2"})[2], fixture[:3])
        self.assertEqual(self.req(stream, "engineer")[0], 403)
        self.assertEqual(self.req(stream + "?download=1", "student")[0], 403)

        # An explicitly requested optimized copy is independent of the original playback path.
        with patch.object(server, "MEDIA_WORKER", True):
            self.post("admin", "queue-asset", {"id": asset})
        self.assertEqual(stored_asset()["storage"], "queued")
        self.assertTrue(stored_asset()["direct"])
        course = next(item for item in self.state("admin")["courses"] if item["id"] == course["id"])
        self.assertEqual(self.post("admin", "course", dict(course=course, publish=True))["status"], "已发布")

        (server.CONFIG/"rendered").mkdir(exist_ok=True)
        with closing(database(server.CONFIG/"academy.sqlite3")) as db:
            with patch("worker.encode_video", side_effect=ValueError("encoding fixture failure")) as encoder:
                self.assertTrue(process_one(db, server.CONFIG))
                self.assertEqual(encoder.call_count, 1)
            self.assertTrue(details(db, asset)["direct"])
            self.assertEqual(details(db, asset)["status"], "failed")
        self.assertEqual(self.req(stream, "student")[2], fixture)

        def rendered(source, output, progress):
            progress("standard-video")
            for quality in ("standard", "high"):
                (output/f"{quality}.mp4").write_bytes(b"compressed-fixture")
            return {"kind": "video", "quality": ["standard", "high"]}

        with patch.object(server, "MEDIA_WORKER", True):
            self.post("admin", "queue-asset", {"id": asset})
        with closing(database(server.CONFIG/"academy.sqlite3")) as db, patch("worker.encode_video", rendered):
            self.assertTrue(process_one(db, server.CONFIG))
        self.assertEqual(self.state("student")["renditions"][asset],
                         {"kind": "video", "quality": ["standard", "high"], "direct": True})
        self.assertEqual(self.req("/api/stream/"+asset+"/standard.mp4", "student")[2], b"compressed-fixture")
        self.assertEqual(self.req(stream, "student")[2], fixture)

        # Uploads from the previous version may already be waiting in the queue.
        with closing(database(server.CONFIG/"academy.sqlite3")) as db, db:
            previous = details(db, asset)
            previous.pop("direct")
            previous["status"] = "queued"
            save_details(db, asset, previous)
        with closing(database(server.CONFIG/"academy.sqlite3")) as db, \
                patch("worker.run", return_value=json.dumps(probe_output)), patch("worker.encode_video") as encoder:
            self.assertTrue(process_one(db, server.CONFIG))
            encoder.assert_not_called()
            self.assertEqual(details(db, asset)["status"], "direct")

        for mime, filename, changes in (
            ("video/mp4", "hevc.mp4", {"codec_name": "hevc"}),
            ("video/mp4", "high10.mp4", {"pix_fmt": "yuv420p10le"}),
            ("video/webm", "edited.webm", {"codec_name": "vp9"}),
        ):
            with self.subTest(mime=mime, filename=filename):
                probe = copy.deepcopy(probe_output)
                probe["streams"][0].update(changes)
                with patch.object(server, "MEDIA_WORKER", True), patch("worker.run", return_value=json.dumps(probe)):
                    status, _, raw = self.req("/api/upload", "admin", "POST", raw=fixture,
                                              headers={"HTTP_X_FILE_NAME": filename})
                self.assertEqual(status, 201)
                data = json.loads(raw)
                self.assertEqual(data["status"], "queued")
                course["chapters"][0]["asset"] = data["id"]
                course["id"] = "conversion-required"
                course.pop("revision", None)
                self.post("admin", "course", dict(course=course, publish=True), 409)
                with closing(database(server.CONFIG/"academy.sqlite3")) as db, patch("worker.encode_video", rendered):
                    self.assertTrue(process_one(db, server.CONFIG))
                    self.assertEqual(details(db, data["id"])["status"], "ready")

    def test_media_queue_and_scoped_renditions(self):
        from contextlib import closing
        from unittest.mock import patch
        from model import database
        from media import details, save_details
        from worker import process_one
        for account in ("admin","student","engineer"):
            self.login(account)
        self.assertEqual(self.req("/healthz")[0],200)
        self.assertEqual(self.req("/api/library","student")[0],403)
        with patch.object(server,"MEDIA_WORKER",True), patch("worker.pages_for_pdf",return_value=1):
            status,_,raw = self.req("/api/upload","admin","POST",raw=b"%PDF-1.7\nfixture",
                                    headers={"HTTP_X_FILE_NAME":"slides.pdf"})
        self.assertEqual(status,201)
        data=json.loads(raw)
        asset=data["id"]
        self.assertEqual(data["status"],"queued")
        c = dict(id="rendition-pdf",title="转换后的课件",intro="保留原件",author="陈思",
                 dept="解决方案部",category="产品方案",visible="解决方案部",
                 chapters=[dict(id="doc",kind="slides",title="PDF",asset=asset,slides=data["slides"])])
        self.post("admin","course",dict(course=c,publish=True),409)
        saved = self.post("admin","course",dict(course=c,publish=True,saveIfConverting=True))
        self.assertEqual(saved, {"ok":True, "status":"草稿", "conversion":"pending"})
        c = next(course for course in self.state("admin")["courses"] if course["id"] == c["id"])
        self.assertEqual(c["status"],"草稿")
        self.assertNotIn(c["id"], [item["id"] for item in self.state("student")["courses"]])
        with closing(database(server.CONFIG/"academy.sqlite3")) as db, db:
            save_details(db,asset,{**details(db,asset),"status":"failed","stage":"page-images"})
        saved = self.post("admin","course",dict(course=c,publish=True,saveIfConverting=True))
        self.assertEqual(saved["conversion"],"failed")
        self.assertEqual(saved["status"],"草稿")
        c = next(course for course in self.state("admin")["courses"] if course["id"] == c["id"])
        with patch.object(server,"MEDIA_WORKER",True):
            self.post("admin","queue-asset",{"id":asset})
        queued = next(item for item in json.loads(self.req("/api/library","admin")[2]) if item["id"]==asset)
        self.assertEqual((queued["storage"],queued["stage"]),("queued",None))
        (server.CONFIG/"rendered").mkdir(exist_ok=True)
        def rendered(source,mime,out,progress):
            progress("page-images")
            working = next(item for item in json.loads(self.req("/api/library","admin")[2]) if item["id"]==asset)
            self.assertEqual((working["storage"],working["stage"]),("working","page-images"))
            (out/"page-1.jpg").write_bytes(b"demo-jpeg")
            return dict(kind="slides",pages=1)
        with closing(database(server.CONFIG/"academy.sqlite3")) as db, patch("worker.render_slides",rendered):
            self.assertTrue(process_one(db,server.CONFIG))
        published = self.post("admin","course",dict(course=c,publish=True,saveIfConverting=True))
        self.assertEqual(published, {"ok":True, "status":"已发布", "conversion":None})
        self.assertEqual(self.req("/api/media/"+asset,"student")[0],403)
        self.assertEqual(self.req("/api/media/"+asset,"admin")[0],403)
        stream="/api/stream/"+asset+"/page-1.jpg"
        self.assertEqual(self.req(stream,"student")[2],b"demo-jpeg")
        self.assertEqual(self.req(stream,"engineer")[0],403)
        self.assertEqual(self.req(stream)[0],401)
        self.assertEqual(self.state("student")["renditions"][asset],dict(kind="slides",pages=1))
        self.assertTrue(any(it["id"]==asset and it["storage"]=="ready" and it["courses"] for it in
                            json.loads(self.req("/api/library","admin")[2])))
        self.assertEqual(json.loads(self.req("/api/resource?id="+asset,"admin")[2])["slides"],data["slides"])

        def interrupted(source, mime, out, progress):
            progress("page-images")
            queued = self.post("admin", "queue-asset", {"id": asset})
            self.assertTrue(queued["deferred"])
            (out/"page-1.jpg").write_bytes(b"stale")
            return dict(kind="slides", pages=1)

        with closing(database(server.CONFIG/"academy.sqlite3")) as db, db:
            current = details(db, asset)
            current.update(status="queued")
            current.pop("stage", None)
            save_details(db, asset, current)
        with closing(database(server.CONFIG/"academy.sqlite3")) as db, \
                patch("worker.render_slides", interrupted), patch.object(server, "MEDIA_WORKER", True):
            self.assertTrue(process_one(db, server.CONFIG))
            kept = details(db, asset)
            self.assertEqual(kept["status"], "queued")
            self.assertEqual(kept["generation"], 1)

    def test_library_share_attach_and_delete_unused(self):
        from unittest.mock import patch

        self.login("admin")
        self.login("author")
        with patch.object(server, "MEDIA_WORKER", True), patch("worker.pages_for_pdf", return_value=1):
            status, _, raw = self.req("/api/upload", "admin", "POST", raw=b"%PDF-1.7\nlibrary",
                                      headers={"HTTP_X_FILE_NAME": "shared.pdf"})
        self.assertEqual(status, 201)
        asset = json.loads(raw)["id"]
        self.assertTrue((server.CONFIG / "media" / asset).is_file())

        shared = next(item for item in json.loads(self.req("/api/library", "author")[2]) if item["id"] == asset)
        self.assertTrue(shared["attachable"])
        self.assertFalse(shared["deletable"])
        unused = next(item for item in json.loads(self.req("/api/library", "admin")[2]) if item["id"] == asset)
        self.assertTrue(unused["deletable"])
        chapter = json.loads(self.req("/api/resource?id=" + asset, "author")[2])
        self.assertEqual(chapter["asset"], asset)
        self.assertEqual(chapter["kind"], "slides")

        course = dict(
            id="library-share-course", title="引用资源库", intro="老师直接引用", author="周明",
            dept="研发中心", category="技术研发", visible="研发中心",
            chapters=[dict(id="doc", kind="slides", title="共享课件", asset=asset, slides=chapter["slides"])],
        )
        self.post("author", "course", dict(course=course, publish=False, saveIfConverting=True))
        linked = next(item for item in json.loads(self.req("/api/library", "admin")[2]) if item["id"] == asset)
        self.assertFalse(linked["deletable"])
        self.assertEqual(self.post("admin", "delete-asset", {"id": asset}, 409)["error"],
                         "仍有课程引用该资源，请先从课程中移除后再删除。")

        saved = next(item for item in self.state("author")["courses"] if item["id"] == course["id"])
        course = dict(saved, chapters=[], revision=saved["revision"])
        self.post("author", "course", dict(course=course, publish=False))
        self.assertEqual(self.post("admin", "delete-asset", {"id": asset}), {"ok": True})
        self.assertFalse((server.CONFIG / "media" / asset).exists())
        self.assertFalse(any(item["id"] == asset for item in json.loads(self.req("/api/library", "admin")[2])))

    def test_library_categories_rename_and_batch_delete(self):
        from unittest.mock import patch

        self.login("admin")
        self.login("author")
        self.login("student")
        self.assertEqual(self.req("/api/library-categories", "student")[0], 403)
        with patch.object(server, "MEDIA_WORKER", True), patch("worker.pages_for_pdf", return_value=1):
            shared = json.loads(self.req("/api/upload", "admin", "POST", raw=b"%PDF-1.7\nshared",
                                         headers={"HTTP_X_FILE_NAME": "shared.pdf"})[2])
            own = json.loads(self.req("/api/upload", "author", "POST", raw=b"%PDF-1.7\nown",
                                       headers={"HTTP_X_FILE_NAME": "own.pdf"})[2])
        self.assertEqual(self.post("author", "library-category", {"action": "create", "name": "课件"}, 403)["error"],
                         "仅全公司范围的培训管理员可以维护资源分类。")
        self.post("admin", "library-category", {"action": "create", "name": "课件"})
        self.post("admin", "library-category", {"action": "create", "name": "课件"}, 400)
        self.post("admin", "library-category", {"action": "create", "name": "一二三四五六七八九十一二三四五六七八九十一"}, 400)
        catalog = json.loads(self.req("/api/library-categories", "author")[2])
        self.assertFalse(catalog["canManage"])
        category = catalog["categories"][0]["id"]
        self.post("author", "library-categorize", {"id": shared["id"], "category": category})
        self.assertEqual(self.post("author", "library-rename", {"id": shared["id"], "filename": "手册"}, 403)["error"],
                         "仅上传者或全公司管理员可重命名资源。")
        self.post("admin", "library-rename", {"id": shared["id"], "filename": "手册"})
        listed = next(item for item in json.loads(self.req("/api/library", "author")[2]) if item["id"] == shared["id"])
        self.assertEqual(listed["filename"], "手册.pdf")
        self.assertEqual(listed["category"], category)
        self.assertEqual(listed["categoryName"], "课件")
        self.assertTrue(listed["ownerName"])
        self.post("admin", "library-category", {"action": "delete", "id": category})
        cleared = next(item for item in json.loads(self.req("/api/library", "admin")[2]) if item["id"] == shared["id"])
        self.assertIsNone(cleared["category"])
        self.assertEqual(cleared["categoryName"], "")

        chapter = json.loads(self.req("/api/resource?id=" + shared["id"], "author")[2])
        course = dict(
            id="library-batch-course", title="批量删除引用", intro="保留被引用的文件", author="周明",
            dept="研发中心", category="技术研发", visible="研发中心",
            chapters=[dict(id="doc", kind="slides", title="共享课件", asset=shared["id"], slides=chapter["slides"])],
        )
        self.post("author", "course", dict(course=course, publish=False, saveIfConverting=True))
        result = self.post("admin", "delete-assets", {"ids": [shared["id"], own["id"]]})
        self.assertEqual(result, {"deleted": 1, "skipped": 1})
        remaining = [item["id"] for item in json.loads(self.req("/api/library", "admin")[2])]
        self.assertIn(shared["id"], remaining)
        self.assertNotIn(own["id"], remaining)

if __name__=="__main__":unittest.main(verbosity=2)
