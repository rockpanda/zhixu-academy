"""Reusable course packs for assigning onboarding tasks."""
import json

import task_assign
from model import ASSIGN, ID, audit, dumps, grants_of, has, require


def can_manage(actor):
    return any(grant["scope"] == "all" and ASSIGN in grant["permissions"] for grant in grants_of(actor))


def pack_row(db, key, *, lock=False):
    sql = "SELECT id,body,revision,archived FROM onboarding_packs WHERE id=?"
    return db.execute(sql + (" FOR UPDATE" if lock else ""), (key,)).fetchone()


def list_packs(db, actor):
    require(has(actor, ASSIGN), "无权查看入职包。", 403)
    manage = can_manage(actor)
    courses = task_assign.eligible_courses(db, actor)
    packs = []
    for row in db.execute("SELECT id,body,revision,archived FROM onboarding_packs ORDER BY id"):
        body = json.loads(row["body"])
        items = [dict(id=key, title=courses[key]["title"] if key in courses else title, available=key in courses)
                 for key, title in body["courses"].items()]
        usable = not row["archived"] and all(item["available"] for item in items)
        if manage or usable:
            packs.append(dict(id=row["id"], title=body["title"], days=body["days"], courses=items,
                              revision=row["revision"], archived=row["archived"], usable=usable))
    packs.sort(key=lambda pack: (pack["archived"], pack["title"], pack["id"]))
    return dict(canManage=manage, packs=packs)


def pack_key(data):
    key = data.get("id")
    require(isinstance(key, str) and ID.fullmatch(key), "入职包编号无效。")
    return key


def check_revision(row, data):
    rev = data.get("revision")
    require(type(rev) is int and rev == (row["revision"] if row else 0),
            "入职包已更新，请刷新后重试。", 409)


def save(db, actor, data):
    require(can_manage(actor), "仅有全公司指派权限的管理员可以维护入职包。", 403)
    key = pack_key(data)
    title, days = data.get("title"), data.get("days")
    require(isinstance(title, str) and 0 < len(title.strip()) <= 80, "入职包名称限 1–80 字。")
    require(type(days) is int and 1 <= days <= 365, "默认学习期限应为 1–365 天。")
    ids = task_assign.selection(data, "courses", task_assign.MAX_COURSES, 80, identifiers=True)
    require(ids, "请至少选择一门课程。")
    row = pack_row(db, key, lock=True)
    check_revision(row, data)
    require(not row or not row["archived"], "请先恢复已归档的入职包。", 409)
    courses = task_assign.eligible_courses(db, actor, ids)
    require(len(courses) == len(ids), "部分课程已下架、删除或超出指派范围。", 409)
    body = dumps(dict(title=title.strip(), days=days, courses={cid: courses[cid]["title"] for cid in ids}))
    if row:
        db.execute("UPDATE onboarding_packs SET body=?,revision=revision+1 WHERE id=?", (body, key))
    else:
        result = db.execute("INSERT INTO onboarding_packs(id,body) VALUES(?,?) ON CONFLICT DO NOTHING", (key, body))
        require(result.rowcount == 1, "入职包已存在，请刷新后重试。", 409)
    audit(db, actor, "编辑入职包" if row else "新增入职包", key)
    return {"ok": True}


def archive(db, actor, data):
    require(can_manage(actor), "仅有全公司指派权限的管理员可以维护入职包。", 403)
    key = pack_key(data)
    archived = data.get("archived")
    require(type(archived) is bool, "归档状态无效。")
    row = pack_row(db, key, lock=True)
    require(row, "入职包不存在。", 404)
    check_revision(row, data)
    if row["archived"] != archived:
        db.execute("UPDATE onboarding_packs SET archived=?,revision=revision+1 WHERE id=?", (archived, key))
        audit(db, actor, "归档入职包" if archived else "恢复入职包", key)
    return {"ok": True}


def assignment_source(db, config, *, lock=False):
    """Verify the chosen pack version and course set before planning any tasks."""
    key = config.get("pack")
    if key is None:
        return None
    row = pack_row(db, key, lock=lock)
    require(row and not row["archived"] and row["revision"] == config["packRevision"],
            "入职包已更新或归档，请重新打开入职包。", 409)
    body = json.loads(row["body"])
    require(config["courses"] == sorted(body["courses"]), "课程清单和入职包不一致，请重新选择。", 409)
    return dict(id=key, title=body["title"])
