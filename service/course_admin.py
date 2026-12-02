"""Course ordering, recycle bin and retention rules."""
import datetime as dt
import json

from model import ID, PUBLISH, SUPER, audit, course_row, dumps, has, owns_scope, require, save_course
from operations import settings


def publish_reviewed_course(db, actor, data):
    key = data.get("id")
    require(isinstance(key, str) and ID.fullmatch(key), "课程编号无效。")
    row, course = course_row(db, key)
    require(has(actor, PUBLISH) and owns_scope(actor, course), "无权发布该课程。", 403)
    revision = data.get("revision")
    require(type(revision) is int and row["rev"] == revision, "课程已更新，请刷新后重试。", 409)
    pending = json.loads(row["draft"]) if row["draft"] else course
    require(pending["status"] == "待审核", "当前没有待审核版本。", 409)
    return save_course(db, actor, {"course": dict(pending, revision=revision), "publish": True})


def organize_courses(db, actor, data):
    require(has(actor, PUBLISH), "无权管理课程置顶或回收站。", 403)
    operation = data.get("operation")
    require(operation in ("pin", "unpin", "delete", "restore", "purge"), "课程操作无效。")
    if operation == "purge":
        require(actor["role"] == SUPER, "仅超级管理员可以永久删除课程。", 403)
        require(data.get("confirm") is True, "请确认永久删除。")
    items = data.get("items")
    require(isinstance(items, list) and len(items) == 1, "每次只能操作一门课程。")
    item = items[0]
    require(isinstance(item, dict), "课程格式无效。")
    key, revision = item.get("id"), item.get("revision")
    require(isinstance(key, str) and ID.fullmatch(key) and type(revision) is int, "课程编号或版本无效。")
    row = db.execute("SELECT * FROM courses WHERE id=?", (key,)).fetchone()
    require(row, "课程不存在。", 404)
    require(owns_scope(actor, json.loads(row["body"])), "课程超出管理范围。", 403)
    require(row["rev"] == revision, "课程已更新，请刷新后重试。", 409)
    require(bool(row["deleted_at"]) == (operation in ("restore", "purge")),
            "课程已移入或移出回收站，请刷新后重试。", 409)

    if operation == "purge":
        purge_course(db, actor, key, "永久删除课程")
        return {"ok": True}

    if operation in ("pin", "unpin"):
        column = "admin_pinned"
        value = int(operation == "pin")
    else:
        column = "deleted_at"
        value = dt.datetime.now(dt.timezone.utc).isoformat() if operation == "delete" else None
    label = {"pin": "课程置顶", "unpin": "取消课程置顶", "delete": "删除课程", "restore": "恢复课程"}[operation]
    if row[column] != value:
        db.execute(f"UPDATE courses SET {column}=?,rev=rev+1 WHERE id=?", (value, row["id"]))
        audit(db, actor, label, row["id"])
    return {"ok": True}


def purge_course(db, actor, key, action):
    for table in ("records", "quiz_attempts", "certificates", "discussions", "quizzes"):
        db.execute(f"DELETE FROM {table} WHERE course=?", (key,))
    db.execute("DELETE FROM tasks WHERE json_extract(body, '$.course')=?", (key,))
    prefix = key + ":"
    db.execute("""DELETE FROM personal WHERE (kind='fav' AND key=?)
                  OR (kind IN ('note','note-saved-at') AND substr(key,1,length(?))=?)""", (key, prefix, prefix))
    db.execute("DELETE FROM courses WHERE id=?", (key,))
    audit(db, actor, action, key)


def save_trash_retention(db, actor, data):
    require(actor["role"] == SUPER, "仅超级管理员可以设置自动清理。", 403)
    days = data.get("days")
    require(type(days) is int and days in (0, 7, 30, 90), "请选择保留天数。")
    config = settings(db)
    revision = config.pop("revision")
    require(type(data.get("revision")) is int and data["revision"] == revision,
            "设置已更新，请刷新后重试。", 409)
    config["courseTrashRetentionDays"] = days
    db.execute("""INSERT INTO site_settings(id,body,revision) VALUES(1,?,?)
                  ON CONFLICT(id) DO UPDATE SET body=excluded.body,revision=excluded.revision""",
               (dumps(config), revision + 1))
    audit(db, actor, "设置课程回收站保留期限", str(days))
    return {"ok": True}


def purge_expired_courses(db, now=None):
    with db:
        db.execute("BEGIN IMMEDIATE")
        days = settings(db)["courseTrashRetentionDays"]
        if not days:
            return 0
        cutoff = (now or dt.datetime.now(dt.timezone.utc)) - dt.timedelta(days=days)
        courses = db.execute("SELECT id FROM courses WHERE deleted_at<=?", (cutoff.isoformat(),)).fetchall()
        for course in courses:
            purge_course(db, {"id": "系统"}, course["id"], "自动永久删除课程")
        return len(courses)
