"""Task detail, roster export and lifecycle operations."""
import json
from datetime import date, datetime, timezone

import wechat
from model import (
    audit, can_manage_task, dumps, notify, require, shared, task_completed,
    task_open, task_quiz_passes, today,
)
from operations import settings
from report_export import workbook_bytes

STATES = {"done": "已完成", "started": "进行中", "new": "未开始"}


def read_task(db, key, *, lock=False):
    query = "SELECT body FROM tasks WHERE id=?"
    if lock:
        query += " FOR UPDATE"
    row = db.execute(query, (key,)).fetchone()
    require(row, "任务不存在。", 404)
    return json.loads(row["body"])


def managed_context(db, actor, key, *, lock=False):
    task = read_task(db, key, lock=lock)
    people = task["people"]
    roster = {row["id"]: row for row in db.execute(
        "SELECT id,name,dept,phone,status FROM users WHERE id=ANY(?)", (people,)
    )}
    require(can_manage_task(actor, task, roster), "无权管理该任务。", 403)
    row = db.execute("SELECT body,deleted_at FROM courses WHERE id=?", (task["course"],)).fetchone()
    course = json.loads(row["body"]) if row else {
        "id": task["course"], "title": task.get("courseTitle") or "课程已删除", "chapters": [],
    }
    if not row or row["deleted_at"] is not None:
        course["status"] = "已删除"
    return task, course, roster


def chapter_fraction(chapter, mark, dwell):
    if mark.get("done"):
        return 1
    if chapter["kind"] == "video":
        length = mark.get("duration") or chapter.get("duration") or 1
        value = sum(b - a for a, b in mark.get("ranges", [])) / length
    else:
        count = max(1, len(chapter.get("slides", [])))
        value = sum(min(1, (elapsed or 0) / dwell) for elapsed in mark.get("times", [])) / count
    return min(0.99, value)


def task_results(db, task, course):
    if "results" in task:
        return task["results"]
    records = {}
    for row in db.execute("SELECT person,chapter,body FROM records WHERE course=? AND person=ANY(?)",
                          (task["course"], task["people"])):
        records.setdefault(row["person"], {})[row["chapter"]] = json.loads(row["body"])
    dwell = settings(db)["dwell"] or 1
    passes = task_quiz_passes(db, task, task["people"])
    chapters = course["chapters"]
    results = {}
    for person in task["people"]:
        by_chapter = records.get(person, {})
        marks = [by_chapter.get(c["id"], {}) for c in chapters]
        complete = task_completed(task, person, marks, passes.get(person))
        percent = int(100 * sum(chapter_fraction(ch, mark, dwell) for ch, mark in zip(chapters, marks)) / len(chapters)) if chapters else 0
        results[person] = {"state": "done" if complete else "started" if any(marks) else "new", "percent": percent}
    return results


def detail(db, actor, key):
    task, course, roster = managed_context(db, actor, key)
    results = task_results(db, task, course)
    people = []
    for person in task["people"]:
        row = roster.get(person, {})
        people.append({
            "id": person, "name": row.get("name") or "已移除账号", "dept": row.get("dept") or "",
            "available": row.get("status") == "active" and shared(row, course),
            **results[person],
        })
    people.sort(key=lambda row: (row["dept"], row["name"], row["id"]))
    return {
        **{k: value for k, value in task.items() if k not in ("results", "people")},
        "title": task.get("title") or course["title"], "courseTitle": course["title"], "revision": task.get("revision", 1),
        "people": people,
    }


def export_pending(db, actor, key):
    task, course, roster = managed_context(db, actor, key)
    results = task_results(db, task, course)
    rows = []
    for person, result in results.items():
        if result["state"] == "done":
            continue
        row = roster.get(person, {})
        rows.append([row.get("name") or "已移除账号", row.get("phone") or "", row.get("dept") or "",
                     STATES[result["state"]], f"{result['percent']}%"])
    rows.sort(key=lambda row: (row[2], row[0]))
    audit(db, actor, "导出任务未完成名单", dumps({"task": task["id"], "rows": len(rows)}))
    return workbook_bytes(["姓名", "手机号", "部门", "学习状态", "学习进度"], rows, "未完成名单")


def remind(db, actor, key):
    task, course, roster = managed_context(db, actor, key, lock=True)
    require(task_open(task), "任务已结束或撤回。", 409)
    require(task["due"] >= today() or task["late"], "任务已停止计入完成，请先延长截止日期。", 409)
    results = task_results(db, task, course)
    recipients = [p for p, row in roster.items() if row["status"] == "active" and shared(row, course)
                  and results[p]["state"] != "done"]
    for person in recipients:
        wechat.task_notice(db, person, "remind", task, course)
    if recipients:
        task["reminded"] = today()
        task["remindedAt"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        db.execute("UPDATE tasks SET body=? WHERE id=?", (dumps(task), task["id"]))
        audit(db, actor, "催办", task["id"])
    return {"count": len(recipients)}


def change(db, actor, data):
    task, course, roster = managed_context(db, actor, data.get("id"), lock=True)
    revision = task.get("revision", 1)
    require(data.get("revision") == revision, "任务已更新，请刷新详情后重试。", 409)
    require(task_open(task), "任务已结束或撤回。", 409)
    operation = data.get("operation")
    label = {"reschedule": "调整任务截止日期", "end": "结束学习任务", "withdraw": "撤回学习任务"}.get(operation)
    require(label, "任务操作无效。")
    task_title = task.get("title") or course["title"]
    if operation == "reschedule":
        due = data.get("due", "")
        require(isinstance(due, str) and date.fromisoformat(due).isoformat() == due and due >= today(),
                "请选择今天或之后的截止日期。")
        if due == task["due"]:
            return {"revision": revision}
        task["due"] = due
        message = f"「{task_title}」的新截止日期为 {due}。"
    else:
        require(data.get("confirm") is True, "请确认任务操作。")
        task["results"] = task_results(db, task, course)
        task["state"] = "ended" if operation == "end" else "withdrawn"
        task["closedAt"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        if operation == "end":
            message = f"「{task_title}」已结束，结束时的任务进度已保留。"
        else:
            message = f"「{task_title}」已撤回，之前的课程学习记录已保留。"
    task["revision"] = revision + 1
    db.execute("UPDATE tasks SET body=? WHERE id=?", (dumps(task), task["id"]))
    # Previously queued reminders are tied to the former deadline or task state.
    db.execute("UPDATE wechat_outbox SET state='cancelled' WHERE task=? AND state='pending'", (task["id"],))
    for person, row in roster.items():
        if row["status"] == "active":
            notify(db, person, label, message, f'task-change:{task["id"]}:{task["revision"]}')
    audit(db, actor, label, task["id"])
    return {"revision": task["revision"]}
