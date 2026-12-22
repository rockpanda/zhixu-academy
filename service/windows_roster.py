"""Read an administrator-provided Windows local user list, without connecting to Windows."""
import base64
import csv
import io
from collections import Counter

from model import ID, Problem, catalog_names, require
from personnel_file import LIMIT

BUILTIN = {"administrator", "guest", "defaultaccount", "wdagutilityaccount", "defaultuser0", "管理员", "来宾"}
COLUMNS = {
    "名称": "id", "用户名": "id", "name": "id", "user name": "id",
    "全名": "name", "fullname": "name", "full name": "name",
    "描述": "description", "description": "description",
    "启用": "enabled", "已启用": "enabled", "enabled": "enabled",
}


def decode(raw):
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("gb18030")


def read_list(content):
    require(isinstance(content, str) and len(content) <= 2796204, "请选择 2 MB 以内的 Windows 清单。")
    try:
        text = decode(base64.b64decode(content, validate=True))
        delimiter = "\t" if "\t" in text.partition("\n")[0] else ","
        reader = csv.reader(io.StringIO(text), delimiter=delimiter, strict=True)
        header = [COLUMNS.get(k.strip().lower()) for k in next(reader, [])]
        require(set(header) in ({"id", "name", "description"}, {"id", "name", "description", "enabled"})
                and len(header) == len(set(header)), "请仅保留名称、全名、描述三列，可附加启用列。")
        records = []
        for fields in reader:
            if not any(x.strip() for x in fields):
                continue
            require(len(records) < LIMIT, f"每次最多读取 {LIMIT} 人，请拆分清单。")
            require(len(fields) == len(header) and all(len(v) <= 256 and v.strip().isprintable() for v in fields),
                    f"第 {reader.line_num} 行列数或内容无效。")
            row = dict(zip(header, (v.strip() for v in fields)))
            records.append(dict(row, line=reader.line_num))
        require(records, "清单没有用户数据。")
        return records
    except (ValueError, csv.Error):
        raise Problem(400, "无法读取清单，请使用 Unicode 文本或 CSV 文件。") from None


def candidates(db, content, accounts):
    rows = read_list(content)
    known = {uid.lower() for uid in accounts}
    counts = Counter(r["id"].lower() for r in rows)
    departments = set(catalog_names(db, "department"))
    for row in rows:
        uid = row["id"].lower()
        row["name"] = row["name"] or row["id"]
        row["dept"] = row["description"] if row["description"] in departments else ""
        reason = ""
        if uid in BUILTIN:
            reason = "系统账号"
        elif row.get("enabled", "true").lower() not in ("yes", "true", "1", "是", "启用", "已启用"):
            reason = "已停用或状态不明"
        elif uid in known:
            reason = "学堂已有同名账号"
        elif counts[uid] > 1:
            reason = "清单内账号重复"
        elif not ID.fullmatch(uid) or uid == "me":
            reason = "账号仅支持 1–80 位英文字母、数字、下划线和连字符"
        elif len(row["name"]) > 30:
            reason = "全名超过 30 字"
        row["reason"] = reason
    return rows


def selection(rows, chosen):
    require(isinstance(chosen, dict) and chosen and len(chosen) <= LIMIT, "请勾选要新增的人员。")
    source = []
    for row in rows:
        line = str(row["line"])
        if line not in chosen:
            continue
        require(not row["reason"], f"第 {line} 行无法新增，请重新读取清单。", 409)
        dept = chosen[line]
        require(isinstance(dept, str) and dept, f"请为第 {line} 行选择部门。")
        source.append((row["line"], {"账号": row["id"], "姓名": row["name"], "部门": dept}))
    require(len(source) == len(chosen), "人员行号无效，请重新读取清单。")
    return source
