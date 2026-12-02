"""SQLite storage and access rules for a pilot learning workspace."""
import base64
import datetime as dt
import hashlib
import hmac
import json
import math
import re
import secrets
import sqlite3
import time
import unicodedata
from pathlib import Path

SUPER = "超级管理员"

LOGIN_COPY_DEFAULTS = {
    "siteTitle": "知序学堂",
    "formTitle": "登录知序学堂",
    "message": "欢迎回来，开始今天的学习。",
}
TRAINER = "培训管理员"
GLOBAL = {SUPER, TRAINER}
AUDIT = "审计/领导只读"
DEPT = "部门管理员"
AUTHOR = "讲师/内容作者"
LEARNER = "学员"
EDIT = "course.edit"
PUBLISH = "course.publish"
ASSIGN = "task.assign"
REPORT = "report.view"
PERMISSIONS = (EDIT, PUBLISH, ASSIGN, REPORT)
ROLE_DEFAULTS = {
    SUPER: ("all", PERMISSIONS),
    TRAINER: ("all", PERMISSIONS),
    DEPT: ("department", PERMISSIONS),
    AUTHOR: ("own", (EDIT, REPORT)),
    LEARNER: ("own", ()),
    AUDIT: ("all", (REPORT,)),
}
DEPARTMENTS = ["解决方案部", "研发中心", "运营中心", "培训中心"]
CATEGORIES = ["技术研发", "通用能力", "产品方案", "运营管理"]
CATALOG_KINDS = ("category", "department", "tag")
ACCOUNTS = [
    ("admin", "林悦", "解决方案部", "超级管理员"),
    ("trainer", "陈思", "培训中心", "培训管理员"),
    ("manager", "顾言", "解决方案部", DEPT),
    ("author", "周明", "研发中心", AUTHOR),
    ("student", "赵一凡", "解决方案部", "学员"),
    ("engineer", "程远", "研发中心", "学员"),
    ("auditor", "沈远", "运营中心", AUDIT),
]
BASE = Path(__file__).resolve().parent
SEEDS = json.loads((BASE / "courses.json").read_text())
SAMPLE_MEDIA = {ch["src"]: ch for c in SEEDS for ch in c["chapters"] if "src" in ch}
COVER_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}
ID = re.compile(r"[a-zA-Z0-9_-]{1,80}\Z")
ASSET = re.compile(r"[0-9a-f-]{36}\Z")

class Problem(Exception):
    def __init__(self, status, msg):
        super().__init__(msg)
        self.status = status

def require(condition, msg, status=400):
    if not condition:
        raise Problem(status, msg)

def today():
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).date().isoformat()

def dumps(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)

PASSWORD_REQUIREMENTS = "密码至少 8 位，须包含大写字母、小写字母和特殊字符（如 !、@、#）。"


def password_error(password):
    if not isinstance(password, str):
        return "密码格式无效。"
    if len(password) > 128:
        return "密码最多支持 128 位。"
    if (len(password) < 8 or not any(ch.isupper() for ch in password)
            or not any(ch.islower() for ch in password)
            or not any(unicodedata.category(ch)[0] in ("P", "S") for ch in password)):
        return PASSWORD_REQUIREMENTS
    return None


def generate_password():
    while True:
        password = secrets.token_urlsafe(16)
        if password_error(password) is None:
            return password


def pw_hash(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 310000).hex()

def database(path):
    db = sqlite3.connect(path, timeout=15)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    return db

def initialize(path, demo=True, admin_password=None):
    db = database(path)
    credentials = []
    try:
        db.execute("PRAGMA journal_mode=WAL")
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users (id TEXT PRIMARY KEY,name TEXT,dept TEXT,role TEXT,salt TEXT,pw TEXT);
        CREATE TABLE IF NOT EXISTS role_policies (
            role TEXT PRIMARY KEY, scope TEXT NOT NULL, permissions TEXT NOT NULL,
            revision INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS login_copy (
            id INTEGER PRIMARY KEY CHECK (id=1),
            site_title TEXT NOT NULL,
            form_title TEXT NOT NULL,
            message TEXT NOT NULL,
            revision INTEGER NOT NULL,
            logo BLOB,
            logo_mime TEXT
        );
        CREATE TABLE IF NOT EXISTS sessions (token TEXT PRIMARY KEY,user TEXT REFERENCES users(id),expires REAL);
        CREATE TABLE IF NOT EXISTS throttle (key TEXT PRIMARY KEY,count INTEGER,expires REAL);
        CREATE TABLE IF NOT EXISTS courses (id TEXT PRIMARY KEY,body TEXT NOT NULL,draft TEXT,rev INTEGER NOT NULL DEFAULT 1);
        CREATE TABLE IF NOT EXISTS tasks (id TEXT PRIMARY KEY,body TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS records (person TEXT,course TEXT,chapter TEXT,body TEXT,PRIMARY KEY(person,course,chapter));
        CREATE TABLE IF NOT EXISTS personal (person TEXT,kind TEXT,key TEXT,value TEXT,PRIMARY KEY(person,kind,key));
        CREATE TABLE IF NOT EXISTS lesson_notes (
            id INTEGER PRIMARY KEY,
            person TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            course TEXT NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
            chapter TEXT NOT NULL,
            request_id TEXT NOT NULL,
            value TEXT NOT NULL,
            saved_at TEXT NOT NULL,
            UNIQUE(course,chapter,person,request_id)
        );
        CREATE INDEX IF NOT EXISTS lesson_notes_person ON lesson_notes(person,id DESC);
        CREATE TABLE IF NOT EXISTS notices (id INTEGER PRIMARY KEY,person TEXT,title TEXT,body TEXT,date TEXT,seen INTEGER DEFAULT 0,tag TEXT,UNIQUE(person,tag));
        CREATE TABLE IF NOT EXISTS assets (id TEXT PRIMARY KEY,owner TEXT,filename TEXT,type TEXT,size INTEGER);
        CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY,actor TEXT,action TEXT,object TEXT,created TEXT);
        CREATE TABLE IF NOT EXISTS catalog (
            kind TEXT NOT NULL, name TEXT NOT NULL, PRIMARY KEY(kind,name)
        );
        CREATE TABLE IF NOT EXISTS announcements (
            id TEXT PRIMARY KEY, body TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS discussions (
            id INTEGER PRIMARY KEY, course TEXT NOT NULL, person TEXT NOT NULL,
            text TEXT NOT NULL, rating INTEGER, state TEXT NOT NULL DEFAULT 'pending',
            created TEXT NOT NULL, reply TEXT NOT NULL DEFAULT '',
            FOREIGN KEY(course) REFERENCES courses(id), FOREIGN KEY(person) REFERENCES users(id)
        );
        CREATE UNIQUE INDEX IF NOT EXISTS review_once ON discussions(course,person) WHERE rating IS NOT NULL;
        CREATE INDEX IF NOT EXISTS course_discussions ON discussions(course,state);
        CREATE TABLE IF NOT EXISTS quizzes (
            course TEXT PRIMARY KEY REFERENCES courses(id), body TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS quiz_attempts (
            id TEXT PRIMARY KEY, person TEXT NOT NULL, course TEXT NOT NULL, quiz_revision INTEGER NOT NULL,
            score INTEGER NOT NULL, passed INTEGER NOT NULL, created TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS attempts_by_person ON quiz_attempts(person,course,quiz_revision);
        CREATE TABLE IF NOT EXISTS certificates (
            id TEXT PRIMARY KEY, person TEXT NOT NULL, course TEXT NOT NULL, name TEXT NOT NULL,
            title TEXT NOT NULL, issued TEXT NOT NULL, UNIQUE(person,course)
        );
        CREATE TABLE IF NOT EXISTS paths (
            id TEXT PRIMARY KEY, body TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS site_settings (
            id INTEGER PRIMARY KEY CHECK(id=1), body TEXT NOT NULL, revision INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS asset_details (
            asset TEXT PRIMARY KEY REFERENCES assets(id), body TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS live_sessions (
            id TEXT PRIMARY KEY, body TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS rewards (
            id TEXT PRIMARY KEY, body TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS points (
            person TEXT NOT NULL, reason TEXT NOT NULL, amount INTEGER NOT NULL,
            title TEXT NOT NULL, created TEXT NOT NULL, PRIMARY KEY(person,reason)
        );
        CREATE TABLE IF NOT EXISTS redemptions (
            id TEXT PRIMARY KEY, person TEXT NOT NULL, reward TEXT NOT NULL, title TEXT NOT NULL,
            cost INTEGER NOT NULL, state TEXT NOT NULL DEFAULT 'pending', date TEXT NOT NULL
        );
        """)
        db.execute("BEGIN IMMEDIATE")
        course_columns = {row["name"] for row in db.execute("PRAGMA table_info(courses)")}
        if "admin_pinned" not in course_columns:
            db.execute("ALTER TABLE courses ADD COLUMN admin_pinned INTEGER NOT NULL DEFAULT 0")
        if "deleted_at" not in course_columns:
            db.execute("ALTER TABLE courses ADD COLUMN deleted_at TEXT")
        logo_columns = {row["name"] for row in db.execute("PRAGMA table_info(login_copy)")}
        for column, kind in (("logo", "BLOB"), ("logo_mime", "TEXT")):
            if column not in logo_columns:
                db.execute(f"ALTER TABLE login_copy ADD COLUMN {column} {kind}")
        columns = {row["name"] for row in db.execute("PRAGMA table_info(users)")}
        if "status" not in columns:
            db.execute("ALTER TABLE users ADD COLUMN status TEXT NOT NULL DEFAULT 'active'")
        if "revision" not in columns:
            db.execute("ALTER TABLE users ADD COLUMN revision INTEGER NOT NULL DEFAULT 1")
        if not db.execute("SELECT 1 FROM users LIMIT 1").fetchone():
            for login, name, dept, role in ACCOUNTS if demo else ACCOUNTS[:1]:
                pw = (admin_password if login=="admin" else None) or generate_password()
                salt = secrets.token_hex(16)
                db.execute("INSERT INTO users(id,name,dept,role,salt,pw) VALUES(?,?,?,?,?,?)", (login,name,dept,role,salt,pw_hash(pw,salt)))
                if not (login == "admin" and admin_password):
                    credentials.append((login, name, role, pw))
            for item in SEEDS if demo else []:
                c = dict(item, owner="author" if item["id"]=="cloud" else "trainer",date=today())
                db.execute("INSERT INTO courses(id,body) VALUES(?,?)",(c["id"],dumps(c)))
            if demo:
                task = dict(id="pilot-intro", course="ops", people=["student","manager","admin"], due=(dt.date.fromisoformat(today())+dt.timedelta(days=7)).isoformat(), source="解决方案部", creator="manager", late=True)
                db.execute("INSERT INTO tasks VALUES(?,?)",(task["id"],dumps(task)))
                for person in task["people"]:
                    notify(db, person, "收到新的学习任务", "请在 "+task["due"]+" 前完成「云平台产品与方案入门」。")
        if db.execute("PRAGMA user_version").fetchone()[0] < 1:
            categories = set(CATEGORIES)
            departments = set() if catalog_names(db,"department") else set(DEPARTMENTS)
            departments.update(r[0] for r in db.execute("SELECT DISTINCT dept FROM users"))
            tags = set()
            for row in db.execute("SELECT body,draft FROM courses"):
                for body in filter(None,row):
                    course = json.loads(body)
                    categories.add(course["category"])
                    departments.update((course["dept"],course["visible"]))
                    tags.update(course.get("tags",[]))
            departments.discard("全公司")
            departments.discard("")
            categories.discard("")
            for kind, values in zip(CATALOG_KINDS,(categories,departments,tags)):
                db.executemany("INSERT OR IGNORE INTO catalog VALUES(?,?)", ((kind,v) for v in sorted(values)))
            db.execute("PRAGMA user_version=1")
        if db.execute("PRAGMA user_version").fetchone()[0] < 2:
            from media import repair_pptx_page_counts
            repair_pptx_page_counts(db, Path(path).parent / "media")
            db.execute("PRAGMA user_version=2")
        initialize_featured(db)
        db.commit()
    finally:
        db.close()
    return credentials

def initialize_featured(db):
    courses = [(row, json.loads(row["body"])) for row in db.execute("SELECT id,body,draft FROM courses")]
    if any("featured" in course for _, course in courses):
        return
    for row, course in courses:
        if row["id"] not in ("cloud", "ai", "team"):
            continue
        course["featured"] = True
        draft = json.loads(row["draft"]) if row["draft"] else None
        if draft is not None:
            draft["featured"] = True
        db.execute("UPDATE courses SET body=?,draft=? WHERE id=?",
                   (dumps(course),dumps(draft) if draft is not None else None,row["id"]))


def feature_course(db, actor, data):
    require(has(actor, PUBLISH), "无权设置精选课程。", 403)
    key = data.get("id")
    require(isinstance(key, str) and ID.fullmatch(key), "课程编号无效。")
    row, course = course_row(db, key)
    require(owns_scope(actor, course), "无权设置该课程为精选。", 403)
    require(course["status"] == "已发布", "请先发布课程再设置精选。", 409)
    selected = data.get("featured")
    require(type(selected) is bool, "精选状态无效。")
    require(type(data.get("revision")) is int and data["revision"] == row["rev"],
            "课程已更新，请刷新后重试。", 409)
    if bool(course.get("featured")) == selected:
        return {"ok": True}
    course["featured"] = selected
    draft = json.loads(row["draft"]) if row["draft"] else None
    if draft is not None:
        draft["featured"] = selected
    db.execute("UPDATE courses SET body=?,draft=?,rev=rev+1 WHERE id=?",
               (dumps(course),dumps(draft) if draft is not None else None,course["id"]))
    audit(db, actor, "设为精选" if selected else "取消精选", course["id"])
    return {"ok": True}


def notify(db, person, title, body, tag=None):
    db.execute("INSERT OR IGNORE INTO notices(person,title,body,date,tag) VALUES(?,?,?,?,?)",(person,title,body,today(),tag))

def catalog_names(db, kind):
    return [row[0] for row in db.execute("SELECT name FROM catalog WHERE kind=? ORDER BY name",(kind,))]

def catalog_manager(u, kind):
    return u["role"] == SUPER or (kind != "department" and u["scope"] == "all" and has(u, PUBLISH))

def audit(db,user,action,target):
    db.execute("INSERT INTO events(actor,action,object,created) VALUES(?,?,?,?)",(user["id"],action,target,dt.datetime.now(dt.timezone.utc).isoformat()))

def cover_matches(content, mime):
    if mime == "image/jpeg":
        return content.startswith(b"\xff\xd8\xff") and content.endswith(b"\xff\xd9")
    if mime == "image/png":
        return content.startswith(b"\x89PNG\r\n\x1a\n") and content[12:16] == b"IHDR"
    return content.startswith(b"RIFF") and content[8:16] in (b"WEBPVP8 ", b"WEBPVP8L", b"WEBPVP8X")

def login_copy(db):
    row = db.execute(
        "SELECT site_title AS siteTitle,form_title AS formTitle,message,revision,logo IS NOT NULL AS hasLogo FROM login_copy WHERE id=1"
    ).fetchone()
    return dict(row, hasLogo=bool(row["hasLogo"])) if row else dict(LOGIN_COPY_DEFAULTS, revision=0, hasLogo=False)


def save_login_copy(db, actor, data):
    require(actor["role"] == SUPER, "仅超级管理员可以修改登录页。", 403)
    current = login_copy(db)
    revision = data.get("revision")
    require(type(revision) is int and revision == current["revision"], "登录页文案已更新，请刷新后重试。", 409)
    copy = {}
    for key, label, limit in (
        ("siteTitle", "平台标题", 32),
        ("formTitle", "登录标题", 40),
        ("message", "登录提示或寄语", 160),
    ):
        value = data.get(key)
        require(isinstance(value, str) and 0 < len(value.strip()) <= limit and "\n" not in value and "\r" not in value,
                f"请填写{label}，限单行 1–{limit} 字。")
        copy[key] = value.strip()
    logo_action = data.get("logoAction", "keep")
    require(logo_action in ("keep", "upload", "reset"), "Logo 操作无效。")
    logo = mime = None
    if logo_action == "upload":
        mime, encoded = data.get("logoMime"), data.get("logoData")
        require(mime in COVER_TYPES.values(), "Logo 支持 PNG、JPG、WebP。")
        require(isinstance(encoded, str) and 0 < len(encoded) <= 4 * ((1024 * 1024 + 2) // 3),
                "Logo 文件不得超过 1 MB。")
        try:
            logo = base64.b64decode(encoded, validate=True)
        except ValueError:
            raise Problem(400, "Logo 图片数据无效。")
        require(0 < len(logo) <= 1024 * 1024 and cover_matches(logo, mime), "请上传有效且不超过 1 MB 的 Logo 图片。")
    db.execute("""
        INSERT INTO login_copy(id,site_title,form_title,message,revision) VALUES(1,?,?,?,?)
        ON CONFLICT(id) DO UPDATE SET site_title=excluded.site_title,form_title=excluded.form_title,
                                    message=excluded.message,revision=excluded.revision
    """, (copy["siteTitle"], copy["formTitle"], copy["message"], revision + 1))
    if logo_action != "keep":
        db.execute("UPDATE login_copy SET logo=?,logo_mime=? WHERE id=1", (logo,mime))
    audit(db, actor, "修改登录页设置", "login")
    return {"ok": True}


def shared(u, c):
    return c["status"]=="已发布" and c["visible"] in ("全公司",u["dept"])

def role_policy(db, role):
    scope, permissions = ROLE_DEFAULTS[role]
    if role != SUPER:
        row = db.execute("SELECT * FROM role_policies WHERE role=?", (role,)).fetchone()
        if row:
            return dict(role=role, scope=row["scope"], permissions=json.loads(row["permissions"]), revision=row["revision"])
    return dict(role=role, scope=scope, permissions=list(permissions), revision=1)

def has(u, permission):
    return permission in u["permissions"]

def course_scope(u, c):
    return (u["scope"] == "all"
            or (u["scope"] == "department" and u["dept"] == c["dept"])
            or (u["scope"] == "own" and u["id"] == c["owner"]))

def owns_scope(u, c):
    return allowed_editor(u) and course_scope(u, c)

def can_report(u,c):
    return has(u, REPORT) and (course_scope(u,c) or (u["scope"] == "department" and shared(u,c)))

def allowed_editor(u):
    return has(u, EDIT)

def course_row(db,key):
    r=db.execute("SELECT * FROM courses WHERE id=?",(key,)).fetchone()
    require(r and r["deleted_at"] is None,"课程不存在。",404)
    return r,json.loads(r["body"])

def people_scope(u,p):
    return u["scope"] != "department" or u["dept"] == p["dept"]

def can_assign_to(u, person):
    return people_scope(u, person) and (u["scope"] != "own" or u["id"] == person["id"])

def can_manage_task(u, task, roster):
    if not has(u, ASSIGN):
        return False
    if u["scope"] == "all":
        return True
    if u["scope"] == "department" and task["source"] != u["dept"]:
        return False
    if u["scope"] == "own" and task["creator"] != u["id"]:
        return False
    return all(p in roster and can_assign_to(u, roster[p]) for p in task["people"])

def local_id(u,p):
    return "me" if u["id"]==p else p

def completion(db,person,c,late,due):
    marks={r["chapter"]:json.loads(r["body"]) for r in db.execute("SELECT chapter,body FROM records WHERE person=? AND course=?",(person,c["id"]))}
    return bool(c["chapters"]) and all(marks.get(ch["id"],{}).get("done") and (late or marks[ch["id"]].get("completedAt",today())<=due) for ch in c["chapters"])

def snapshot(db,u,reminder_days=(1,3)):
    roster={r["id"]:dict(r) for r in db.execute(
        "SELECT id,name,dept,role,status,revision FROM users ORDER BY id"
    )}
    result=dict(role=u["role"],dataScope=u["scope"],permissions=u["permissions"],courses=[],edits={},
                records={},tasks=[],fav=[],notes={},notices=[],touch={},managedTasks=[],assignable=[],courseStats={})
    result["featuredConfigured"] = True
    if has(u,PUBLISH):
        result["deletedCourses"] = []
    if u["role"] == SUPER:
        result["accounts"] = list(roster.values())
        result["rolePolicies"] = [role_policy(db, role) for role in ROLE_DEFAULTS]
        result["loginCopy"] = login_copy(db)
        result["accountPassword"] = True
    if has(u, ASSIGN):
        result["assignable"] = [local_id(u, i) for i, p in roster.items()
                                if p["status"] == "active" and can_assign_to(u, p)]
    visible_courses={}
    for r in db.execute("SELECT * FROM courses ORDER BY rowid DESC"):
        c=json.loads(r["body"])
        manageable = has(u, PUBLISH) and owns_scope(u,c)
        if r["deleted_at"] is not None:
            if manageable:
                archived = {k:c[k] for k in ("id","title","dept","status")}
                result["deletedCourses"].append(dict(archived,owner=local_id(u,c["owner"]),
                                                     deletedAt=r["deleted_at"],revision=r["rev"]))
            continue
        learnable = shared(u,c)
        if not (learnable or owns_scope(u,c) or can_report(u,c)
                or (has(u, ASSIGN) and u["scope"] == "all" and c["status"] in ("已发布", "已下架"))):
            continue
        visible_courses[c["id"]]=c
        item=dict(c,owner=local_id(u,c["owner"]),revision=r["rev"])
        if learnable:
            item["recommendationPinned"] = bool(r["admin_pinned"])
        if manageable:
            item["managementPinned"] = bool(r["admin_pinned"])
        result["courses"].append(item)
        if r["draft"] and owns_scope(u,c):
            draft=json.loads(r["draft"])
            result["edits"][c["id"]]=dict(draft,owner=local_id(u,draft["owner"]),revision=r["rev"])
    included = {u["id"] if i == "me" else i for i in result["assignable"]}
    included.add(u["id"])
    managed_pairs = set()
    due=dt.date.fromisoformat(today())
    for r in db.execute("SELECT body FROM tasks ORDER BY rowid DESC"):
        t=json.loads(r["body"]); c=visible_courses.get(t["course"])
        if not c: continue
        managed = can_manage_task(u, t, roster)
        report = can_report(u,c)
        ids=[p for p in t["people"] if p in roster and (p==u["id"] or managed or (report and people_scope(u,roster[p])))]
        if not ids: continue
        if managed:
            result["managedTasks"].append(t["id"])
            managed_pairs.update((p, c["id"]) for p in ids)
        result["tasks"].append(dict(t,people=[local_id(u,p) for p in ids]))
        included.update(ids)
        left=(dt.date.fromisoformat(t["due"])-due).days
        if u["id"] in ids and left in reminder_days and not completion(db,u["id"],c,t["late"],t["due"]):
            notify(db,u["id"],"学习任务即将截止",c["title"]+" 将于 "+t["due"]+" 截止。",f'{t["id"]}:{t["due"]}:{left}')
    chapter_ids = {cid:{ch["id"] for ch in c["chapters"]} for cid,c in visible_courses.items()}
    aggregate = {}
    for r in db.execute("SELECT * FROM records"):
        c=visible_courses.get(r["course"]); person=r["person"]
        if not c or person not in roster or r["chapter"] not in chapter_ids[r["course"]]:
            continue
        m=json.loads(r["body"])
        if shared(u,c):
            done = aggregate.setdefault(c["id"], {}).setdefault(person, set())
            if m["done"]:
                done.add(r["chapter"])
        if c and person in roster and (u["id"]==person or (person,c["id"]) in managed_pairs
                                       or (can_report(u,c) and people_scope(u,roster[person]))):
            result["records"][":".join([local_id(u,person),c["id"],r["chapter"]])]=m
            if person==u["id"]:result["touch"][c["id"]]=max(result["touch"].get(c["id"],0),m.get("updated",0))
            included.add(person)
    result["courseStats"] = {
        cid:dict(started=len(people), finished=sum(chapter_ids[cid] == done for done in people.values()))
        for cid,people in aggregate.items()
    }
    notes = result["notes"]
    for r in db.execute("SELECT * FROM lesson_notes WHERE person=? ORDER BY id DESC", (u["id"],)):
        notes.setdefault(r["course"]+":"+r["chapter"], []).append(
            dict(id=r["id"], value=r["value"], savedAt=r["saved_at"]))
    legacy_notes, legacy_times = {}, {}
    for r in db.execute("SELECT * FROM personal WHERE person=?",(u["id"],)):
        if r["kind"]=="note" and r["value"].strip(): legacy_notes[r["key"]]=r["value"]
        if r["kind"]=="note-saved-at": legacy_times[r["key"]]=r["value"]
        if r["kind"]=="fav" and r["value"]=="1":result["fav"].append(r["key"])
    for key, value in legacy_notes.items():
        notes.setdefault(key, []).append(dict(id="legacy", value=value, savedAt=legacy_times.get(key)))
    result["notices"]=[dict(id=str(r["id"]),title=r["title"],body=r["body"],date=r["date"],read=bool(r["seen"])) for r in db.execute("SELECT * FROM notices WHERE person=? ORDER BY id DESC",(u["id"],))]
    members=[[local_id(u,i),p["name"],p["dept"]] for i,p in roster.items()
             if i in included or (has(u, REPORT) and u["scope"] != "own" and people_scope(u,p))]
    lists = {kind:catalog_names(db,kind) for kind in CATALOG_KINDS}
    result["catalogKinds"] = [kind for kind in CATALOG_KINDS if catalog_manager(u,kind)]
    return dict(user={k:u[k] for k in ("id","name","role","dept")},state=result,people=members,
                depts=lists["department"],subjects=lists["category"],tags=lists["tag"])

def validate_cover(db, user, asset, carried):
    require(isinstance(asset, str) and ASSET.fullmatch(asset), "封面资源编号无效。")
    row = db.execute("SELECT owner,type FROM assets WHERE id=?", (asset,)).fetchone()
    require(row and (row["owner"] == user["id"] or asset in carried), "不能引用该封面。", 403)
    require(row["type"] in COVER_TYPES.values(), "课程封面必须是图片。")
    return asset

def list_chapters(db,u,chapters,prior,carried_covers):
    from media import asset_index, details, reusable
    require(isinstance(chapters,list) and len(chapters)<=200,"章节数量无效。")
    result=[]; ids=set()
    carried={ch.get("asset") for c in prior for ch in c["chapters"]}
    carried_captions = {ch.get("captions") for c in prior for ch in c["chapters"]}
    indexed = None
    for ch in chapters:
        require(isinstance(ch,dict),"章节格式无效。")
        cid=ch.get("id");require(isinstance(cid,str) and ID.fullmatch(cid) and cid not in ids,"章节编号重复或无效。");ids.add(cid)
        label=str(ch.get("title","")).strip();require(0<len(label)<=100,"请填写章节名称。")
        kind=ch.get("kind");require(kind in ("video","slides"),"未知课件类型。")
        item=dict(id=cid,title=label,kind=kind)
        asset=ch.get("asset")
        meta = {}
        if asset:
            rec=db.execute("SELECT * FROM assets WHERE id=?",(asset,)).fetchone()
            if indexed is None:
                indexed = asset_index(db,u)
            require(rec and (asset in carried or reusable(u,rec,indexed)),"不能引用该上传文件。",403)
            require(rec["type"] != "text/vtt" and rec["type"] not in COVER_TYPES.values()
                    and (rec["type"].startswith("video/"))==(kind=="video"),"文件类型与章节不符。")
            meta = details(db,asset)
            item.update(asset=asset,filename=rec["filename"])
        if kind=="video":
            src=ch.get("src")
            if not asset:require(src in SAMPLE_MEDIA,"视频资源尚未准备就绪。");item["src"]=src
            duration=float(meta.get("duration",ch.get("duration",0)));require(math.isfinite(duration) and 0<duration<86400,"视频时长无效。")
            item["duration"]=duration if asset else SAMPLE_MEDIA[src]["duration"]
            if ch.get("poster"):
                item["poster"] = validate_cover(db, u, ch["poster"], carried_covers)
            if ch.get("captions"):
                cap = db.execute("SELECT * FROM assets WHERE id=?",(ch["captions"],)).fetchone()
                require(cap and cap["type"]=="text/vtt" and
                        (cap["owner"]==u["id"] or cap["id"] in carried_captions),
                        "无权引用该字幕。",403)
                item["captions"] = cap["id"]
        else:
            slides=meta.get("slides",ch.get("slides"));require(isinstance(slides,list) and 0<len(slides)<=1000,"课件页数无效。")
            require(all(isinstance(p,list) and len(p)>0 and all(isinstance(s,str) for s in p) for p in slides),"课件页面格式无效。")
            item["slides"]=slides
            images=meta.get("pptImages",ch.get("pptImages"))
            if asset and images is not None:
                require(isinstance(images,list) and len(images)==len(slides)
                        and all(type(n) is int and 0<=n<=3 for n in images),"PPT 图片页信息无效。")
                item["pptImages"]=images
        result.append(item)
    return result

def save_course(db,u,v):
    from media import details, has_pptx_preview
    require(allowed_editor(u),"当前账号没有课程编辑权限。",403)
    raw=v.get("course",{});key=raw.get("id","");require(ID.fullmatch(key),"课程编号无效。")
    r=db.execute("SELECT * FROM courses WHERE id=?",(key,)).fetchone()
    require(not r or r["deleted_at"] is None, "课程已移入回收站，请先恢复。", 409)
    prior=[json.loads(r["body"])] if r else []
    if r and r["draft"]:prior.append(json.loads(r["draft"]))
    if r:
        require(owns_scope(u,prior[0]),"无权编辑此课程。",403)
        require(raw.get("revision")==r["rev"],"课程已被其他人更新，请重新打开后编辑。",409)
    else:require(not raw.get("revision"),"课程版本无效。",409)
    publish=v.get("publish") is True
    d={k:str(raw.get(k,"")).strip() for k in ("title","category","author","dept","intro","visible","art")}
    require(0<len(d["title"])<=60 and len(d["intro"])<=600 and len(d["author"])<=30,"课程名称、简介或讲师信息无效。")
    departments=set(catalog_names(db,"department"))
    require(d["category"] in catalog_names(db,"category"),"请选择已维护的课程分类。")
    tags = raw.get("tags", [])
    require(isinstance(tags,list) and len(tags)<=10 and all(isinstance(t,str) for t in tags),
            "请最多选择 10 个课程标签。")
    require(set(tags) <= set(catalog_names(db,"tag")), "课程标签不存在，请刷新后重选。")
    own_existing_dept = r and u["scope"] == "own" and d["dept"] == prior[0]["dept"]
    require(d["dept"] in departments and (u["scope"] == "all" or d["dept"]==u["dept"] or own_existing_dept),"发布部门不在权限范围内。",403)
    require(d["visible"] in departments|{"全公司"},"课程可见范围无效。")
    d["threshold"]=int(raw.get("threshold",90));d["dwell"]=int(raw.get("dwell",2))
    require(1<=d["threshold"]<=100 and 1<=d["dwell"]<=3600,"完成条件无效。")
    carried_covers = {c.get("cover") for c in prior}
    carried_covers.update(ch.get("poster") for c in prior for ch in c["chapters"])
    chapters=list_chapters(db,u,raw.get("chapters",[]),prior,carried_covers)
    if raw.get("cover"):
        d["cover"] = validate_cover(db, u, raw["cover"], carried_covers)
    require(not publish or (chapters and d["intro"] and d["author"]),"发布前请补齐课程信息与章节。")
    media_info = (details(db, asset) for asset in {ch["asset"] for ch in chapters if ch.get("asset")})
    states = {item.get("status") for item in media_info if not item.get("direct") and not has_pptx_preview(item)}
    conversion = "failed" if "failed" in states else "pending" if states & {"queued", "working"} else None
    if publish and conversion:
        require(v.get("saveIfConverting") is True,
                "请到资源库确认课件转换完成后再发布。",409)
        publish = False
    status=("已发布" if has(u, PUBLISH) else "待审核") if publish else "草稿"
    d["tags"] = list(dict.fromkeys(tags))
    d["featured"] = raw.get("featured") is True if has(u, PUBLISH) else bool(prior and prior[0].get("featured"))
    d.update(id=key,owner=prior[0]["owner"] if r else u["id"],status=status,download=bool(raw.get("download")),date=today(),chapters=chapters,version=(prior[0].get("version",0) if r else 0)+int(status=="已发布"))
    if r and prior[0]["status"] in ("已发布", "已下架") and status != "已发布":
        db.execute("UPDATE courses SET draft=?, rev=rev+1 WHERE id=?",(dumps(d),key))
    elif r:
        db.execute("UPDATE courses SET body=?,draft=NULL,rev=rev+1 WHERE id=?",(dumps(d),key))
    else:
        db.execute("INSERT INTO courses(id,body) VALUES(?,?)",(key,dumps(d)))
    audit(db,u,status,key)
    if r and status == "已发布":
        recipients = {x[0] for x in db.execute("SELECT DISTINCT person FROM records WHERE course=?",(key,))}
        recipients.update(x[0] for x in db.execute("SELECT person FROM personal WHERE kind='fav' AND key=? AND value='1'",(key,)))
        for task in db.execute("SELECT body FROM tasks"):
            item = json.loads(task[0])
            if item["course"] == key:
                recipients.update(item["people"])
        for who in db.execute("SELECT id,dept FROM users WHERE status='active'"):
            if who["id"] in recipients and who["id"] != u["id"] and shared(who,d):
                notify(db,who["id"],"课程已更新",d["title"],f'course:{key}:{d["version"]}')

    return {"ok": True, "status": status, "conversion": conversion}

def progress(db,u,v):
    _,c=course_row(db,v.get("course"));require(shared(u,c),"课程当前不可学习。",403)
    ch=next((x for x in c["chapters"] if x["id"]==v.get("chapter")),None);require(ch,"章节不存在。",404)
    require(v.get("version")==c.get("version"),"课程版本已更新，请刷新页面。",409)
    key=(u["id"],c["id"],ch["id"])
    row=db.execute("SELECT body FROM records WHERE person=? AND course=? AND chapter=?",key).fetchone()
    old=json.loads(row[0]) if row else {}; sent=v.get("record",{})
    def number(value,upper):
        n=float(value);require(math.isfinite(n),"学习进度值无效。");return min(upper,max(0,n))
    out=dict(old);out["updated"]=time.time()
    out["seconds"]=max(old.get("seconds",0),number(sent.get("seconds",0),8640000))
    if ch["kind"]=="video":
        length=ch["duration"];intervals=sent.get("ranges",[]);require(isinstance(intervals,list) and len(intervals)<=4096,"学习片段过多。")
        merged=[]
        raw=list(old.get("ranges",[]))
        for a,b in intervals:
            a,b=number(a,length),number(b,length)
            if b>a:raw.append([a,b])
        for a,b in sorted(raw):
            if merged and a<=merged[-1][1]+0.05:merged[-1][1]=max(b,merged[-1][1])
            else:merged.append([a,b])
        out.update(position=number(sent.get("position",0),length),duration=length,ranges=merged)
        done=sum(b-a for a,b in merged)>=length*c["threshold"]/100
    else:
        count=len(ch["slides"]);times=sent.get("times",[]);require(isinstance(times,list) and len(times)<=count,"页码无效。")
        oldtimes=old.get("times",[])
        out["times"]=[max(oldtimes[i] if i<len(oldtimes) else 0,number(times[i] or 0,8640000) if i<len(times) else 0) for i in range(count)]
        out["page"]=int(number(sent.get("page",0),count-1))
        done=all(t>=c["dwell"] for t in out["times"])
    out["done"]=bool(old.get("done") or done)
    if out["done"]:out.setdefault("completedAt",today())
    db.execute("INSERT OR REPLACE INTO records VALUES(?,?,?,?)",key+(dumps(out),))
    return out

def import_users(db, source):
    """Apply a validated CSV atomically. Existing passwords are preserved."""
    import csv
    with source.open(encoding="utf-8-sig",newline="") as fp:
        reader=csv.DictReader(fp)
        require(set(reader.fieldnames or [])=={"账号","姓名","部门","角色"},"CSV 表头必须为 账号,姓名,部门,角色。")
        rows=list(reader)
    require(0<len(rows)<=10000,"请一次导入 1 至 10000 个账号。")
    seen=set();creds=[];updated=0
    for lineno,row in enumerate(rows,2):
        account,name,dept,role=[(row.get(k) or "").strip() for k in ("账号","姓名","部门","角色")]
        require(ID.fullmatch(account) and account!="me" and account not in seen,f"第 {lineno} 行账号无效或重复。")
        require(0<len(name)<=30 and 0<len(dept)<=40 and dept!="全公司" and role in ROLE_DEFAULTS,f"第 {lineno} 行姓名、部门或角色无效。")
        seen.add(account)
        db.execute("INSERT OR IGNORE INTO catalog VALUES('department',?)",(dept,))
        old=db.execute("SELECT * FROM users WHERE id=?",(account,)).fetchone()
        if old:
            if (old["name"],old["dept"],old["role"])!=(name,dept,role):
                db.execute("UPDATE users SET name=?,dept=?,role=?,revision=revision+1 WHERE id=?",(name,dept,role,account))
                db.execute("DELETE FROM sessions WHERE user=?",(account,));updated+=1
        else:
            pw,salt=generate_password(),secrets.token_hex(16)
            db.execute("INSERT INTO users(id,name,dept,role,salt,pw) VALUES(?,?,?,?,?,?)",(account,name,dept,role,salt,pw_hash(pw,salt)))
            creds.append((account,name,role,pw))
    require(db.execute("SELECT 1 FROM users WHERE role=? AND status='active' LIMIT 1",(SUPER,)).fetchone(),"至少需要保留一名启用的超级管理员。")
    return creds,updated
