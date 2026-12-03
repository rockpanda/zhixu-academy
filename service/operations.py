"""Announcements, moderation, course review and settings."""
import json

from model import (ID, PUBLISH, SUPER, audit, catalog_names, course_row, dumps, grants_of, has,
                   is_super, notify, owns_scope, require, shared, today)

DEFAULT_SETTINGS = {
    "discussion": True,
    "ratings": True,
    "videoDownload": True,
    "threshold": 90,
    "dwell": 2,
    "reminderDays": [3, 1],
    "courseTrashRetentionDays": 0,
}


def operations_manager(user):
    return is_super(user) or any(
        PUBLISH in grant["permissions"] and grant["scope"] == "all" for grant in grants_of(user))


def text(value, maximum, label, optional=False):
    require(isinstance(value,str), f"{label}格式无效。")
    value = value.strip()
    require(len(value) <= maximum and (value or optional), f"请填写{label}，最多 {maximum} 字。")
    return value


def audience(db, value):
    require(value == "全公司" or value in catalog_names(db,"department"), "请选择有效可见范围。")
    return value


def stored_rows(db, table):
    return [dict(json.loads(row["body"]), id=row["id"], revision=row["revision"])
            for row in db.execute(f"SELECT * FROM {table} ORDER BY id DESC")]


def save_item(db, table, data, body):
    key = data.get("id", "")
    require(isinstance(key,str) and ID.fullmatch(key), "编号无效。")
    row = db.execute(f"SELECT * FROM {table} WHERE id=?",(key,)).fetchone()
    prior = json.loads(row["body"]) if row else None
    if row:
        require(data.get("revision") == row["revision"], "内容已更新，请刷新后再操作。",409)
        if body is None:
            db.execute(f"DELETE FROM {table} WHERE id=?",(key,))
        else:
            db.execute(f"UPDATE {table} SET body=?,revision=revision+1 WHERE id=?",(dumps(body),key))
    else:
        require(body is not None and not data.get("revision"), "内容已移除，请刷新。",409)
        db.execute(f"INSERT INTO {table}(id,body) VALUES(?,?)",(key,dumps(body)))
    return prior


def settings(db):
    row = db.execute("SELECT body,revision FROM site_settings WHERE id=1").fetchone()
    return {**DEFAULT_SETTINGS,**json.loads(row["body"]),"revision":row["revision"]} if row else dict(DEFAULT_SETTINGS, revision=1)


def save_site_settings(db, actor, data):
    require(is_super(actor), "仅超级管理员可以修改全站设置。", 403)
    current = settings(db)
    revision = current.pop("revision")
    require(type(data.get("revision")) is int and data["revision"] == revision,
            "设置已更新，请刷新后重试。", 409)
    body = dict(DEFAULT_SETTINGS)
    body["discussion"] = current.get("discussion", True)
    body["ratings"] = current.get("ratings", True)
    body["videoDownload"] = current.get("videoDownload", True)
    threshold = data.get("threshold", body["threshold"])
    dwell = data.get("dwell", body["dwell"])
    require(type(threshold) is int and 50 <= threshold <= 100, "完成阈值需为 50–100。")
    require(type(dwell) is int and 1 <= dwell <= 120, "课件停留秒数需为 1–120。")
    body["threshold"] = threshold
    body["dwell"] = dwell
    days = data.get("courseTrashRetentionDays", body["courseTrashRetentionDays"])
    require(type(days) is int and days in (0, 7, 30, 90), "请选择回收站保留天数。")
    body["courseTrashRetentionDays"] = days
    reminders = data.get("reminderDays", body["reminderDays"])
    require(isinstance(reminders, list) and 1 <= len(reminders) <= 5, "催办提前提醒天数无效。")
    cleaned = []
    for day in reminders:
        require(type(day) is int and 0 <= day <= 30, "催办天数需为 0–30。")
        cleaned.append(day)
    body["reminderDays"] = cleaned
    db.execute("""INSERT INTO site_settings(id,body,revision) VALUES(1,?,?)
                  ON CONFLICT(id) DO UPDATE SET body=excluded.body,revision=excluded.revision""",
               (dumps(body), revision + 1))
    audit(db, actor, "更新全站设置", "site_settings")
    return {"ok": True}


def announcements(db, user):
    rows = stored_rows(db,"announcements")
    return rows if operations_manager(user) else [
        item for item in rows if item["published"] and item["audience"] in ("全公司",user["dept"])
    ]


def sync_announcement_notices(db, user, items):
    visible = [item for item in items if item["published"] and item["audience"] in ("全公司", user["dept"])]
    if not visible:
        return
    received = {row["tag"].rsplit(":", 1)[0] for row in db.execute(
        "SELECT tag FROM notices WHERE person=? AND tag LIKE 'announcement:%'", (user["id"],))}
    for item in reversed(visible):
        prefix = f'announcement:{item["id"]}'
        if prefix in received:
            continue
        # The guarded insert rechecks the current audience and avoids duplicates across edits and refreshes.
        db.execute("""INSERT INTO notices(person,title,body,date,tag)
                      SELECT u.id,?,?,?,? FROM users u JOIN announcements a ON a.id=? AND a.revision=?
                      WHERE u.id=? AND u.status='active' AND ? IN ('全公司',u.dept)
                      AND NOT EXISTS (SELECT 1 FROM notices n WHERE n.person=u.id
                                      AND substr(n.tag,1,length(?))=?)""",
                   (item["title"], item["content"][:240], item["updated"], f'{prefix}:{item["revision"]}',
                    item["id"], item["revision"], user["id"], item["audience"], prefix + ":", prefix + ":"))


def save_announcement(db, user, data):
    require(operations_manager(user), "无权管理公告。", 403)
    removed = data.get("remove") is True
    body = None if removed else dict(
        title=text(data.get("title"),80,"公告标题"),
        content=text(data.get("content"),3000,"公告正文"),
        audience=audience(db,data.get("audience")),
        pinned=data.get("pinned") is True,
        published=data.get("published") is True,
        updated=today()
    )
    prior = save_item(db,"announcements",data,body)
    if body and body["published"] and (not prior or not prior["published"] or prior["audience"] != body["audience"]):
        for row in db.execute("SELECT id,dept FROM users WHERE status='active'").fetchall():
            if body["audience"] in ("全公司",row["dept"]):
                notify(db,row["id"],body["title"],body["content"][:240],
                       f'announcement:{data["id"]}:{(data.get("revision") or 0)+1}')
    audit(db,user,"删除公告" if removed else "保存公告", data["id"])


def can_moderate(user, course):
    return has(user,PUBLISH) and owns_scope(user,course)


def course_discussions(db, user, course):
    moderator = can_moderate(user, course)
    require(moderator or shared(user,course),"无权查看课程讨论。",403)
    conf = settings(db)
    rows = db.execute("""SELECT d.id,d.person,d.text,d.rating,d.state,d.created,d.reply,u.name
                         FROM discussions d JOIN users u ON u.id=d.person
                         WHERE d.course=? ORDER BY d.id DESC LIMIT 300""",(course["id"],))
    result = []
    for row in rows:
        if moderator or ((conf["ratings"] if row["rating"] is not None else conf["discussion"])
                         and (row["state"]=="approved" or row["person"] == user["id"])):
            item = dict(row)
            item["mine"] = item.pop("person")==user["id"]
            if item["state"] != "hidden" or moderator or item["mine"]:
                result.append(item)
    return dict(items=result,moderator=moderator,ratingEnabled=conf["ratings"],discussionEnabled=conf["discussion"])


def submit_discussion(db, user, data):
    _, course = course_row(db,data.get("course"))
    require(shared(user,course),"无权发表课程讨论。",403)
    rating = data.get("rating")
    conf = settings(db)
    require(conf["ratings" if rating is not None else "discussion"], "此功能已关闭。",403)
    message = text(data.get("text"),800,"内容",optional=rating is not None)
    if rating is None:
        db.execute("INSERT INTO discussions(course,person,text,created) VALUES(?,?,?,?)",
                   (course["id"],user["id"],message,today()))
    else:
        require(type(rating) is int and 1<=rating<=5, "请选择 1–5 星评分。")
        existing = db.execute("SELECT id FROM discussions WHERE course=? AND person=? AND rating IS NOT NULL",
                              (course["id"],user["id"])).fetchone()
        if existing:
            db.execute("UPDATE discussions SET text=?,rating=?,state='pending',created=? WHERE id=?",
                       (message,rating,today(),existing["id"]))
        else:
            db.execute("INSERT INTO discussions(course,person,text,rating,created) VALUES(?,?,?,?,?)",
                       (course["id"],user["id"],message,rating,today()))


def moderate(db, user, data):
    row = db.execute("SELECT id,course,person FROM discussions WHERE id=?",(data.get("id"),)).fetchone()
    require(row,"内容不存在。",404)
    _, course = course_row(db,row["course"])
    require(can_moderate(user,course),"无权审核该课程讨论。",403)
    state = data.get("state")
    require(state in ("approved","hidden"), "审核状态无效。")
    reply = text(data.get("reply",""),800,"回复",optional=True)
    db.execute("UPDATE discussions SET state=?,reply=? WHERE id=?",(state,reply,row["id"]))
    if state == "approved" and reply:
        notify(db,row["person"],"课程问答有新回复",f'{course["title"]} · {reply}')
    audit(db,user,"审核课程讨论",str(row["id"]))


def reject_course(db,user,data):
    row,course = course_row(db,data.get("id"))
    require(can_moderate(user,course),"无权审核该课程。",403)
    require(row["rev"] == data.get("revision"),"课程已更新，请刷新。",409)
    draft=json.loads(row["draft"]) if row["draft"] else course
    require(draft["status"]=="待审核","当前没有待审核版本。",409)
    draft.update(status="草稿",reviewNote=text(data.get("reason"),500,"退回原因"))
    column="draft" if row["draft"] else "body"
    db.execute(f"UPDATE courses SET {column}=?,rev=rev+1 WHERE id=?",(dumps(draft),course["id"]))
    notify(db,draft["owner"],"课程审核已退回",f'{draft["title"]} · {draft["reviewNote"]}')
    audit(db,user,"退回课程",course["id"])


def audit_rows(db, user, requested_page=""):
    require(is_super(user), "仅超级管理员可以查看操作日志。", 403)
    if not requested_page:
        return [dict(row) for row in db.execute("SELECT * FROM events ORDER BY id DESC LIMIT 300")]

    require(requested_page.isascii() and requested_page.isdecimal(), "页码无效。")
    page = int(requested_page)
    require(page >= 1, "页码无效。")
    page_size = 20
    db.execute("BEGIN")
    total = db.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    page = min(page, max(1, (total + page_size - 1) // page_size))
    rows = db.execute("SELECT * FROM events ORDER BY id DESC LIMIT ? OFFSET ?",
                      (page_size, (page - 1) * page_size))
    return {"items": [dict(row) for row in rows], "page": page, "pageSize": page_size, "total": total}
