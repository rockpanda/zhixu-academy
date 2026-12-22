"""Bounded personnel template reader for UTF-8 CSV and single-sheet XLSX."""
import base64
import csv
import io
import re
import zipfile
import zlib
from xml.etree import ElementTree as ET

from model import Problem, require

HEADERS = ["账号", "姓名", "部门", "岗位", "角色", "管辖部门", "状态"]
LIMIT = 200


def xml_part(book, path):
    data = book.read(path).decode("utf-8-sig")
    require("<!" not in data and "\0" not in data, "请使用不含特殊 XML 声明的模板。")
    return ET.fromstring(data)


def string_value(node):
    return "".join(item.text or "" for item in node.iterfind(".//{*}t"))


def excel_rows(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as book:
        require(len(book.infolist()) <= 100 and sum(i.file_size for i in book.infolist()) <= 8*1024**2,
                "工作簿过大，请分批导入。")
        sheets = [s for s in book.namelist() if re.fullmatch(r"xl/worksheets/[^/]+\.xml", s)]
        require(len(sheets) == 1, "请只保留一张人员工作表。")
        shared = []
        if "xl/sharedStrings.xml" in book.namelist():
            shared = [string_value(s) for s in xml_part(book, "xl/sharedStrings.xml").findall("{*}si")]
        sheet = xml_part(book, sheets[0])
        for row in sheet.iterfind("{*}sheetData/{*}row"):
            line = int(row.attrib["r"])
            values = {}
            for cell in row.iterfind("{*}c"):
                require(cell.find("{*}f") is None, f"第 {line} 行含公式，请粘贴为值。")
                kind = cell.get("t", "n")
                value = cell.findtext("{*}v", "")
                if kind == "inlineStr":
                    value = string_value(cell)
                elif kind == "s":
                    require(value.isdecimal() and int(value) < len(shared), "单元格引用无效。")
                    value = shared[int(value)]
                else:
                    require(kind in ("n", "str"), f"第 {line} 行请使用文本格式。")
                if not value:
                    continue
                ref = cell.attrib["r"]
                require(re.fullmatch(r"[A-G]\d+", ref) and ref[0] not in values, f"第 {line} 行列数或位置无效。")
                values[ref[0]] = value
            yield line, [values.get(k, "") for k in "ABCDEFG"]


def read_rows(content):
    require(isinstance(content, str) and len(content) <= 2796204, "请选择 2 MB 以内的文件。")
    try:
        raw = base64.b64decode(content, validate=True)
        if raw.startswith(b"PK"):
            source = excel_rows(raw)
        else:
            source = enumerate(csv.reader(io.StringIO(raw.decode("utf-8-sig")), strict=True), 1)
        result = []
        header = None
        for line, cells in source:
            cells = [c.strip() for c in cells]
            if not any(cells):
                continue
            require(all(len(c) <= 1000 and c.isprintable() for c in cells), f"第 {line} 行含超长或不可见字符。")
            if header is None:
                require(cells[:3] == HEADERS[:3] and cells == HEADERS[:len(cells)], "请按模板列顺序填写，至少保留账号、姓名、部门。")
                header = cells
                continue
            require(len(cells) <= len(header), f"第 {line} 行超出模板列数。")
            require(len(result) < LIMIT, f"每次最多导入 {LIMIT} 人。")
            result.append((line, dict(zip(header, cells))))
        require(result, "文件没有人员数据。")
        return result
    except (ValueError, KeyError, RuntimeError, ET.ParseError, csv.Error, zipfile.BadZipFile, zlib.error, EOFError):
        raise Problem(400, "无法读取文件，请使用未加密的 XLSX 或 UTF-8 CSV 模板。") from None
