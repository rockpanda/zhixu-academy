"""Managed course metadata shared by the editor, catalog and permissions."""
import json
import psycopg

from model import CATALOG_KINDS, audit, catalog_manager, catalog_names, dumps, require


def catalog_command(db, actor, data):
    kind = data.get("kind")
    require(kind in CATALOG_KINDS, "设置类型无效。")
    require(catalog_manager(actor, kind), "无权管理此项设置。", 403)
    action = data.get("action")
    require(action in ("create", "rename", "delete"), "设置操作无效。")
    old = data.get("old", "")
    name = data.get("name", "")
    require(isinstance(old,str) and isinstance(name,str), "名称格式无效。")
    name = name.strip()
    if action != "delete":
        require(0 < len(name) <= 40 and name != "全公司", "名称须为 1–40 字，且不能使用「全公司」。")
    if action == "create":
        insert_entry(db, kind, name)
    else:
        present = catalog_names(db, kind)
        require(old in present, "该数据已变更，请刷新。", 409)
        if action == "rename":
            if old == name:
                return {"ok": True}
            insert_entry(db, kind, name)
        else:
            require(kind == "tag" or len(present) > 1, "请至少保留一项。")
            used = catalog_references(db, kind, old)
            require(not used, reference_message(used), 409)
        update_references(db, kind, old, name if action == "rename" else None)
        db.execute("DELETE FROM catalog WHERE kind=? AND name=?", (kind, old))
    audit(db, actor, {"create":"新增","rename":"改名","delete":"删除"}[action]+"分类与标签",
          f"{kind}/{old or name}")
    return {"ok": True}


def insert_entry(db, kind, name):
    try:
        db.execute("INSERT INTO catalog VALUES(?,?)", (kind,name))
    except Exception as err:
        if "unique" in str(err).lower() or "duplicate" in str(err).lower():
            require(False,"名称已存在。",409)
        raise


def reference_message(items):
    shown = [f"{item['label']}（{item['detail']}）" for item in items[:8]]
    extra = len(items) - len(shown)
    tail = f"，另有 {extra} 项" if extra else ""
    return "仍被以下内容引用：" + "、".join(shown) + tail + "。请先调整后再删除。"


def catalog_references(db, kind, name):
    require(kind in CATALOG_KINDS, "设置类型无效。")
    found = []
    titles = {}

    def add(label, detail):
        found.append({"label": label, "detail": detail})

    course_fields = ("dept", "visible") if kind == "department" else ("category",) if kind == "category" else ()
    for row in db.execute("SELECT id,body,draft,deleted_at FROM courses").fetchall():
        body = json.loads(row["body"])
        draft = json.loads(row["draft"]) if row["draft"] else None
        titles[row["id"]] = body.get("title") or row["id"]
        places = []

        def hit(item, where):
            if item is None:
                return
            matched = name in item.get("tags", ()) if kind == "tag" else any(item.get(key) == name for key in course_fields)
            if matched and where not in places:
                places.append(where)

        hit(body, body.get("status") or "课程")
        hit(draft, "草稿")
        if not places:
            continue
        detail = "回收站" if row["deleted_at"] else "、".join(places)
        add(titles[row["id"]], detail)
    if kind == "department":
        for row in db.execute(
                "SELECT id,name,status FROM users WHERE dept=? AND status!='removed' ORDER BY name", (name,)).fetchall():
            state = "已停用账号" if row["status"] == "disabled" else "账号"
            add(row["name"], f"{state} · {row['id']}")
        for row in db.execute("SELECT id,body FROM tasks").fetchall():
            item = json.loads(row["body"])
            if item.get("source") == name:
                add(titles.get(item.get("course"), item.get("course") or row["id"]), "学习任务")
        for table, label in (("announcements", "公告"), ("live_sessions", "直播")):
            for row in db.execute(f"SELECT id,body FROM {table}").fetchall():
                item = json.loads(row["body"])
                if item.get("audience") == name:
                    add(item.get("title") or row["id"], label)
    return found


def update_references(db, kind, old, new):
    def update(item, fields):
        changed = False
        for key in fields:
            if item.get(key) == old:
                require(new is not None, "该项仍被引用，请先调整引用数据。", 409)
                item[key] = new
                changed = True
        if kind=="tag" and old in item.get("tags", ()):
            require(new is not None, "该标签仍被课程引用。", 409)
            item["tags"] = [new if t == old else t for t in item["tags"]]
            changed = True
        return changed

    course_fields = ("dept", "visible") if kind=="department" else ("category",) if kind=="category" else ()
    for row in db.execute("SELECT id,body,draft FROM courses").fetchall():
        body = json.loads(row["body"])
        draft = json.loads(row["draft"]) if row["draft"] else None
        changed = update(body, course_fields)
        if draft is not None:
            changed = update(draft, course_fields) or changed
        if changed:
            db.execute("UPDATE courses SET body=?,draft=?,rev=rev+1 WHERE id=?",
                       (dumps(body),dumps(draft) if draft is not None else None,row["id"]))
    if kind == "department":
        if db.execute("SELECT 1 FROM users WHERE dept=? AND status!='removed' LIMIT 1", (old,)).fetchone():
            require(new is not None, "该部门仍有账号，调整归属后才能删除。", 409)
            db.execute("UPDATE users SET dept=?,revision=revision+1 WHERE dept=? AND status!='removed'", (new,old))
        if new is None:
            fallback = next((item for item in catalog_names(db, "department") if item != old), None)
            if fallback:
                db.execute("UPDATE users SET dept=? WHERE dept=? AND status='removed'", (fallback, old))
        for table, fields in (("tasks",("source",)),("announcements",("audience",)),("live_sessions",("audience",))):
            for row in db.execute(f"SELECT id,body FROM {table}").fetchall():
                item = json.loads(row["body"])
                if update(item, fields):
                    revision = ",revision=revision+1" if table != "tasks" else ""
                    db.execute(f"UPDATE {table} SET body=?{revision} WHERE id=?", (dumps(item),row["id"]))
