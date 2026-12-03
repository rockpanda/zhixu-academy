"""Learning path MVP: ordered course tracks."""
import json

from model import (ID, PUBLISH, TRAINER, SUPER, audit, catalog_names, dumps, grants_of, require,
                   today, user_roles)


def can_manage_paths(user):
    roles = user_roles(user)
    return SUPER in roles or TRAINER in roles or any(
        PUBLISH in grant["permissions"] and grant["scope"] == "all" for grant in grants_of(user))


def _text(value, maximum, label, optional=False):
    require(isinstance(value, str), f"{label}格式无效。")
    value = value.strip()
    require(len(value) <= maximum and (value or optional), f"请填写{label}，最多 {maximum} 字。")
    return value


def _audience(db, value):
    require(value == "全公司" or value in catalog_names(db, "department"), "请选择有效可见范围。")
    return value


def _course_ids(db, values):
    require(isinstance(values, list) and 1 <= len(values) <= 40, "请选择 1 至 40 门课程。")
    ids = []
    seen = set()
    for item in values:
        require(isinstance(item, str) and ID.fullmatch(item), "课程编号无效。")
        require(item not in seen, "学习路径中存在重复课程。")
        row = db.execute("SELECT body FROM courses WHERE id=? AND deleted_at IS NULL", (item,)).fetchone()
        require(row, f"课程 {item} 不存在。", 404)
        course = json.loads(row["body"])
        require(course.get("status") == "已发布", f"课程「{course.get('title', item)}」尚未发布。")
        seen.add(item)
        ids.append(item)
    return ids


def stored(db):
    return [
        dict(json.loads(row["body"]), id=row["id"], revision=row["revision"])
        for row in db.execute("SELECT * FROM paths ORDER BY id")
    ]


def visible_paths(db, user):
    rows = stored(db)
    if can_manage_paths(user):
        return rows
    return [
        item for item in rows
        if item.get("published") and item.get("audience") in ("全公司", user["dept"])
    ]


def save_path(db, user, data):
    require(can_manage_paths(user), "无权管理学习路径。", 403)
    key = data.get("id", "")
    require(isinstance(key, str) and ID.fullmatch(key), "编号无效。")
    remove = bool(data.get("remove"))
    row = db.execute("SELECT * FROM paths WHERE id=?", (key,)).fetchone()
    if remove:
        require(row, "学习路径不存在。", 404)
        require(data.get("revision") == row["revision"], "内容已更新，请刷新后再操作。", 409)
        db.execute("DELETE FROM paths WHERE id=?", (key,))
        audit(db, user, "删除学习路径", key)
        return {"ok": True}
    body = {
        "title": _text(data.get("title", ""), 80, "路径名称"),
        "intro": _text(data.get("intro", ""), 500, "路径简介", optional=True),
        "audience": _audience(db, data.get("audience", "全公司")),
        "published": bool(data.get("published")),
        "courseIds": _course_ids(db, data.get("courseIds") or data.get("courses") or []),
        "updated": today(),
        "owner": user["id"],
    }
    if row:
        require(data.get("revision") == row["revision"], "内容已更新，请刷新后再操作。", 409)
        db.execute("UPDATE paths SET body=?,revision=revision+1 WHERE id=?", (dumps(body), key))
    else:
        require(not data.get("revision"), "内容已移除，请刷新。", 409)
        db.execute("INSERT INTO paths(id,body,revision) VALUES(?,?,1)", (key, dumps(body)))
    audit(db, user, "保存学习路径", key)
    return {"ok": True}
