"""Server-side XLSX export for learning reports."""
import io
import json
import zipfile
from datetime import date, datetime, timedelta, timezone
from math import floor
from xml.sax.saxutils import escape

from model import REPORT, audit, can_report, dumps, has, permission_covers_person, require, task_completed, task_open, task_quiz_passes, today


def _xml(text):
    return escape(str(text).replace("\x00", ""), {"'": "&apos;", '"': "&quot;"})


def workbook_bytes(headers, rows, sheet_name="学习报表"):
    main = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    pkg = "http://schemas.openxmlformats.org/package/2006/relationships"
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    sheet_rows = []
    for i, row in enumerate([headers, *rows], 1):
        cells = []
        for j, value in enumerate(row):
            ref = chr(65 + j) + str(i)
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                cells.append(f'<c r="{ref}"><v>{value}</v></c>')
            else:
                cells.append(
                    f'<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">{_xml(value)}</t></is></c>'
                )
        sheet_rows.append(f'<row r="{i}">{"".join(cells)}</row>')
    cols = "".join(
        f'<col min="{i+1}" max="{i+1}" width="{28 if i == 0 else 22}" customWidth="1"/>'
        for i in range(len(headers))
    )
    sheet = (
        f'<worksheet xmlns="{main}"><cols>{cols}</cols>'
        f'<sheetData>{"".join(sheet_rows)}</sheetData></worksheet>'
    )
    entries = {
        "[Content_Types].xml": (
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            "</Types>"
        ),
        "_rels/.rels": (
            f'<Relationships xmlns="{pkg}">'
            f'<Relationship Id="rId1" Type="{rel}/officeDocument" Target="xl/workbook.xml"/>'
            "</Relationships>"
        ),
        "xl/workbook.xml": (
            f'<workbook xmlns="{main}" xmlns:r="{rel}"><sheets>'
            f'<sheet name="{_xml(sheet_name)[:31] or "学习报表"}" sheetId="1" r:id="rId1"/>'
            "</sheets></workbook>"
        ),
        "xl/_rels/workbook.xml.rels": (
            f'<Relationships xmlns="{pkg}">'
            f'<Relationship Id="rId1" Type="{rel}/worksheet" Target="worksheets/sheet1.xml"/>'
            "</Relationships>"
        ),
        "xl/worksheets/sheet1.xml": sheet,
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, body in entries.items():
            zf.writestr(name, body.encode("utf-8"))
    return buf.getvalue()


def _percent(n, d):
    return f"{floor(100 * n / d + 0.5)}%" if d else "—"


def build_report(db, user, tab="部门汇总", dept="", course="", task="", start="", end=""):
    require(has(user, REPORT), "无权导出学习报表。", 403)
    require(tab in ("部门汇总", "课程明细", "人员明细", "章节明细"), "报表类型无效。")
    for day in (start, end):
        require(not day or date.fromisoformat(day).isoformat() == day, "日期格式无效。")
    require(not start or not end or start <= end, "开始日期不能晚于结束日期。")

    def in_window(day):
        return (not start or start <= day) and (not end or day <= end)

    zone = timezone(timedelta(hours=8))
    courses = []
    for row in db.execute("SELECT id,body FROM courses WHERE deleted_at IS NULL ORDER BY id DESC"):
        body = json.loads(row["body"])
        if not can_report(user, body):
            continue
        if course and row["id"] != course:
            continue
        courses.append(dict(body, id=row["id"]))

    people = []
    for row in db.execute("SELECT id,name,dept FROM users ORDER BY id"):
        if not permission_covers_person(user, REPORT, row):
            continue
        if dept and row["dept"] != dept:
            continue
        people.append((row["id"], row["name"], row["dept"]))

    tasks = []
    for row in db.execute("SELECT id,body FROM tasks"):
        body = json.loads(row["body"])
        if body.get("state") == "withdrawn":
            continue
        if course and body.get("course") != course:
            continue
        if not in_window(body["due"]) or (task and row["id"] != task):
            continue
        if not any(c["id"] == body.get("course") for c in courses):
            continue
        tasks.append(dict(body, id=row["id"]))

    from operations import settings as site_settings
    dwell = site_settings(db)["dwell"] or 1
    records = {}
    all_records = {}
    allowed_people = {p[0] for p in people}
    allowed_courses = {c["id"] for c in courses}
    for row in db.execute("SELECT person,course,chapter,body FROM records"):
        if row["person"] not in allowed_people or row["course"] not in allowed_courses:
            continue
        key = row["person"], row["course"], row["chapter"]
        mark = all_records[key] = json.loads(row["body"] or "{}")
        if start or end:
            stamp = mark.get("updated")
            if not stamp or not in_window(datetime.fromtimestamp(stamp, zone).date().isoformat()):
                continue
        records[key] = mark

    def progress_for(course_obj, person):
        chapters = course_obj.get("chapters") or []
        if not chapters:
            return 0, 0
        total = 0
        seconds = 0
        for ch in chapters:
            mark = records.get((person, course_obj["id"], ch["id"]), {})
            seconds += mark.get("seconds") or 0
            if mark.get("done"):
                total += 1
            elif ch.get("kind") == "video":
                duration = mark.get("duration") or ch.get("duration") or 1
                watched = sum(b - a for a, b in mark.get("ranges") or [])
                total += min(0.99, watched / duration)
            else:
                pages = max(1, len(ch.get("slides") or []))
                total += min(0.99, sum(min(1, (t or 0) / dwell) for t in (mark.get("times") or [])) / pages)
        return int(100 * total / len(chapters)), seconds

    pairs = []
    for t in tasks:
        c = next((x for x in courses if x["id"] == t.get("course")), None)
        if not c:
            continue
        roster = [person for person in t["people"] if person in allowed_people]
        passes = task_quiz_passes(db, t, roster)
        for person_id in roster:
            person = next((p for p in people if p[0] == person_id), None)
            if not person:
                continue
            # Task eligibility uses the deadline and historical completion, even outside the study window.
            marks = [all_records.get((person_id, c["id"], ch["id"]), {}) for ch in c["chapters"]]
            done = task_completed(t, person_id, marks, passes.get(person_id))
            pairs.append({"p": person, "c": c, "t": t, "done": done})

    items = []
    chapters = []
    for c in courses:
        counts = [{"course": c["title"], "chapter": ch["title"], "started": 0, "finished": 0} for ch in c.get("chapters") or []]
        for p in people:
            assigned = any(x["p"][0] == p[0] and x["c"]["id"] == c["id"] for x in pairs)
            if task and not assigned:
                continue
            marks = [records.get((p[0], c["id"], ch["id"]), {}) for ch in c.get("chapters") or []]
            started = any(mark for mark in marks)
            for i, mark in enumerate(marks):
                if mark:
                    counts[i]["started"] += 1
                if mark.get("done"):
                    counts[i]["finished"] += 1
            if started or assigned:
                pct, sec = progress_for(c, p[0])
                items.append({"c": c, "p": p, "pct": pct, "sec": sec, "started": started})
        chapters.extend(counts)

    optional_task = bool(task and any(t.get("required") is False for t in tasks))
    metric_pairs = [pair for pair in pairs if optional_task or pair["t"].get("required", True)]
    completion_label = "任务完成率" if optional_task else "必修完成率"
    person_label = "任务完成 / 指派" if optional_task else "必修任务完成 / 指派"
    if tab == "章节明细":
        heads = ["课程", "章节", "开始人数", "完成人数", "未完成人数", "未完成率"]
        rows = [
            [c["course"], c["chapter"], c["started"], c["finished"], c["started"] - c["finished"],
             _percent(c["started"] - c["finished"], c["started"])]
            for c in chapters
        ]
    elif tab == "课程明细":
        heads = ["课程", "已开始人数", "完成人数", "课程完成率", "学习分钟"]
        rows = []
        for c in courses:
            subset = [i for i in items if i["c"]["id"] == c["id"]]
            if not subset:
                continue
            begun = sum(1 for i in subset if i["started"])
            done = sum(1 for i in subset if i["pct"] == 100)
            rows.append([c["title"], begun, done, _percent(done, begun), floor(sum(i["sec"] for i in subset) / 6 + 0.5) / 10])
    elif tab == "人员明细":
        heads = ["姓名", "部门", "课程", "学习进度", person_label, "学习分钟"]
        rows = []
        for i in items:
            ts = [x for x in metric_pairs if x["c"]["id"] == i["c"]["id"] and x["p"][0] == i["p"][0]]
            rows.append([
                i["p"][1], i["p"][2], i["c"]["title"], f'{i["pct"]}%',
                f'{sum(1 for x in ts if x["done"])} / {len(ts)}' if ts else "选修",
                floor(i["sec"] / 6 + 0.5) / 10,
            ])
    else:
        heads = ["部门", "指派人次", "完成人次", completion_label, "逾期未完成人次"]
        rows = []
        for department in sorted({p[2] for p in people}):
            ts = [x for x in metric_pairs if x["p"][2] == department]
            done = sum(1 for x in ts if x["done"])
            overdue = sum(1 for x in ts if not x["done"] and task_open(x["t"]) and x["t"].get("due", "9999") < today())
            rows.append([department, len(ts), done, _percent(done, len(ts)), overdue])

    audit(db, user, "导出学习报表", dumps(dict(tab=tab, dept=dept, course=course, task=task, start=start, end=end, rows=len(rows))))
    filename = f"知序学堂_{tab}_{today()}.xlsx"
    return workbook_bytes(heads, rows, tab), filename
