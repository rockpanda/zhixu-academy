"""User lifecycle and editable policies for the platform's built-in roles."""
import base64
import binascii
import hmac
import re
import secrets

from psycopg.errors import UniqueViolation

from model import ID, EDIT, LEARNER, PUBLISH, PERMISSIONS, ROLE_DEFAULTS, SUPER
from model import (PASSWORD_REQUIREMENTS, audit, cover_matches, catalog_names, dumps, is_super, load_managed_depts,
                   load_roles, normalize_roles, password_error, primary_role, pw_hash, require, role_policy)


def own_profile(db, user):
    row = db.execute(
        """SELECT phone, employee_no, avatar IS NOT NULL AS has_avatar, profile_revision
           FROM users WHERE id=?""", (user["id"],)
    ).fetchone()
    return dict(phone=row["phone"], employeeNo=row["employee_no"] or "",
                hasAvatar=row["has_avatar"], revision=row["profile_revision"])


def save_profile(db, user, data):
    require(set(data) <= {"phone", "employeeNo", "revision", "avatar"}, "个人资料字段无效。")
    phone, number, revision = data.get("phone"), data.get("employeeNo"), data.get("revision")
    require(isinstance(phone, str) and isinstance(number, str) and type(revision) is int,
            "个人资料格式无效。")
    phone, number = phone.strip(), number.strip()
    require(not phone or re.fullmatch(r"1[3-9]\d{9}", phone),
            "请填写 11 位国内手机号。")
    require(not number or re.fullmatch(r"[A-Za-z0-9_-]{1,32}", number),
            "工号限 1–32 位字母、数字、下划线或连字符。")
    fields = ["phone=?", "employee_no=?", "profile_revision=profile_revision+1"]
    args = [phone, number or None]
    if "avatar" in data:
        image = data["avatar"]
        if image is not None:
            require(isinstance(image, str) and 0 < len(image) <= 98304, "头像文件过大或无效。")
            try:
                image = base64.b64decode(image, validate=True)
            except (ValueError, binascii.Error):
                require(False, "头像数据无效。")
            require(cover_matches(image, "image/jpeg"), "头像图片无效。")
        fields.append("avatar=?")
        args.append(image)
    try:
        result = db.execute("UPDATE users SET " + ",".join(fields) + " WHERE id=? AND profile_revision=?",
                            (*args, user["id"], revision))
    except UniqueViolation:
        require(False, "该工号已被使用。", 409)
    require(result.rowcount == 1, "个人资料有更新，请刷新后重试。", 409)
    audit(db, user, "修改个人资料", user["id"])
    return own_profile(db, user)


def change_password(db, actor, current, password, confirmation):
    account = actor["id"]
    row = db.execute("SELECT salt,pw FROM users WHERE id=? FOR UPDATE", (account,)).fetchone()
    require(hmac.compare_digest(pw_hash(current, row["salt"]), row["pw"]), "当前密码不正确。")
    require(password == confirmation, "两次输入的新密码不一致。")
    error = password_error(password)
    require(not error, error)
    require(password != current, "新密码不能与当前密码相同。")
    salt = secrets.token_hex(16)
    db.execute("""UPDATE users SET salt=?,pw=?,must_change_password=FALSE,revision=revision+1
                  WHERE id=?""", (salt, pw_hash(password, salt), account))
    db.execute("DELETE FROM sessions WHERE user_id=?", (account,))
    audit(db, actor, "修改本人密码", account)


def user_command(db, actor, operation, data):
    require(is_super(actor), "仅超级管理员可以管理用户和角色权限。", 403)
    if operation == "role-policy":
        return update_policy(db, actor, data)
    if operation == "account-password":
        return reset_account_password(db, actor, data)
    return save_account(db, actor, data)


def reset_account_password(db, actor, data):
    password = data.get("password")
    require(isinstance(password, str) and password, PASSWORD_REQUIREMENTS)
    account = data.get("id")
    require(isinstance(account, str) and ID.fullmatch(account), "账号编号无效。")
    revision = data.get("revision")
    require(type(revision) is int, "账号版本无效。")
    status = db.execute("SELECT status FROM users WHERE id=?", (account,)).fetchone()
    require(status, "账号不存在。", 404)
    require(status["status"] != "removed", "请先恢复账号再修改密码。", 409)
    return save_account(db, actor, {"id": account, "revision": revision, "password": password})


def save_account(db, actor, data, *, validate_only=False):
    require(all(isinstance(data[key], str) for key in ("id", "name", "dept", "role", "jobTitle") if key in data),
            "账号信息格式无效。")
    account = data.get("id", "").strip()
    require(ID.fullmatch(account) and account != "me", "账号限 1–80 位字母、数字、下划线或连字符。")
    old = db.execute("SELECT * FROM users WHERE id=? FOR UPDATE", (account,)).fetchone()
    revision = data.get("revision")
    if revision is None:
        require(old is None, "该账号已存在。如已移除，可在用户管理中恢复。", 409)
    else:
        require(old, "账号不存在。", 404)
        require(type(revision) is int and old["revision"] == revision, "账号已更新，请刷新后重试。", 409)

    status = data.get("status", old["status"] if old else "active")
    require(status in ("active", "disabled", "removed"), "账号状态无效。")
    if old is None:
        require(status == "active", "新账号应为启用状态。")
    elif old["status"] == "removed":
        require(status in ("removed", "active"), "请先恢复账号。")

    name = data.get("name", old["name"] if old else "").strip()
    department = data.get("dept", old["dept"] if old else "").strip()
    job_title = data.get("jobTitle", old["job_title"] if old else "").strip()
    require(len(job_title) <= 40 and all(ch.isprintable() for ch in job_title), "岗位最多填写 40 字。")
    if isinstance(data.get("roles"), list) or (isinstance(data.get("role"), str) and data.get("role")):
        roles = normalize_roles(data.get("roles", data.get("role")))
    elif old:
        roles = load_roles(old)
    else:
        roles = normalize_roles(LEARNER)
    role = primary_role(roles)
    needs_departments = any(role_policy(db, item)["scope"] == "department" for item in roles)
    if "managedDepts" in data:
        raw = data.get("managedDepts")
        if isinstance(raw, str):
            raw = [raw] if raw else []
        require(isinstance(raw, list), "管辖部门格式无效。")
        managed = []
        known = set(catalog_names(db, "department"))
        for item in raw:
            require(isinstance(item, str) and item in known, "请选择已维护的管辖部门。")
            if item not in managed:
                managed.append(item)
        if needs_departments:
            require(managed, "请至少选择一个管辖部门。")
    elif old:
        managed = load_managed_depts(old)
    else:
        managed = []
    if needs_departments and not managed:
        managed = [department]
    if needs_departments:
        require(managed, "请选择管辖部门。")
    else:
        managed = []
    require(0 < len(name) <= 30 and 0 < len(department) <= 40 and department != "全公司",
            "请填写姓名和所属部门。")
    require(department in catalog_names(db, "department"), "请选择已维护的部门。")
    if actor["id"] == account:
        require(SUPER in roles and status == "active", "当前登录的超级管理员必须保持启用及原角色。", 409)

    if validate_only:
        return dict(id=account, name=name, dept=department, jobTitle=job_title, roles=roles,
                    managedDepts=managed, status=status, revision=revision)

    password = data.get("password", "")
    require(isinstance(password, str), "密码格式无效。")
    if password and old:
        require(actor["id"] != account, "请在个人设置中修改本人密码。", 403)
    if password or old is None:
        error = password_error(password)
        require(error is None, error)
        salt = secrets.token_hex(16)
        digest = pw_hash(password, salt)
    else:
        salt, digest = old["salt"], old["pw"]

    if old is None:
        db.execute(
            "INSERT INTO users(id,name,dept,role,roles,managed_depts,salt,pw,job_title,must_change_password) VALUES(?,?,?,?,?,?,?,?,?,TRUE)",
            (account, name, department, role, dumps(roles), dumps(managed), salt, digest, job_title),
        )
        audit(db, actor, "新增账号", account)
    else:
        db.execute(
            """UPDATE users SET name=?,dept=?,role=?,roles=?,managed_depts=?,status=?,salt=?,pw=?,job_title=?,revision=revision+1
            WHERE id=?""",
            (name, department, role, dumps(roles), dumps(managed), status, salt, digest, job_title, account),
        )
        previous = load_roles(old)
        if password or (department, roles, managed, status) != (old["dept"], previous, load_managed_depts(old), old["status"]):
            db.execute("DELETE FROM sessions WHERE user_id=?", (account,))
        if status != old["status"]:
            audit(db, actor, {"active": "启用账号", "disabled": "停用账号", "removed": "移除账号"}[status], account)
        if (name, department, roles, managed, job_title) != (old["name"], old["dept"], previous, load_managed_depts(old), old["job_title"]):
            audit(db, actor, "修改账号", account)
        if password:
            db.execute("UPDATE users SET must_change_password=TRUE WHERE id=?", (account,))
            audit(db, actor, "重置密码", account)
    return {"ok": True}


def update_policy(db, actor, data):
    role = data.get("role")
    require(isinstance(role, str) and role in ROLE_DEFAULTS, "角色不存在。", 404)
    require(role != SUPER, "超级管理员权限固定。", 403)
    current = role_policy(db, role)
    require(type(data.get("revision")) is int and current["revision"] == data["revision"],
            "角色权限已更新，请刷新后重试。", 409)
    scope, permissions = data.get("scope"), data.get("permissions")
    require(scope in ("all", "department", "own"), "数据范围无效。")
    require(isinstance(permissions, list) and len(permissions) <= len(PERMISSIONS)
            and all(p in PERMISSIONS for p in permissions), "权限项无效。")
    require(PUBLISH not in permissions or EDIT in permissions, "发布权限需要同时启用课程编辑。")
    selected = [p for p in PERMISSIONS if p in permissions]
    db.execute(
        """INSERT INTO role_policies(role,scope,permissions,revision) VALUES(?,?,?,?)
        ON CONFLICT(role) DO UPDATE SET scope=excluded.scope,permissions=excluded.permissions,
        revision=excluded.revision""",
        (role, scope, dumps(selected), current["revision"] + 1),
    )
    audit(db, actor, "修改角色权限", role)
    return {"ok": True}
