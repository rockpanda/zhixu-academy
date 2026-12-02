"""User lifecycle and editable policies for the platform's built-in roles."""
import secrets

from model import ID, EDIT, PUBLISH, PERMISSIONS, ROLE_DEFAULTS, SUPER
from model import PASSWORD_REQUIREMENTS, audit, catalog_names, dumps, password_error, pw_hash, require, role_policy


def user_command(db, actor, operation, data):
    require(actor["role"] == SUPER, "仅超级管理员可以管理用户和角色权限。", 403)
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


def save_account(db, actor, data):
    require(all(isinstance(data[key], str) for key in ("id", "name", "dept", "role") if key in data),
            "账号信息格式无效。")
    account = data.get("id", "").strip()
    require(ID.fullmatch(account) and account != "me", "账号限 1–80 位字母、数字、下划线或连字符。")
    old = db.execute("SELECT * FROM users WHERE id=?", (account,)).fetchone()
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

    name, department, role = (
        data.get(key, old[key] if old else "").strip() for key in ("name", "dept", "role")
    )
    require(0 < len(name) <= 30 and 0 < len(department) <= 40 and department != "全公司",
            "请填写姓名和所属部门。")
    require(role in ROLE_DEFAULTS, "请选择有效角色。")
    require(department in catalog_names(db, "department"), "请选择已维护的部门。")
    if actor["id"] == account:
        require(role == SUPER and status == "active", "当前登录的超级管理员必须保持启用及原角色。", 409)

    password = data.get("password", "")
    require(isinstance(password, str), "密码格式无效。")
    if password or old is None:
        error = password_error(password)
        require(error is None, error)
        salt = secrets.token_hex(16)
        digest = pw_hash(password, salt)
    else:
        salt, digest = old["salt"], old["pw"]

    if old is None:
        db.execute(
            "INSERT INTO users(id,name,dept,role,salt,pw) VALUES(?,?,?,?,?,?)",
            (account, name, department, role, salt, digest),
        )
        audit(db, actor, "新增账号", account)
    else:
        db.execute(
            """UPDATE users SET name=?,dept=?,role=?,status=?,salt=?,pw=?,revision=revision+1
            WHERE id=?""",
            (name, department, role, status, salt, digest, account),
        )
        if password or (department, role, status) != (old["dept"], old["role"], old["status"]):
            db.execute("DELETE FROM sessions WHERE user=?", (account,))
        if status != old["status"]:
            audit(db, actor, {"active": "启用账号", "disabled": "停用账号", "removed": "移除账号"}[status], account)
        if (name, department, role) != (old["name"], old["dept"], old["role"]):
            audit(db, actor, "修改账号", account)
        if password:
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
