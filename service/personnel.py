"""Super-admin personnel operations. Preview and apply share validation."""
import base64
import hashlib
from collections import Counter

import windows_roster
from accounts import save_account
from model import (Problem, audit, dumps, generate_password, is_super,
                   normalize_roles, public_account, require, role_policy)
from personnel_file import HEADERS, LIMIT, read_rows
from report_export import workbook_bytes

STATES = {"active": "启用", "disabled": "停用", "removed": "已删除"}


def columns(item):
    return [item["id"], item["name"], item["dept"], item["jobTitle"],
            "、".join(item["roles"]), "、".join(item["managedDepts"]), STATES[item["status"]]]


def selected(data, accounts):
    ids = data.get("ids")
    require(isinstance(ids, list) and ids and all(isinstance(i, str) and i in accounts for i in ids)
            and len(set(ids)) == len(ids), "用户列表有变化，请刷新后重选。", 409)
    return ids


def change(db, actor, row, old):
    account = row["账号"]
    payload = dict(id=account)
    if old:
        require(old["status"] != "removed", "已删除的账号请先单独恢复。")
        payload["revision"] = old["revision"]
    for column, key in (("姓名", "name"), ("部门", "dept"), ("岗位", "jobTitle")):
        if row.get(column):
            payload[key] = row[column]
    if row.get("角色"):
        payload["roles"] = normalize_roles(row["角色"])
    if row.get("管辖部门"):
        payload["managedDepts"] = row["管辖部门"].replace("|", "、").split("、")
    if row.get("状态"):
        require(row["状态"] in ("启用", "停用"), "状态只能填写启用或停用。")
        payload["status"] = "active" if row["状态"] == "启用" else "disabled"
    result = save_account(db, actor, payload, validate_only=True)
    if row.get("管辖部门"):
        require(result["managedDepts"], "此角色无需填写管辖部门。")
    return result


def personnel_command(db, actor, data):
    require(is_super(actor), "仅超级管理员可以管理用户。", 403)
    op = data.get("action")
    require(op in ("template", "export", "preview", "apply", "windows-list"), "操作无效。")
    accounts = {}
    if op != "template":
        scoped = {}
        for row in db.execute("SELECT id,name,dept,role,roles,managed_depts,status,revision,job_title FROM users"):
            item = public_account(row)
            # Older department managers implicitly cover their own department.
            for role in item["roles"]:
                if role not in scoped:
                    scoped[role] = role_policy(db, role)["scope"] == "department"
            if not any(scoped[role] for role in item["roles"]):
                item["managedDepts"] = []
            accounts[item["id"]] = item
    if op in ("template", "export"):
        rows = []
        if op == "export":
            rows = [columns(accounts[i]) for i in selected(data, accounts)]
            audit(db, actor, "导出人员", f"{len(rows)} 人")
        return dict(content=base64.b64encode(workbook_bytes(HEADERS, rows, "用户管理")).decode())

    if op == "windows-list" or "windows" in data:
        require("batch" not in data, "Windows 清单仅支持新增人员。")
        rows = windows_roster.candidates(db, data.get("content"), accounts)
        if op == "windows-list":
            return dict(rows=rows)
        source = windows_roster.selection(rows, data["windows"])
        action = "导入 Windows 人员"
    elif "batch" in data:
        action = "批量修改人员"
        patch = data["batch"]
        require(isinstance(patch, dict) and patch and set(patch) <= {"部门", "角色", "状态"}
                and all(isinstance(v, str) and v.strip() for v in patch.values()), "请选择批量修改内容。")
        ids = selected(data, accounts)
        require(len(ids) <= LIMIT and actor["id"] not in ids, f"最多选择 {LIMIT} 人，不能包含当前账号。")
        source = [(n, {"账号": i, **patch}) for n, i in enumerate(ids, 1)]
    else:
        action = "导入人员"
        source = read_rows(data.get("content"))
    counts = Counter(row["账号"].lower() for _, row in source)
    known = {i.lower() for i in accounts}
    results, writes = [], []
    for line, row in sorted(source, key=lambda entry: entry[1]["账号"]):
        uid = row["账号"]
        old = accounts.get(uid)
        info = dict(line=line, id=uid, name=row.get("姓名") or (old or {}).get("name", ""))
        try:
            require(counts[uid.lower()] == 1, "文件内账号重复。")
            require(old or uid.lower() not in known, "账号大小写与现有账号不一致。")
            new = change(db, actor, row, old)
            before = columns(old) if old else [""] * len(HEADERS)
            diff = [f"{label} {a + ' → ' if a else ''}{b or '清空'}"
                    for label, a, b in zip(HEADERS[1:], before[1:], columns(new)[1:]) if a != b]
            info.update(action=("更新" if old else "新增") if diff else "跳过", detail=" · ".join(diff) or "无变化")
            if diff:
                writes.append(new)
        except Problem as error:
            info.update(action="错误", detail=str(error))
        results.append(info)
    results.sort(key=lambda r: r["line"])
    token = hashlib.sha256(dumps([results, writes]).encode()).hexdigest()
    if op == "apply":
        require(writes and not any(r["action"] == "错误" for r in results), "请先修正错误并重新预览。")
        require(token == data.get("token"), "人员信息已变化，请重新预览。", 409)
        for new in writes:
            if new["revision"] is None:
                new["password"] = generate_password()
            save_account(db, actor, new)
        audit(db, actor, action, f"{len(writes)} 人")
    return dict(rows=results, token=token)
