"""Course quizzes and scored attempts."""
import json
import uuid

from model import (ID, PUBLISH, audit, completion, course_row, dumps, has, owns_scope, require, shared,
                   task_open, today)
from operations import text


def quiz_row(db, course):
    return db.execute("SELECT * FROM quizzes WHERE course=?",(course,)).fetchone()


def save_quiz(db, user, data):
    _, course = course_row(db,data.get("course"))
    require(owns_scope(user,course) and has(user,PUBLISH), "无权维护该课程测验。",403)
    db.execute("SELECT id FROM courses WHERE id=? FOR UPDATE", (course["id"],))
    row = quiz_row(db,course["id"])
    require(data.get("revision") == (row["revision"] if row else 0),"测验已更新，请刷新。",409)
    enabled = data.get("enabled") is True
    if row and not enabled and json.loads(row["body"]).get("enabled"):
        assigned = (json.loads(r["body"]) for r in db.execute(
            "SELECT body FROM tasks WHERE body::jsonb->>'course'=?", (course["id"],)))
        require(not any(task_open(task) and task.get("quizRevision") for task in assigned),
                "仍有进行中的任务要求通过该测验。请先结束任务。", 409)
    mark = data.get("passing")
    attempts = data.get("maxAttempts")
    require(type(mark) is int and 1<=mark<=100 and type(attempts) is int and 1<=attempts<=50,
            "请填写有效及格线和次数。")
    raw = data.get("questions")
    require(isinstance(raw,list) and len(raw)<=50 and (not enabled or len(raw)>=1),"请设置 1–50 道题。")
    questions = []
    for question in raw:
        require(isinstance(question,dict) and question.get("type") in ("single","multiple","boolean"),"题型无效。")
        kind = question["type"]
        options = question.get("options")
        require(isinstance(options,list) and 2<=len(options)<=8,"每题需有 2–8 个选项。")
        if kind == "boolean":
            options = ["正确","错误"]
        else:
            options = [text(o,150,"选项") for o in options]
        allowed = question.get("answers")
        require(isinstance(allowed,list) and all(type(n) is int and 0<=n<len(options) for n in allowed),
                "请选择有效答案。")
        key = sorted(set(allowed))
        require(len(key) >= 2 if kind=="multiple" else len(key)==1, "正确答案数量和题型不匹配。")
        questions.append(dict(type=kind,prompt=text(question.get("prompt"),500,"题干"),options=options,answers=key))
    quiz = dict(enabled=enabled,passing=mark,maxAttempts=attempts,questions=questions)
    # An explicit opt-in is required; the retired certificate flag is ignored.
    if data.get("issueCertificate") is True:
        quiz["issueCertificate"] = True
    db.execute("""INSERT INTO quizzes(course,body,revision) VALUES(?,?,1) ON CONFLICT(course)
                  DO UPDATE SET body=excluded.body,revision=quizzes.revision+1""",(course["id"],dumps(quiz)))
    audit(db,user,"维护测验",course["id"])


def own_certificates(db, user):
    return [dict(row) for row in db.execute(
        "SELECT id,course,name,title,issued FROM certificates WHERE person=? ORDER BY issued DESC,id",
        (user["id"],))]


def course_certificate(db, user, course):
    row = db.execute("SELECT id,course,name,title,issued FROM certificates WHERE person=? AND course=?",
                     (user["id"], course["id"])).fetchone()
    return dict(row) if row else None


def quiz_view(db,user,course,editor=False):
    row = quiz_row(db,course["id"])
    quiz = json.loads(row["body"]) if row else {"enabled":False}
    quiz.pop("certificate", None)
    if editor:
        require(owns_scope(user,course) and has(user,PUBLISH),"无权查看测验答案。",403)
        return dict(quiz,revision=row["revision"] if row else 0)
    require(shared(user,course),"无权访问课程测验。",403)
    if not quiz["enabled"]:
        return {"enabled":False}
    questions = [{k:q[k] for k in ("type","prompt","options")} for q in quiz["questions"]]
    history = [dict(attempt) for attempt in db.execute(
        """SELECT score,passed,created FROM quiz_attempts
           WHERE person=? AND course=? AND quiz_revision=? ORDER BY created DESC""",
        (user["id"],course["id"],row["revision"]))]
    result = dict(enabled=True,questions=questions,revision=row["revision"],passing=quiz["passing"],
                  maxAttempts=quiz["maxAttempts"],history=history,
                  eligible=completion(db,user["id"],course,True,today()))
    result["issueCertificate"] = quiz.get("issueCertificate") is True
    earned = course_certificate(db,user,course)
    if earned:
        result["earnedCertificate"] = earned
    return result


def take_quiz(db,user,data):
    # Serialize submissions with quiz editing and course deletion.
    db.execute("SELECT id FROM courses WHERE id=? FOR UPDATE", (data.get("course"),))
    _,course = course_row(db,data.get("course"))
    require(shared(user,course),"课程暂不可学习。",403)
    row = quiz_row(db,course["id"])
    quiz = json.loads(row["body"]) if row else {}
    require(quiz.get("enabled") and row["revision"] == data.get("revision"),"测验已更新，请刷新。",409)
    require(completion(db,user["id"],course,True,today()),"请先完成课程全部章节。",403)
    key = data.get("attempt")
    require(isinstance(key,str) and ID.fullmatch(key), "答卷编号无效。")
    history = db.execute(
        "SELECT * FROM quiz_attempts WHERE person=? AND course=? AND quiz_revision=?",
        (user["id"],course["id"],row["revision"])).fetchall()
    previous = next((r for r in history if r["id"]==key),None)
    if previous:
        return dict(score=previous["score"],passed=bool(previous["passed"]))
    require(len(history)<quiz["maxAttempts"] and not any(r["passed"] for r in history),"已通过或提交次数已用完。",409)
    require(not db.execute("SELECT 1 FROM quiz_attempts WHERE id=?",(key,)).fetchone(),"答卷编号冲突。",409)
    answers = data.get("answers")
    questions = quiz["questions"]
    require(isinstance(answers,list) and len(answers)==len(questions),"请填写所有题目。")
    score = 0
    for q, a in zip(questions,answers):
        require(isinstance(a,list) and a and len(a)<=len(q["options"]) and
                all(type(n) is int and 0<=n<len(q["options"]) for n in a),"存在未答或无效题目。")
        score += sorted(set(a))==q["answers"]
    score = 100*score//len(questions)
    passed = score >= quiz["passing"]
    db.execute("INSERT INTO quiz_attempts VALUES(?,?,?,?,?,?,?)",
               (key,user["id"],course["id"],row["revision"],score,int(passed),today()))
    if passed and quiz.get("issueCertificate") is True:
        db.execute("""INSERT INTO certificates(id,person,course,name,title,issued)
                      VALUES(?,?,?,?,?,?) ON CONFLICT(person,course) DO NOTHING""",
                   (uuid.uuid4().hex, user["id"], course["id"], user["name"], course["title"], today()))
    audit(db,user,"提交测验",course["id"])
    return dict(score=score,passed=passed)
