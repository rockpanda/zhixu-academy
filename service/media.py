"""Asset metadata, scope checks and the durable conversion queue."""
import json
import shutil
from pathlib import Path
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

from model import (ASSET, COVER_TYPES, EDIT, audit, course_row, dumps, grants_of, has, owns_scope, require)
from pptx_preview import NO_PREVIEW_MESSAGE, PreviewError, legacy_slide_count

PPTX = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
PDF = "application/pdf"


def shareable(row):
    mime = row["type"]
    return mime in (PDF, PPTX) or mime.startswith("video/")


def manages_all_media(user):
    return any(EDIT in grant["permissions"] and grant["scope"] == "all" for grant in grants_of(user))


def library_accessible(user, row):
    """Editors may open shared course media from the library before attaching."""
    return has(user, EDIT) and (manages_all_media(user) or row["owner"] == user["id"] or shareable(row))


def details(db, key):
    row = db.execute("SELECT body FROM asset_details WHERE asset=?", (key,)).fetchone()
    return json.loads(row[0]) if row else {}


def save_details(db, key, body):
    db.execute("INSERT INTO asset_details VALUES(?,?) ON CONFLICT(asset) DO UPDATE SET body=excluded.body",
               (key,dumps(body)))


def has_pptx_preview(meta):
    # Only PPTX parsing supplies per-page picture counts alongside extracted text.
    slides, pictures = meta.get("slides"), meta.get("pptImages")
    return bool(slides and isinstance(pictures, list) and len(slides) == len(pictures)
                and all(count or page != [f"第 {number} 页", NO_PREVIEW_MESSAGE]
                        for number, (page, count) in enumerate(zip(slides, pictures), 1)))


def repair_pptx_page_counts(db, media_dir):
    corrected = {}
    rows = db.execute("""SELECT a.id, d.body FROM assets a JOIN asset_details d ON a.id=d.asset
                         WHERE a.type=?""", (PPTX,)).fetchall()
    for row in rows:
        key, meta = row["id"], json.loads(row["body"])
        if not ASSET.fullmatch(key) or not meta.get("slides"):
            continue
        try:
            count = legacy_slide_count(media_dir / key, len(meta["slides"]))
        except (OSError, BadZipFile, KeyError, ParseError, PreviewError, RuntimeError):
            continue
        if count is None:
            continue
        corrected[key] = count
        meta["slides"] = meta["slides"][:count]
        if isinstance(meta.get("pptImages"), list):
            meta["pptImages"] = meta["pptImages"][:count]
        save_details(db, key, meta)

    if not corrected:
        return
    for row in db.execute("SELECT id,body,draft FROM courses").fetchall():
        live, draft = json.loads(row["body"]), json.loads(row["draft"]) if row["draft"] else None
        changed = False
        for course in filter(None, (live, draft)):
            for chapter in course["chapters"]:
                count = corrected.get(chapter.get("asset"))
                if chapter["kind"] != "slides" or count is None or len(chapter["slides"]) <= count:
                    continue
                changed = True
                chapter["slides"] = chapter["slides"][:count]
                if isinstance(chapter.get("pptImages"), list):
                    chapter["pptImages"] = chapter["pptImages"][:count]
                if course is live:
                    trim_slide_progress(db, live["id"], chapter["id"], count)
        if changed:
            db.execute("UPDATE courses SET body=?,draft=?,rev=rev+1 WHERE id=?",
                       (dumps(live), dumps(draft) if draft else None, row["id"]))


def trim_slide_progress(db, course, chapter, count):
    rows = db.execute("SELECT person,body FROM records WHERE course=? AND chapter=?",
                      (course, chapter)).fetchall()
    for row in rows:
        progress = json.loads(row["body"])
        if "times" in progress:
            progress["times"] = progress["times"][:count]
        if progress.get("page", 0) >= count:
            progress["page"] = count - 1
        db.execute("UPDATE records SET body=? WHERE person=? AND course=? AND chapter=?",
                   (dumps(progress), row["person"], course, chapter))


def referenced_assets(course):
    return {course.get("cover")} | {
        ch.get(field) for ch in course["chapters"] for field in ("asset","poster","captions")
    }


def asset_index(db, user):
    indexed = {}
    for row in db.execute("SELECT body,draft FROM courses WHERE deleted_at IS NULL"):
        live = json.loads(row["body"])
        if not owns_scope(user,live):
            continue
        for asset in set().union(*(referenced_assets(json.loads(b)) for b in (row["body"],row["draft"]) if b)) - {None}:
            indexed.setdefault(asset, []).append(dict(id=live["id"],title=live["title"]))
    return indexed


def reusable(user, row, indexed):
    return has(user, EDIT) and (
        manages_all_media(user) or row["owner"] == user["id"] or row["id"] in indexed or shareable(row))


def all_references(db, key):
    found = []
    for row in db.execute("SELECT body,draft FROM courses"):
        live = json.loads(row["body"])
        refs = set()
        for raw in filter(None, (row["body"], row["draft"])):
            refs |= referenced_assets(json.loads(raw))
        if key in refs:
            found.append(dict(id=live["id"], title=live["title"]))
    return found


def resource(db,user,key):
    require(isinstance(key,str) and ASSET.fullmatch(key),"资源编号无效。")
    row = db.execute("SELECT * FROM assets WHERE id=?", (key,)).fetchone()
    require(row and reusable(user,row,asset_index(db,user)),"无权使用该资源。",403)
    meta = details(db,key)
    base = dict(asset=key, filename=row["filename"])
    if row["type"].startswith("video/") and meta.get("duration"):
        return dict(base,kind="video",duration=meta["duration"])
    if row["type"] in (PPTX,PDF) and meta.get("slides"):
        return dict(base,kind="slides",slides=meta["slides"],pptImages=meta.get("pptImages"))
    # Media uploaded by older versions can be reused if an authorized course supplies its metadata.
    for row in db.execute("SELECT body,draft FROM courses WHERE deleted_at IS NULL"):
        live = json.loads(row["body"])
        if not owns_scope(user,live):
            continue
        for raw in filter(None,(row["body"],row["draft"])):
            for ch in json.loads(raw)["chapters"]:
                if ch.get("asset") == key:
                    return {k:v for k,v in ch.items() if k != "id"}
    require(False,"该旧资源还没有可复用的章节信息。",409)


def library(db,user):
    require(has(user,EDIT),"没有资源库的访问权限。",403)
    indexed = asset_index(db,user)
    # Include trash/draft refs so delete stays safe across scopes.
    referenced = set()
    for row in db.execute("SELECT body,draft FROM courses"):
        for raw in filter(None, (row["body"], row["draft"])):
            referenced |= referenced_assets(json.loads(raw)) - {None}
    rows = db.execute("SELECT a.*, d.body FROM assets a LEFT JOIN asset_details d ON a.id=d.asset ORDER BY a.id DESC")
    items = []
    for row in rows:
        if not reusable(user,row,indexed):
            continue
        meta = json.loads(row["body"]) if row["body"] else {}
        courses = indexed.get(row["id"], [])
        items.append(dict(id=row["id"], filename=row["filename"], mime=row["type"], size=row["size"],
                          storage=meta.get("status","original"), stage=meta.get("stage"),
                          direct=meta.get("direct", False),
                          quickPreview=row["type"] == PPTX and has_pptx_preview(meta),
                          courses=courses,
                          attachable=shareable(row),
                          deletable=(manages_all_media(user) or row["owner"] == user["id"]) and row["id"] not in referenced))
    return items


def queue_asset(db,user,data):
    key = data.get("id")
    row = db.execute("SELECT * FROM assets WHERE id=?", (key,)).fetchone()
    require(row and reusable(user,row,asset_index(db,user)),"无权管理该资源。",403)
    mime = row["type"]
    require(mime in (PDF,PPTX) or mime.startswith("video/"),"该类型无需转换。")
    meta = details(db,key)
    require(meta.get("status") not in ("working","ready"),"资源已转换或正在处理。",409)
    meta.update(status="queued")
    meta.pop("stage",None)
    save_details(db,key,meta)


def delete_asset(db, user, data, media_dir):
    key = data.get("id")
    require(isinstance(key, str) and ASSET.fullmatch(key), "资源编号无效。")
    row = db.execute("SELECT * FROM assets WHERE id=?", (key,)).fetchone()
    require(row and reusable(user, row, asset_index(db, user)), "无权管理该资源。", 403)
    require(manages_all_media(user) or row["owner"] == user["id"], "仅上传者或全公司管理员可删除资源。", 403)
    refs = all_references(db, key)
    require(not refs, "仍有课程引用该资源，请先从课程中移除后再删除。", 409)
    status = details(db, key).get("status")
    require(status != "working", "资源正在转换，请稍后再删除。", 409)
    db.execute("DELETE FROM asset_details WHERE asset=?", (key,))
    db.execute("DELETE FROM assets WHERE id=?", (key,))
    audit(db, user, "删除资源", row["filename"])
    root = Path(media_dir)
    for path in (root / key, root / (key + ".slides.json")):
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass
    try:
        shutil.rmtree(root.parent / "rendered" / key, ignore_errors=True)
    except OSError:
        pass
    return {"ok": True}


def rendition_status(db,courses):
    assets = set().union(*(referenced_assets(c) for c in courses)) if courses else set()
    return {r["asset"]: {k:info[k] for k in ("kind","pages","quality","direct") if k in info}
            for r in db.execute("SELECT * FROM asset_details")
            if r["asset"] in assets
            for info in [json.loads(r["body"])] if info.get("status") == "ready"}
