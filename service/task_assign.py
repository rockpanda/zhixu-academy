"""Resolve and confirm a batch of course assignments within the actor's scope."""
import hashlib
import hmac
import json
from datetime import date, datetime, timezone

import wechat
from model import (ASSIGN, ID, audit, can_assign_course, can_assign_to, dumps,
                   has, managed_departments, require, shared, task_open, today)

MAX_COURSES = 20
MAX_PEOPLE = 500


def eligible_people(db, actor):
    return [dict(id=row["id"], name=row["name"], dept=row["dept"], jobTitle=row["job_title"])
            for row in db.execute(
                "SELECT id,name,dept,job_title FROM users WHERE status='active' ORDER BY dept,name,id")
            if can_assign_to(actor, row)]


def eligible_courses(db, actor, ids=None, *, lock=False):
    sql, args = "SELECT body FROM courses WHERE deleted_at IS NULL", ()
    if ids is not None:
        sql, args = sql + " AND id=ANY(?)", (ids,)
    sql += " ORDER BY id"
    if lock:
        sql += " FOR UPDATE"
    courses = [json.loads(row["body"]) for row in db.execute(sql, args)]
    return {course["id"]: course for course in courses
            if course["status"] == "已发布" and can_assign_course(actor, course)}


def enabled_quizzes(db, ids):
    return {row["course"]: row["revision"] for row in db.execute(
        "SELECT course,body,revision FROM quizzes WHERE course=ANY(?)", (ids,))
            if json.loads(row["body"]).get("enabled")}


def options(db, actor):
    require(has(actor, ASSIGN), "无权指派任务。", 403)
    courses = eligible_courses(db, actor)
    quizzes = enabled_quizzes(db, list(courses))
    return {
        "courses": [{**{k: course[k] for k in ("id", "title", "dept")},
                     "quiz": course["id"] in quizzes}
                    for course in sorted(courses.values(), key=lambda c: (c["title"], c["id"]))],
        "people": eligible_people(db, actor),
        "limits": {"courses": MAX_COURSES, "people": MAX_PEOPLE},
    }


def selection(data, name, limit, width, *, identifiers=False):
    values = data.get(name, [])
    require(isinstance(values, list) and len(values) <= limit and all(
        isinstance(value, str) and 0 < len(value) <= width
        and (not identifiers or ID.fullmatch(value)) for value in values), "指派选项无效或超出数量上限。")
    return sorted(set(values))


def settings(data):
    courses = selection(data, "courses", MAX_COURSES, 80, identifiers=True)
    departments = selection(data, "departments", MAX_PEOPLE, 40)
    jobs = selection(data, "jobs", MAX_PEOPLE, 40)
    people = selection(data, "people", MAX_PEOPLE, 80, identifiers=True)
    require(courses, "请至少选择一门课程。")
    require(departments or jobs or people, "请选择指派对象。")
    due = data.get("due")
    try:
        require(isinstance(due, str) and date.fromisoformat(due).isoformat() == due, "请选择有效截止日期。")
    except ValueError:
        require(False, "请选择有效截止日期。")
    title = data.get("title", "")
    require(isinstance(title, str) and len(title.strip()) <= 100, "任务名称最多填写 100 字。")
    criterion, required, late = data.get("criterion", "study"), data.get("required", True), data.get("late", True)
    require(criterion in ("study", "quiz") and type(required) is bool and type(late) is bool, "任务规则无效。")
    config = dict(courses=courses, departments=departments, jobs=jobs, people=people,
                  due=due, title=title.strip(), criterion=criterion, required=required, late=late)
    if "pack" in data or "packRevision" in data:
        key, rev = data.get("pack"), data.get("packRevision")
        require(isinstance(key, str) and ID.fullmatch(key) and type(rev) is int and rev > 0,
                "请选择有效的入职包。")
        config.update(pack=key, packRevision=rev)
    return config


def digest(value):
    return hashlib.sha256(dumps(value).encode()).hexdigest()


def plan(db, actor, config, *, lock=False):
    from onboarding import assignment_source

    require(config["due"] >= today(), "截止日期已过。")
    source = assignment_source(db, config, lock=lock)
    courses = eligible_courses(db, actor, config["courses"], lock=lock)
    require(len(courses) == len(config["courses"]), "部分课程已下架或超出指派范围。", 409)
    quizzes = enabled_quizzes(db, config["courses"]) if config["criterion"] == "quiz" else {}
    if config["criterion"] == "quiz":
        missing = [course["title"] for key, course in courses.items() if key not in quizzes]
        require(not missing, "以下课程尚未启用测验：" + "、".join(missing), 409)
    roster = {person["id"]: person for person in eligible_people(db, actor)}
    departments, jobs, individuals = (set(config[key]) for key in ("departments", "jobs", "people"))
    require(individuals <= roster.keys(), "部分人员已停用或超出指派范围。", 409)
    require(departments <= {p["dept"] for p in roster.values()}
            and jobs <= {p["jobTitle"] for p in roster.values()}, "人员选项已变化，请重新选择。", 409)
    candidates = [p for p in roster.values() if p["id"] in individuals or (
        (departments or jobs) and (not departments or p["dept"] in departments)
        and (not jobs or p["jobTitle"] in jobs))]
    require(len(candidates) <= MAX_PEOPLE, f"一次最多指派给 {MAX_PEOPLE} 人，请缩小人员范围。")
    active = {key: set() for key in courses}
    for row in db.execute("SELECT body FROM tasks WHERE body::jsonb->>'course'=ANY(?)", (list(courses),)):
        task = json.loads(row["body"])
        if task_open(task):
            active[task["course"]].update(task["people"])
    recipients, counts = {}, []
    for key, course in courses.items():
        available = {p["id"] for p in candidates if shared(p, course)}
        recipients[key] = sorted(available - active[key])
        counts.append(dict(id=key, title=course["title"], assigned=len(recipients[key]),
                           duplicate=len(available & active[key]), unavailable=len(candidates) - len(available)))
    summary = dict(selectedPeople=len(candidates), people=len(set().union(*recipients.values())),
                   assignments=sum(len(ids) for ids in recipients.values()), courses=counts)
    token = digest([config, quizzes, recipients, summary])
    return courses, quizzes, recipients, dict(summary, token=token), source


def preview(db, actor, data):
    require(has(actor, ASSIGN), "无权指派任务。", 403)
    return plan(db, actor, settings(data))[3]


def write_task(db, actor, course, key, people, config, *, title, quiz_revision=None, pack=None):
    managed = managed_departments(actor)
    source = course["dept"] if course["dept"] in managed else (managed[0] if managed else actor["dept"])
    task = dict(id=key, course=course["id"], title=title, courseTitle=course["title"],
                due=config["due"], people=people, source=source, creator=actor["id"],
                late=config["late"], required=config.get("required", True), state="active",
                revision=1, createdAt=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    if quiz_revision is not None:
        task["quizRevision"] = quiz_revision
    if pack is not None:
        task["onboardingPack"] = pack
    db.execute("INSERT INTO tasks VALUES(?,?)", (key, dumps(task)))
    for person in people:
        wechat.task_notice(db, person, "assigned", task, course)
    audit(db, actor, "指派", key)


def create(db, actor, data):
    require(has(actor, ASSIGN), "无权指派任务。", 403)
    batch, token = data.get("id"), data.get("token")
    require(isinstance(batch, str) and ID.fullmatch(batch), "批次编号无效。")
    require(isinstance(token, str) and len(token) == 64 and token.isascii(), "请先预览指派人数。")
    config = settings(data)
    fingerprint = digest([config, token])
    db.execute("INSERT INTO assignment_batches(actor,id,fingerprint,result) VALUES(?,?,?,?) ON CONFLICT DO NOTHING",
               (actor["id"], batch, fingerprint, "{}"))
    previous = db.execute("SELECT fingerprint,result FROM assignment_batches WHERE actor=? AND id=? FOR UPDATE",
                          (actor["id"], batch)).fetchone()
    require(previous["fingerprint"] == fingerprint, "批次编号已使用，请重新预览。", 409)
    if previous["result"] != "{}":
        return json.loads(previous["result"])
    courses, quizzes, recipients, summary, pack = plan(db, actor, config, lock=True)
    require(hmac.compare_digest(summary["token"], token), "指派范围已变化，请重新预览。", 409)
    require(summary["assignments"], "没有需要新增指派的人员。", 409)
    tasks = []
    for key, course in courses.items():
        if not recipients[key]:
            continue
        task_id = digest([actor["id"], batch, key])
        title = config["title"] or course["title"]
        write_task(db, actor, course, task_id, recipients[key], config, title=title, quiz_revision=quizzes.get(key), pack=pack)
        tasks.append(task_id)
    result = dict(ok=True, tasks=tasks, people=summary["people"], assignments=summary["assignments"])
    db.execute("UPDATE assignment_batches SET result=? WHERE actor=? AND id=?",
               (dumps(result), actor["id"], batch))
    return result
