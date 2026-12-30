"""Run with Python 3.9+ using only standard library modules."""
import argparse
import fcntl
import getpass
import html
import json
import math
import mimetypes
import os
import re
import secrets
import sys
import tempfile
import time
import traceback
import uuid
from contextlib import closing
from http.cookies import SimpleCookie
from pathlib import Path
from socketserver import ThreadingMixIn
from urllib.parse import parse_qs, unquote
from wsgiref.simple_server import WSGIServer, make_server
from model import *
from accounts import change_password, own_profile, save_profile, user_command
from course_admin import organize_courses, publish_reviewed_course, save_trash_retention
from catalog import catalog_command, catalog_references
import assessment
import engagement
import learning_paths
import media
import onboarding
import operations
import report_export
import sso_dingtalk
import sso_windows
import task_admin
import task_assign
import wechat
from pptx_preview import PreviewError, preview_pptx, read_picture

ROOT=Path(__file__).resolve().parents[1]
PUBLIC=ROOT/"dist"
CONFIG=Path(os.environ.get("ACADEMY_DATA", ROOT/"runtime"))
MIME_PPT=media.PPTX
try:
    COURSE_UPLOAD_MAX_BYTES = int(os.environ.get("ACADEMY_COURSE_UPLOAD_MAX_GIB", "5")) * 1024 ** 3
    if COURSE_UPLOAD_MAX_BYTES <= 0:
        raise ValueError
except ValueError as error:
    raise ValueError("ACADEMY_COURSE_UPLOAD_MAX_GIB 必须是正整数。") from error
MIMES={".pptx":MIME_PPT,".pdf":media.PDF,".webm":"video/webm",".mp4":"video/mp4",".vtt":"text/vtt"}
UPLOAD_CHUNK_BYTES=256*1024*1024
PART_ID=re.compile(r"[0-9a-f]{32}")
MEDIA_WORKER=os.environ.get("ACADEMY_MEDIA_WORKER")=="1"
PUBLIC_ORIGIN=os.environ.get("ACADEMY_PUBLIC_ORIGIN","").rstrip("/")
VERSION_FILE = Path(__file__).resolve().parents[1] / "VERSION"
SITE_VERSION = os.environ.get("ACADEMY_VERSION") or (VERSION_FILE.read_text().strip() if VERSION_FILE.is_file() else "unknown")
SAMPLE_POSTERS={str(Path(name).with_suffix(".jpg")): name for name in SAMPLE_MEDIA}
STATUSES={200:"OK",201:"Created",202:"Accepted",206:"Partial Content",303:"See Other",400:"Bad Request",401:"Unauthorized",403:"Forbidden",404:"Not Found",405:"Method Not Allowed",409:"Conflict",413:"Payload Too Large",416:"Range Not Satisfiable",429:"Too Many Requests",500:"Internal Server Error",503:"Service Unavailable"}
def reply(status,body=b"",kind="application/json; charset=utf-8",headers=()):
    if not isinstance(body,bytes):body=body.encode("utf-8")
    return status,[("Content-Type",kind),("Content-Length",str(len(body))),*headers],[body]

def json_reply(value,status=200):return reply(status,dumps(value))
def redirect(path,extra=()):return reply(303,b"","text/plain",[("Location",path),*extra])
def cookie_token(env):
    h=SimpleCookie()
    try:h.load(env.get("HTTP_COOKIE",""))
    except Exception:return ""
    return h["academy_session"].value if "academy_session" in h else ""

def user_for(db,env):
    token=hashlib.sha256(cookie_token(env).encode()).hexdigest()
    row = db.execute(
        """SELECT u.id,u.name,u.dept,u.role,u.roles,u.managed_depts,
        (u.must_change_password AND NOT s.via_sso) AS must_change_password FROM sessions s JOIN users u ON s.user_id=u.id
        WHERE s.token=? AND s.expires>? AND u.status='active'""",
        (token, time.time()),
    ).fetchone()
    if row:
        return access_for(db, row)

def content_length(env, maximum, limit_message="上传内容超出本次试用限制。"):
    try:
        length = int(env.get("CONTENT_LENGTH") or 0)
    except ValueError:
        raise Problem(400, "无效的请求长度。")
    require(length >= 0, "无效的请求长度。")
    require(length <= maximum, limit_message, 413)
    return length

def data_in(env, maximum):
    return env["wsgi.input"].read(content_length(env, maximum))

def login_page(db,error="",status=200):
    settings = login_copy(db)
    copy = {key:html.escape(settings[key]) for key in ("siteTitle","formTitle","message")}
    brand = (
        f'<img class="login-brand-image" src="/login-logo?v={settings["revision"]}" alt="{copy["siteTitle"]} Logo">'
        if settings["hasLogo"] else
        '<div class="loginbrand oen-lockup" role="img" aria-label="语景橙 Orange English">'
        '<span class="oen-wordmark" aria-hidden="true"><strong>语景橙</strong><small>ORANGE<br>ENGLISH</small></span></div>'
    )
    alert = f'<p class="error" role="alert">{html.escape(error)}</p>' if error else ""
    asset_v = (PUBLIC / "style.css").stat().st_mtime_ns
    revision = int(settings["revision"])
    scene = []
    if settings["hasBackdrop"]:
        scene.append(
            '.login-backdrop{background-image:linear-gradient(165deg,rgba(255,249,242,.18),rgba(255,236,214,.22)),'
            f'url("/login-bg.jpg?v={revision}")}}'
        )
    if settings["hasPanel"]:
        scene.append(f'.loginintro,.loginpage .loginintro{{background-image:url("/login-panel.jpg?v={revision}")}}')
    scene_css = f"<style>{''.join(scene)}</style>" if scene else ""
    links = []
    if sso_windows.configuration(CONFIG, PUBLIC_ORIGIN):
        links.append('<a class="btn login-sso-btn" href="/auth/windows">Windows 登录</a>')
    if sso_dingtalk.configured(db):
        links.append('<a class="btn login-sso-btn" href="/auth/dingtalk">钉钉登录</a>')
    alternatives = ('<p class="footnote login-sso-divider">或</p><div class="login-alternatives">'
                    + "".join(links) + "</div>") if links else ""
    body = f"""<!doctype html>
<html lang="zh-CN">
<head>
 <meta charset="utf-8">
 <meta name="viewport" content="width=device-width,initial-scale=1">
 <meta name="theme-color" content="#ff6600">
 <title>{copy['siteTitle']}</title>
 <link rel="stylesheet" href="/style.css?v={asset_v}">
 {scene_css}
</head>
<body class="login-screen">
 <div class="login-backdrop" aria-hidden="true"></div>
 <main class="loginpage">
  <div class="loginintro" aria-hidden="true"></div>
  <section class="loginform" aria-label="登录">
   <div class="loginmast">{brand}</div>
   <div class="login-title-slot">{f'<h2>{copy["formTitle"]}</h2>' if settings["formTitle"] else ''}</div>
   <div class="login-message-slot">{f'<p class="footnote">{copy["message"]}</p>' if settings.get("message") else ''}</div>
   <form id="login-form" action="/login" method="post">
    <label class="field">账号<input name="username" autocomplete="username" required autofocus placeholder="请输入账号"></label>
    <label class="field">密码<input name="password" type="password" autocomplete="current-password" enterkeyhint="go" required placeholder="请输入密码"></label>
    {alert}
    <button type="submit" class="btn primary">登录</button>
   </form>
   {alternatives}
  </section>
 </main>
 <script>
  const loginForm = document.getElementById('login-form');
  document.addEventListener('keydown', event => {{
   if (event.key !== 'Enter' || event.isComposing || event.defaultPrevented ||
       event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
   const {{username, password}} = loginForm.elements;
   const atPage = event.target === document.body || event.target === document.documentElement;
   if (event.target !== username && event.target !== password && !(atPage && username.value && password.value)) return;
   event.preventDefault();
   if (!event.repeat) loginForm.requestSubmit();
  }});
 </script>
</body>
</html>"""
    return reply(status,body,"text/html; charset=utf-8")


def login(db,env):
    vals=parse_qs(data_in(env,8192).decode(),max_num_fields=4)
    name=vals.get("username",[""])[0];password=vals.get("password",[""])[0]
    key=env.get("REMOTE_ADDR","local")+":"+name[:60];now=time.time()
    db.execute("DELETE FROM throttle WHERE expires<=?",(now,))
    prior=db.execute("SELECT count FROM throttle WHERE key=?",(key,)).fetchone()
    if prior and prior[0]>=12:return login_page(db,"登录失败次数过多，请在 10 分钟后重试。",429)
    u=db.execute("SELECT * FROM users WHERE id=? FOR UPDATE",(name,)).fetchone()
    actual=pw_hash(password,u["salt"] if u else "00"*16)
    if not u or u["status"] != "active" or not hmac.compare_digest(actual,u["pw"]):
        db.execute("INSERT INTO throttle VALUES(?,1,?) ON CONFLICT(key) DO UPDATE SET count=count+1",(key,now+600))
        return login_page(db,"账号或密码有误。",401)
    db.execute("DELETE FROM throttle WHERE key=?",(key,));db.execute("DELETE FROM sessions WHERE expires<=?",(now,))
    token=secrets.token_urlsafe(36);db.execute("INSERT INTO sessions(token,user_id,expires) VALUES(?,?,?)",(hashlib.sha256(token.encode()).hexdigest(),u["id"],now+12*3600));audit(db,u,"登录",name)
    secure="; Secure" if env["wsgi.url_scheme"]=="https" or PUBLIC_ORIGIN.startswith("https://") else ""
    return redirect("/change-password" if u["must_change_password"] else "/",[("Set-Cookie","academy_session="+token+"; Path=/; HttpOnly; SameSite=Strict; Max-Age=43200"+secure)])

def password_form(user, error="", status=200):
    required = user["must_change_password"]
    title = "请设置新密码" if required else "修改密码"
    hint = "首次登录或重置密码后，请先修改临时密码。" if required else "修改成功后，所有设备都需要重新登录。"
    cancel = ('<form action="/logout" method="post"><button class="linkbtn">退出登录</button></form>'
              if required else '<a class="linkbtn" href="/#/profile">返回个人设置</a>')
    return reply(status, f"""<!doctype html><html lang="zh-CN">
    <head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>{title}</title><link rel="stylesheet" href="/style.css"></head>
    <body class="login-screen"><main class="loginpage">
    <div class="loginintro" aria-hidden="true"></div><section class="loginform">
    <h2>{title}</h2><p class="footnote">{hint}</p>
    <form method="post" action="/change-password">
    <input type="hidden" name="username" autocomplete="username" value="{html.escape(user['id'])}">
    <label class="field">当前密码<input type="password" autocomplete="current-password" name="current" required autofocus></label>
    <label class="field">新密码<input type="password" name="password" autocomplete="new-password" minlength="8" maxlength="128" required></label>
    <small>{PASSWORD_REQUIREMENTS}</small>
    <label class="field">确认新密码<input type="password" name="confirmation" autocomplete="new-password" required></label>
    <p class="error" role="alert">{html.escape(error)}</p>
    <button type="submit" class="btn primary">保存并重新登录</button></form>{cancel}
    </section></main></body></html>""", "text/html; charset=utf-8")


def password_request(db, user, env):
    if env["REQUEST_METHOD"] != "POST":
        return password_form(user)
    form = parse_qs(data_in(env, 8192).decode(), max_num_fields=4)
    key = "password-change:" + user["id"]
    now = time.time()
    db.execute("DELETE FROM throttle WHERE expires<=?", (now,))
    attempts = db.execute("SELECT count FROM throttle WHERE key=?", (key,)).fetchone()
    if attempts and attempts[0] >= 10:
        return password_form(user, "尝试次数过多，请稍后再试。", 429)
    try:
        change_password(db, user, *(form.get(field, [""])[0] for field in ("current","password","confirmation")))
    except Problem as exc:
        db.execute("INSERT INTO throttle VALUES(?,1,?) ON CONFLICT(key) DO UPDATE SET count=count+1", (key, now+600))
        return password_form(user, str(exc), exc.status)
    db.execute("DELETE FROM throttle WHERE key=?", (key,))
    db.commit()
    from bootstrap import clear_initial_password
    clear_initial_password(CONFIG, user["id"])
    return redirect("/login", [("Set-Cookie", "academy_session=; Path=/; Max-Age=0; HttpOnly; SameSite=Strict")])


def file_response(env,path,mime,name=None):
    require(path.is_file(),"资源不存在。",404);size=path.stat().st_size;start,end=0,size-1;status=200
    headers=[("Content-Type",mime),("Accept-Ranges","bytes")]
    if name:
        from urllib.parse import quote
        headers.append(("Content-Disposition","attachment; filename*=UTF-8''"+quote(name,safe="")))
    r=env.get("HTTP_RANGE")
    if r:
        m=re.fullmatch(r"bytes=(\d*)-(\d*)",r);require(m and (m[1] or m[2]),"无效的资源范围。",416)
        if m[1]:start=int(m[1]);end=min(end,int(m[2])) if m[2] else end
        else:start=max(0,size-int(m[2]))
        if not 0<=start<=end<size:return reply(416,b"",mime,[("Content-Range",f"bytes */{size}")])
        status=206;headers.append(("Content-Range",f"bytes {start}-{end}/{size}"))
    headers.append(("Content-Length",str(end-start+1)))
    def stream():
        with path.open("rb") as f:
            f.seek(start);left=end-start+1
            while left:
                chunk=f.read(min(left,65536))
                if not chunk:break
                left-=len(chunk);yield chunk
    return status,headers,stream() if env["REQUEST_METHOD"]!="HEAD" else []

def asset_allowed(db,u,field,key,download=False):
    def references(item):
        if field == "cover":
            return item.get("cover") == key or any(ch.get("poster") == key for ch in item["chapters"])
        return any(ch.get(field) == key for ch in item["chapters"])

    for row in db.execute("SELECT body,draft FROM courses WHERE deleted_at IS NULL"):
        c=json.loads(row["body"])
        if owns_scope(u,c):
            for item in [c]+([json.loads(row["draft"])] if row["draft"] else []):
                if references(item):return True
        if shared(u,c) and (not download or c.get("download")) and references(c):return True
    return False

def upload_limits(ext, mime):
    is_cover = ext in COVER_TYPES
    if is_cover:
        return 5 * 1024 ** 2, "5 MB"
    if mime == "text/vtt":
        return 1024 ** 2, "1 MB"
    return COURSE_UPLOAD_MAX_BYTES, f"{COURSE_UPLOAD_MAX_BYTES // 1024 ** 3} GiB"

def read_body(env, size, dest):
    remaining = size
    with dest.open("wb") as target:
        while remaining:
            chunk = env["wsgi.input"].read(min(1024 * 1024, remaining))
            require(chunk, "上传中断，文件未接收完整，请重试。")
            target.write(chunk)
            remaining -= len(chunk)

def sweep_upload_parts(files):
    now = time.time()
    for path in files.glob(".part-*"):
        try:
            if now - path.stat().st_mtime > 2 * 86400:
                path.unlink()
        except OSError:
            pass

def header_int(env, name):
    try:
        return int(env.get(name, ""))
    except ValueError:
        raise Problem(400, "上传位置无效。")

def store_pending(db, env, user, pending, filename, mime, size):
    files = CONFIG / "media"
    key = str(uuid.uuid4())
    original = files / key
    page_index = files / (key + ".slides.json")
    stored = False
    is_cover = Path(filename).suffix.lower() in COVER_TYPES
    try:
        result = {"id": key}
        detail = {}
        if is_cover:
            require(cover_matches(pending.read_bytes(), mime), "封面图片格式无效。")
        if mime == MIME_PPT:
            try:
                slides, pictures = preview_pptx(pending)
            except PreviewError as error:
                raise Problem(400, str(error)) from error
            result.update(slides=slides, pptImages=[len(parts) for parts in pictures])
            detail.update(slides=result["slides"],pptImages=result["pptImages"])
            result["quickPreview"] = media.has_pptx_preview(detail)
            page_index.write_text(dumps(pictures), encoding="utf-8")
        elif mime == media.PDF:
            from worker import pages_for_pdf
            import subprocess
            with pending.open("rb") as source:
                require(source.read(5)==b"%PDF-","请选择有效的 PDF 文件。")
            try:
                pages = pages_for_pdf(pending)
            except (ValueError,OSError,subprocess.SubprocessError):
                raise Problem(400,"PDF 无法预览，请检查文件或移除密码保护。")
            slides = [[f"第 {page} 页"] for page in range(1,pages+1)]
            result.update(slides=slides)
            detail.update(slides=slides)
        elif mime == "text/vtt":
            require(pending.read_text(encoding="utf-8-sig").startswith("WEBVTT"),"请选择有效的 WebVTT 字幕。")
        elif mime.startswith("video/"):
            if MEDIA_WORKER:
                from worker import inspect_video
                metadata = inspect_video(pending, mime)
                require(metadata, "无法读取视频。请检查文件是否完整，且格式与扩展名一致。")
                detail.update(metadata)
                result["duration"] = metadata["duration"]
            elif env.get("HTTP_X_VIDEO_DURATION"):
                seconds = float(env["HTTP_X_VIDEO_DURATION"])
                require(math.isfinite(seconds) and 0<seconds<86400,"视频时长无效。")
                detail["duration"] = seconds
        if MEDIA_WORKER and (mime in (MIME_PPT, media.PDF) or mime.startswith("video/")):
            status = "direct" if detail.get("direct") else "queued"
            detail["status"] = result["status"] = status

        # Open the SQLite write transaction only after streaming and parsing.
        db.execute("BEGIN IMMEDIATE")
        active = user_for(db, env)
        require(active and active["id"] == user["id"] and allowed_editor(active), "登录已过期或上传权限已变更。", 403)
        pending.replace(original)
        created = dt.datetime.now(dt.timezone.utc).isoformat()
        db.execute(
            "INSERT INTO assets(id,owner,filename,type,size,created) VALUES(?,?,?,?,?,?)",
            (key, user["id"], filename, mime, size, created),
        )
        if detail:
            media.save_details(db,key,detail)
        db.commit()
        stored = True
        return json_reply(result, 201)
    finally:
        if not stored:
            page_index.unlink(missing_ok=True)
            original.unlink(missing_ok=True)
            pending.unlink(missing_ok=True)

def upload_chunk(db, env, user, filename, mime, limit, label):
    upload_id = env.get("HTTP_X_UPLOAD_ID", "")
    require(PART_ID.fullmatch(upload_id), "上传编号无效。")
    offset = header_int(env, "HTTP_X_UPLOAD_OFFSET")
    total = header_int(env, "HTTP_X_UPLOAD_TOTAL")
    require(0 < total <= limit, f"此文件超过上传上限 {label}。", 413)
    size = content_length(env, min(UPLOAD_CHUNK_BYTES, total), "单个上传片段过大。")
    require(offset >= 0 and offset + size <= total, "上传位置无效。")
    files = CONFIG / "media"
    files.mkdir(parents=True, exist_ok=True)
    sweep_upload_parts(files)
    part = files / f".part-{upload_id}"
    meta = files / f".part-{upload_id}.json"
    incoming = files / f".part-{upload_id}.incoming"
    lock_path = files / f".part-{upload_id}.lock"
    try:
        read_body(env, size, incoming)
        require(incoming.stat().st_size == size, "上传中断，文件未接收完整，请重试。")
        done = files / f".part-{upload_id}.done"
        with lock_path.open("a") as lock:
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
            if done.is_file():
                return json_reply(json.loads(done.read_text(encoding="utf-8")), 201)
            if offset == 0:
                part.unlink(missing_ok=True)
                meta.write_text(json.dumps({"owner": user["id"], "filename": filename, "total": total}), encoding="utf-8")
            else:
                require(meta.is_file(), "上传已失效，请重新上传。", 409)
                saved = json.loads(meta.read_text(encoding="utf-8"))
                require(saved.get("owner") == user["id"], "无权继续该上传。", 403)
                require(saved.get("filename") == filename and saved.get("total") == total, "上传信息不一致。")
            current = part.stat().st_size if part.is_file() else 0
            if current == offset:
                with part.open("ab") as target, incoming.open("rb") as source:
                    while True:
                        block = source.read(1024 * 1024)
                        if not block:
                            break
                        target.write(block)
                received = part.stat().st_size
            elif current == total:
                received = current
            else:
                return json_reply({"error": "上传位置不一致，请从已接收的位置继续。", "received": current}, 409)
            if received < total:
                return json_reply({"received": received, "total": total}, 202)
            try:
                result = store_pending(db, env, user, part, filename, mime, total)
            except Exception:
                meta.unlink(missing_ok=True)
                raise
            status, _headers, chunks = result
            if status == 201:
                done.write_text(chunks[0].decode(), encoding="utf-8")
                meta.unlink(missing_ok=True)
            return result
    finally:
        incoming.unlink(missing_ok=True)

def upload_asset(db, env, user):
    require(allowed_editor(user), "无权上传课件。", 403)
    filename = Path(unquote(env.get("HTTP_X_FILE_NAME", ""))).name
    ext = Path(filename).suffix.lower()
    mime = MIMES.get(ext) or COVER_TYPES.get(ext)
    require(mime and len(filename) <= 240, "支持 MP4、WebM、PPTX、PDF、VTT 与 JPG、PNG、WebP 封面。")
    require(mime != media.PDF or MEDIA_WORKER,"PDF 预览需要启用容器版转换服务。")
    limit, label = upload_limits(ext, mime)
    if env.get("HTTP_X_UPLOAD_ID"):
        return upload_chunk(db, env, user, filename, mime, limit, label)
    size = content_length(env, limit, f"此文件超过上传上限 {label}。")
    require(size > 0, "文件为空。")
    files = CONFIG / "media"
    files.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=files, prefix=".upload-", delete=False) as target:
        pending = Path(target.name)
    try:
        read_body(env, size, pending)
        return store_pending(db, env, user, pending, filename, mime, size)
    except Exception:
        pending.unlink(missing_ok=True)
        raise


def slide_image(db, env, user, path):
    match = re.fullmatch(r"/api/slide-image/([0-9a-f-]{36})/(\d{1,4})/([0-2])", path)
    require(match, "PPT 图片不存在。", 404)
    key, page, image = match.groups()
    record = db.execute("SELECT * FROM assets WHERE id=?", (key,)).fetchone()
    require(record and record["type"] == MIME_PPT, "PPT 图片不存在。", 404)
    require(media.library_accessible(user, record) or asset_allowed(db, user, "asset", key),
            "没有该课件的访问权限。", 403)
    slides = media.details(db, key).get("slides")
    require(slides is None or int(page) < len(slides), "PPT 图片不存在。", 404)
    source = CONFIG / "media" / key
    try:
        pages = json.loads(source.with_suffix(".slides.json").read_text(encoding="utf-8"))
        name = pages[int(page)][int(image)]
    except (OSError, IndexError, ValueError):
        raise Problem(404, "PPT 图片不存在。")
    picture = read_picture(source, name)
    require(picture, "这张图片无法在线预览。", 404)
    data, mime = picture
    return reply(200, data, mime)


def request_origin(env):
    if PUBLIC_ORIGIN:
        return PUBLIC_ORIGIN
    host = env.get("HTTP_HOST", "").strip()
    if not host:
        return ""
    return env.get("wsgi.url_scheme", "http") + "://" + host

def site_snapshot(db,user,public_origin=""):
    conf = operations.settings(db)
    announcements = operations.announcements(db,user)
    operations.sync_announcement_notices(db,user,announcements)
    current = snapshot(db,user,conf["reminderDays"])
    current["user"]["profile"] = own_profile(db, user)
    current["user"]["wechatNotices"] = wechat.ENABLED
    state = current["state"]
    state["siteSettings"] = conf
    state["announcements"] = announcements
    state["certificates"] = assessment.own_certificates(db,user)
    state["operationsManager"] = operations.operations_manager(user)
    live = operations.stored_rows(db,"live_sessions")
    state["liveSessions"] = [item for item in live if item["published"] and item["audience"] in ("全公司",user["dept"])]
    if state["operationsManager"]:
        state["managedLive"] = live
    paths = learning_paths.visible_paths(db, user)
    state["paths"] = [item for item in paths if item.get("published") and item.get("audience") in ("全公司", user["dept"])]
    if learning_paths.can_manage_paths(user):
        state["managedPaths"] = paths
    state["dingtalkSso"] = sso_dingtalk.configured(db)
    if is_super(user):
        state["siteVersion"] = SITE_VERSION
        state["dingtalkDeptMap"] = sso_dingtalk.list_dept_map(db)
        state["dingtalkStatus"] = sso_dingtalk.public_status(db, public_origin or PUBLIC_ORIGIN)
    state["renditions"] = media.rendition_status(db,state["courses"])
    current["supportsConversion"] = MEDIA_WORKER
    current["courseUploadMaxBytes"] = COURSE_UPLOAD_MAX_BYTES
    return current

def rendered_asset(db,env,user,path):
    match=re.fullmatch(
        r"/api/stream/([0-9a-f-]{36})/(master\.m3u8|(?:standard|high)\.(?:mp4|m3u8)|(?:standard|high)-\d{5}\.ts|poster\.jpg|page-[1-9]\d{0,3}\.jpg)",path
    )
    require(match,"资源不存在。",404)
    key,name=match.groups()
    row=db.execute("SELECT * FROM assets WHERE id=?",(key,)).fetchone()
    require(row and media.details(db,key).get("status")=="ready","预览资源尚未就绪。",404)
    require(media.library_accessible(user, row) or asset_allowed(db,user,"asset",key),"没有该资源的访问权限。",403)
    mime={".mp4":"video/mp4",".jpg":"image/jpeg",".m3u8":"application/vnd.apple.mpegurl",".ts":"video/mp2t"}
    file=CONFIG/"rendered"/key/name
    require(file.is_file(),"预览资源不存在。",404)
    return file_response(env,file,mime[file.suffix])

EXTRA_COMMANDS = {
    "profile":save_profile,
    "study-start":start_study,
    "catalog":catalog_command,
    "announcement":operations.save_announcement,
    "discussion":operations.submit_discussion,
    "moderation":operations.moderate,
    "reject-course":operations.reject_course,
    "quiz":assessment.save_quiz,
    "take-quiz":assessment.take_quiz,
    "live":engagement.save_live,
    "reward":engagement.save_reward,
    "redeem":engagement.redeem,
    "fulfill":engagement.fulfill,
    "site-settings":operations.save_site_settings,
    "path":learning_paths.save_path,
    "onboarding-pack":onboarding.save,
    "onboarding-pack-archive":onboarding.archive,
    "dingtalk-dept-map":sso_dingtalk.save_dept_map,
    "dingtalk-config":sso_dingtalk.save_config,
    "dingtalk-test":sso_dingtalk.test_connection,
    "dingtalk-departments":sso_dingtalk.list_remote_departments,
}

def command(db,u,name,v):
    if name == "backups":
        import backup_jobs
        return backup_jobs.command(CONFIG, db, u, v)
    if name == "personnel":
        from personnel import personnel_command
        return personnel_command(db, u, v)
    if name == "task-assignment-preview":
        return task_assign.preview(db, u, v)
    if name == "task-assignment":
        return task_assign.create(db, u, v)
    if name == "course-organize":
        return organize_courses(db,u,v)
    if name == "course-trash-settings":
        require(MEDIA_WORKER, "自动清理需要后台服务。", 409)
        return save_trash_retention(db,u,v)
    if name == "feature-course":
        return feature_course(db,u,v)
    if name == "login-copy":
        return save_login_copy(db,u,v)
    if name in ("account", "account-password", "role-policy"):
        return user_command(db, u, name, v)
    if name in EXTRA_COMMANDS:
        return EXTRA_COMMANDS[name](db,u,v) or {"ok":True}
    if name == "queue-asset":
        require(MEDIA_WORKER,"需要启用容器版转换服务。")
        return media.queue_asset(db,u,v)
    if name == "delete-asset":
        return media.delete_asset(db, u, v, CONFIG / "media")
    if name == "delete-assets":
        return media.delete_assets(db, u, v, CONFIG / "media")
    if name == "library-category":
        return media.save_library_category(db, u, v)
    if name == "library-rename":
        return media.rename_asset(db, u, v)
    if name == "library-categorize":
        return media.categorize_asset(db, u, v)
    if name=="course":return save_course(db,u,v)
    if name=="course-review-publish":return publish_reviewed_course(db,u,v)
    elif name in ("unpublish", "republish"):
        row, course = course_row(db, v.get("id"))
        republishing = name == "republish"
        label = "上架" if republishing else "下架"
        require(has(u, PUBLISH) and owns_scope(u, course), f"无权{label}该课程。", 403)
        require(v.get("revision") == row["rev"], "课程已更新，请刷新后重试。", 409)
        previous = "已下架" if republishing else "已发布"
        require(course["status"] == previous, f"只有{previous}课程才能{label}。", 409)
        if republishing:
            require(course.get("version", 0) > 0, "这门课程还没有已发布版本，请先完成审核发布。", 409)
        course["status"] = "已发布" if republishing else "已下架"
        db.execute("UPDATE courses SET body=?,rev=rev+1 WHERE id=?", (dumps(course), course["id"]))
        audit(db, u, label, course["id"])
    elif name=="task":
        require(has(u, ASSIGN),"无权指派任务。",403)
        db.execute("SELECT id FROM courses WHERE id=? FOR UPDATE", (v.get("course"),))
        _,c=course_row(db,v.get("course"))
        require(can_assign_course(u, c), "课程不在任务指派范围内。", 403)
        require(c["status"]=="已发布","课程尚未发布。");due=dt.date.fromisoformat(v.get("due",""));require(due.isoformat()>=today(),"截止日期已过。")
        require(isinstance(v.get("people"),list) and all(isinstance(p,str) for p in v["people"]),"请选择指派人员。")
        ids=sorted({u["id"] if p=="me" else p for p in v["people"]});require(0<len(ids)<=500,"请选择 1 至 500 名人员。")
        for p in ids:
            who=db.execute("SELECT id,dept,status FROM users WHERE id=?",(p,)).fetchone()
            require(who and who["status"] == "active" and can_assign_to(u,who) and shared(who,c),
                    "部分人员未启用或超出指派范围。",403)
        # Client-generated IDs make a repeated submit idempotent.
        key=v.get("id","");require(ID.fullmatch(key),"任务编号无效。")
        old=db.execute("SELECT body FROM tasks WHERE id=?",(key,)).fetchone()
        if old:
            require(json.loads(old[0])["creator"]==u["id"],"任务编号冲突。",409);return
        title = v.get("title", "")
        require(isinstance(title, str) and len(title.strip()) <= 100, "任务名称最多填写 100 字。")
        task_assign.write_task(db, u, c, key, ids, dict(due=due.isoformat(), late=v.get("late") is True),
                               title=title.strip() or c["title"])
    elif name=="remind":
        return task_admin.remind(db, u, v.get("id"))
    elif name=="task-change":
        return task_admin.change(db, u, v)
    elif name=="progress":
        record = progress(db,u,v)
        if record["done"]:
            engagement.award_course(db,u,course_row(db,v.get("course"))[1])
        return {"record":record}
    elif name=="note":
        _, course = course_row(db, v.get("course"))
        require(shared(u, course), "无权访问该课程。", 403)
        chapter = v.get("chapter")
        require(any(ch["id"] == chapter for ch in course["chapters"]), "章节不存在。")
        value = v.get("value")
        require(isinstance(value, str) and 0 < len(value.strip()) <= 8000, "请输入 1–8000 字的笔记。")
        value = value.strip()
        request_id = v.get("requestId")
        if request_id is None:
            request_id = uuid.uuid4().hex
        require(isinstance(request_id, str) and ID.fullmatch(request_id), "笔记请求编号无效。")
        key = (course["id"], chapter, u["id"], request_id)
        saved_at = dt.datetime.now(dt.timezone.utc).isoformat()
        db.execute("""INSERT INTO lesson_notes(course,chapter,person,request_id,value,saved_at) VALUES(?,?,?,?,?,?)
                      ON CONFLICT(course,chapter,person,request_id) DO NOTHING""", (*key,value,saved_at))
        saved = db.execute("""SELECT id,value,saved_at FROM lesson_notes
                              WHERE course=? AND chapter=? AND person=? AND request_id=?""", key).fetchone()
        require(saved["value"] == value, "笔记请求已用于保存其他内容。", 409)
        return {"ok":True, "id":saved["id"], "value":saved["value"], "savedAt":saved["saved_at"]}
    elif name=="fav":
        _,c=course_row(db,v.get("course"));require(shared(u,c),"无权访问该课程。",403)
        db.execute("INSERT OR REPLACE INTO personal VALUES(?,?,?,?)",
                   (u["id"],name,c["id"],"1" if v.get("value") else "0"))
    elif name=="read":
        if v.get("id") is None:db.execute("UPDATE notices SET seen=1 WHERE person=?",(u["id"],))
        else:db.execute("UPDATE notices SET seen=1 WHERE person=? AND id=?",(u["id"],v["id"]))
    else:raise Problem(404,"接口不存在。")
    return {"ok":True}

def dingtalk_fail(db, message, status):
    status, headers, body = login_page(db, message, status)
    headers.append(sso_dingtalk.clear_state_cookie())
    return status, headers, body

def routes(db,env):
    path=env.get("PATH_INFO","/");method=env["REQUEST_METHOD"]
    if method=="POST":
        origin=env.get("HTTP_ORIGIN");actual=PUBLIC_ORIGIN or env["wsgi.url_scheme"]+"://"+env.get("HTTP_HOST","")
        require(not origin or origin==actual,"请求来源不匹配。",403)
        if path != "/api/upload":
            db.execute("BEGIN IMMEDIATE")
    else:require(method in ("GET","HEAD"),"请求方法无效。",405)
    if path=="/healthz" and method!="POST":
        db.execute("SELECT 1 FROM users LIMIT 1").fetchone()
        return json_reply({"ready":True})
    if path=="/login":return login(db,env) if method=="POST" else login_page(db)
    if path == "/integrations/windows/sync":
        require(not (CONFIG/".recovery-hold").exists(), "恢复验收中，暂不接收同步。", 503)
        from windows_sync import synchronize
        require(method == "POST", "请求方法无效。", 405)
        require(env.get("CONTENT_TYPE","").split(";")[0] == "application/json", "请提交 JSON。")
        return json_reply(synchronize(db, CONFIG, env, PUBLIC_ORIGIN, json.loads(data_in(env, 512*1024))))
    if path in ("/auth/windows", "/auth/windows/attest", "/auth/windows/callback"):
        cfg = sso_windows.configuration(CONFIG, PUBLIC_ORIGIN)
        require(cfg, "未启用 Windows 登录。", 503)
        require("https://" + env.get("HTTP_HOST", "").lower() == PUBLIC_ORIGIN.lower(),
                "请从学堂正式地址登录。", 403)
        if path == "/auth/windows/attest":
            require(method == "POST", "请求方法无效。", 405)
            require(env.get("CONTENT_TYPE", "").split(";")[0] == "application/json", "请提交 JSON。")
            return json_reply(sso_windows.attest(db, cfg, env, json.loads(data_in(env, 2048))))
        require(method == "GET", "请求方法无效。", 405)
        if path == "/auth/windows":
            endpoint, cookie = sso_windows.start(db, cfg)
            return redirect(endpoint, [cookie, ("Referrer-Policy", "no-referrer")])
        code = parse_qs(env.get("QUERY_STRING", "")).get("code", [""])[0]
        user = sso_windows.finish(db, cfg, env, code)
        if not user:
            status, headers, body = login_page(db, "Windows 登录已失效或账号不可用，请重试或联系管理员。", 401)
        else:
            status, headers, body = redirect("/", create_sso_session(
                db, user, env, PUBLIC_ORIGIN, action="Windows 登录"))
        headers.insert(0, ("Set-Cookie", sso_windows.COOKIE + "=; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=0"))
        headers.append(("Referrer-Policy", "no-referrer"))
        return status, headers, body
    if path=="/auth/dingtalk" and method!="POST":
        require(sso_dingtalk.configured(db), "未启用钉钉登录。", 503)
        origin = request_origin(env)
        state = sso_dingtalk.new_state()
        sso_dingtalk.remember_state(db, state)
        return redirect(
            sso_dingtalk.authorize_url(origin, state, sso_dingtalk.active_config(db)),
            [sso_dingtalk.state_cookie(state, env, origin)],
        )
    if path=="/auth/dingtalk/callback" and method!="POST":
        query = parse_qs(env.get("QUERY_STRING",""), max_num_fields=8)
        presented = query.get("state", [""])[0]
        if not sso_dingtalk.state_matches(env, presented) or not sso_dingtalk.consume_state(db, presented):
            return dingtalk_fail(db, "钉钉登录已失效，请从登录页重新进入。", 401)
        code = query.get("code", [""])[0] or ("mock" if sso_dingtalk.SSO_MOCK and query.get("mock") else "")
        if not code:
            return dingtalk_fail(db, "钉钉授权失败，请重试。", 400)
        try:
            profile = sso_dingtalk.exchange_user(code, sso_dingtalk.active_config(db))
            user = sso_dingtalk.upsert_user(db, profile)
            status, headers, body = redirect("/", create_sso_session(db, user, env, PUBLIC_ORIGIN, action="钉钉登录"))
            headers.append(sso_dingtalk.clear_state_cookie())
            return status, headers, body
        except Problem as err:
            return dingtalk_fail(db, str(err), err.status if err.status in STATUSES else 400)
        except Exception:
            traceback.print_exc()
            return dingtalk_fail(db, "钉钉登录失败，请稍后重试。", 401)
    if path=="/login-logo" and method!="POST":
        logo=db.execute("SELECT logo,logo_mime FROM login_copy WHERE id=1 AND logo IS NOT NULL").fetchone()
        require(logo,"Logo 不存在。",404)
        return reply(200,logo["logo"],logo["logo_mime"])
    if path=="/style.css" and method!="POST":return file_response(env,PUBLIC/"style.css","text/css")
    if path in ("/login-bg.jpg","/login-panel.jpg") and method!="POST":
        column = "backdrop" if path=="/login-bg.jpg" else "panel"
        custom=db.execute(
            f"SELECT {column} AS image,{column}_mime AS mime FROM login_copy WHERE id=1 AND {column} IS NOT NULL"
        ).fetchone()
        if custom and custom["image"] is not None:
            return reply(200, custom["image"], custom["mime"] or "image/jpeg")
        return file_response(env,PUBLIC/"assets"/path.lstrip("/"),"image/jpeg")
    u=user_for(db,env)
    if not u:
        if path.startswith("/api/"):raise Problem(401,"登录已过期，请重新登录。")
        return redirect("/login")
    if path=="/logout" and method=="POST":
        db.execute("DELETE FROM sessions WHERE token=?",(hashlib.sha256(cookie_token(env).encode()).hexdigest(),));return redirect("/login",[("Set-Cookie","academy_session=; Path=/; Max-Age=0; HttpOnly; SameSite=Strict")])
    if path == "/change-password":
        return password_request(db, u, env)
    if u["must_change_password"]:
        if path.startswith("/api/"):
            raise Problem(403, "请先修改临时密码。")
        return redirect("/change-password")
    def vue_entry(index):
        style = PUBLIC / "style.css"
        art = PUBLIC / "art.js"
        if style.is_file() or art.is_file():
            content = index.read_text(encoding="utf-8")
            if style.is_file():
                content = content.replace('href="/style.css"', f'href="/style.css?v={style.stat().st_mtime_ns}"')
            if art.is_file():
                content = content.replace('src="/art.js"', f'src="/art.js?v={art.stat().st_mtime_ns}"')
            return reply(200, b"" if method == "HEAD" else content, "text/html; charset=utf-8")
        return file_response(env, index, "text/html; charset=utf-8")

    def legacy_entry():
        cfg=dumps(dict(site_snapshot(db,u,request_origin(env)), supportsCovers=True, supportsRepublish=True, supportsLargePptx=True,
                       supportsOperations=True, supportsConversion=MEDIA_WORKER,
                       courseUploadMaxBytes=COURSE_UPLOAD_MAX_BYTES)).replace("<","\\u003c")
        asset_v = (PUBLIC / "style.css").stat().st_mtime_ns
        content=(PUBLIC/"index.html").read_text().replace('href="style.css"',f'href="style.css?v={asset_v}"').replace('<script src="art.js">','<script>window.academyServer='+cfg+';</script><script src="art.js">')
        return reply(200, b"" if method == "HEAD" else content, "text/html; charset=utf-8")

    # Serve the built Vue app at / (and /next/ for existing bookmarks), with /legacy as rollback entry.
    next_index = PUBLIC / "next" / "index.html"
    if method in ("GET", "HEAD") and path in ("/next", "/next/", "/next/index.html"):
        require(next_index.is_file(), "新版前端尚未构建。", 404)
        if path == "/next":
            return redirect("/next/")
        return vue_entry(next_index)
    if method in ("GET", "HEAD") and re.fullmatch(r"/next/assets/[A-Za-z0-9_.-]+\.(js|css)", path):
        asset = PUBLIC / "next" / "assets" / path.rsplit("/", 1)[1]
        mime = "text/css" if asset.suffix == ".css" else "text/javascript; charset=utf-8"
        return file_response(env, asset, mime)
    if method in ("GET", "HEAD") and path in ("/legacy", "/legacy/", "/legacy/index.html"):
        if path != "/legacy":
            return redirect("/legacy")
        return legacy_entry()
    if path in ("/","/index.html") and method!="POST":
        if next_index.is_file():
            return vue_entry(next_index)
        return legacy_entry()
    if path == "/api/backups" and method == "GET":
        import backup_jobs
        require(is_super(u), "仅超级管理员可管理备份。", 403)
        return json_reply(backup_jobs.status(CONFIG))
    if path == "/api/system-update" and method == "GET":
        require(is_super(u), "仅超级管理员可检查更新。", 403)
        import online_update
        try:
            return json_reply(online_update.discover(SITE_VERSION))
        except ValueError as error:
            return json_reply({"error": str(error)}, 503)
    if path == "/api/ding-notices" and method == "GET":
        import ding_notices
        require(is_super(u), "仅超级管理员可查看工作通知。", 403)
        return json_reply(ding_notices.status(db))
    if path=="/api/state" and method=="GET":return json_reply(site_snapshot(db,u,request_origin(env)))
    if path == "/api/wechat/status" and method == "GET":
        require(wechat.ENABLED, "微信提醒尚未启用。", 404)
        return json_reply(wechat.status(db, u["id"]))
    if path in ("/api/wechat/bind", "/api/wechat/poll", "/api/wechat/disconnect", "/api/wechat/test") and method == "POST":
        require(wechat.ENABLED, "微信提醒尚未启用。", 404)
        require(env.get("CONTENT_TYPE", "").split(";")[0] == "application/json", "请求格式无效。")
        data = json.loads(data_in(env, 8192))
        require(isinstance(data, dict), "请求格式无效。")
        if path.endswith("/bind"):
            return json_reply(wechat.begin(db, u["id"], CONFIG))
        if path.endswith("/poll"):
            return json_reply(wechat.poll(db, u["id"], CONFIG, data))
        if path.endswith("/test"):
            return json_reply(wechat.test_message(db, u["id"]), 202)
        return json_reply(wechat.disconnect(db, u["id"]))
    if method=="GET":
        query = parse_qs(env.get("QUERY_STRING",""),max_num_fields=6)
        param = lambda k: query.get(k,[""])[0]
        if path == "/api/profile-avatar":
            row = db.execute("SELECT avatar FROM users WHERE id=?", (u["id"],)).fetchone()
            require(row and row["avatar"] is not None, "尚未设置头像。", 404)
            return reply(200, bytes(row["avatar"]), "image/jpeg")
        if path=="/api/rewards":return json_reply(engagement.reward_view(db,u))
        if path=="/api/library":return json_reply(media.library(db,u))
        if path=="/api/library-categories":return json_reply(media.category_catalog(db,u))
        if path=="/api/resource":return json_reply(media.resource(db,u,param("id")))
        if path=="/api/audit":return json_reply(operations.audit_rows(db,u,param("page")))
        if path=="/api/catalog-references":
            require(catalog_manager(u, param("kind")), "无权查看引用关系。", 403)
            return json_reply(catalog_references(db, param("kind"), param("name")))
        if path=="/api/discussions":return json_reply(operations.course_discussions(db,u,course_row(db,param("course"))[1]))
        if path=="/api/quiz":return json_reply(assessment.quiz_view(db,u,course_row(db,param("course"))[1],param("edit")=="1"))
        if path == "/api/onboarding-packs":
            return json_reply(onboarding.list_packs(db, u))
        if path == "/api/task-assignment-options":
            return json_reply(task_assign.options(db, u))
        if path == "/api/task-detail":
            return json_reply(task_admin.detail(db, u, param("task")))
        if path == "/api/task-pending.xlsx":
            from urllib.parse import quote
            data = task_admin.export_pending(db, u, param("task"))
            filename = quote(f"未完成名单_{today()}.xlsx", safe="")
            return reply(200, data, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                         (("Content-Disposition", "attachment; filename*=UTF-8''" + filename),))
        if path=="/api/report.xlsx":
            from urllib.parse import quote
            data, name = report_export.build_report(
                db, u, tab=param("tab") or "部门汇总",
                dept=param("dept"), course=param("course"), task=param("task"),
                start=param("from"), end=param("to"),
            )
            return reply(
                200, data,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                (("Content-Disposition", "attachment; filename*=UTF-8''" + quote(name, safe="")),),
            )
    if path=="/api/upload" and method=="POST":
        return upload_asset(db, env, u)
    if path.startswith("/api/slide-image/") and method!="POST":
        return slide_image(db, env, u, path)
    if path.startswith("/api/stream/") and method!="POST":
        return rendered_asset(db,env,u,path)
    if path.startswith("/api/media/") and method!="POST":
        key=path.rsplit("/",1)[-1];require(ASSET.fullmatch(key),"无效资源编号。",404)
        rec=db.execute("SELECT * FROM assets WHERE id=?",(key,)).fetchone();require(rec,"资源不存在。",404)
        if env.get("QUERY_STRING")=="download=1" and media.library_accessible(u, rec):
            return file_response(env,CONFIG/"media"/key,rec["type"],rec["filename"])
        require(rec["type"] not in (MIME_PPT,media.PDF), "PPT / PDF 课件仅支持在线预览。", 403)
        is_cover = rec["type"] in COVER_TYPES.values()
        is_captions = rec["type"] == "text/vtt"
        original=not (is_cover or is_captions) and env.get("QUERY_STRING")=="download=1"
        require(not original or operations.settings(db)["videoDownload"],"全站已关闭视频下载。",403)
        field = "cover" if is_cover else "captions" if is_captions else "asset"
        require(media.library_accessible(u, rec) or asset_allowed(db,u,field,key,original),"没有该资源的访问权限。",403)
        return file_response(env,CONFIG/"media"/key,rec["type"],rec["filename"] if original else None)
    if path.startswith("/api/") and method=="POST":
        require(env.get("CONTENT_TYPE","").split(";")[0]=="application/json","请求格式无效。")
        v=json.loads(data_in(env,6*1024*1024));require(isinstance(v,dict),"请求格式无效。")
        response = json_reply(command(db,u,path[5:],v))
        if path in ("/api/account-password", "/api/account") and v.get("password"):
            db.commit()
            from bootstrap import clear_initial_password
            clear_initial_password(CONFIG, v["id"])
        return response
    if method!="POST":
        if path[1:] in SAMPLE_POSTERS:
            require(allowed_editor(u) or asset_allowed(db,u,"src",SAMPLE_POSTERS[path[1:]]),"没有该资源的访问权限。",403)
            return file_response(env,PUBLIC/path[1:],"image/jpeg")
        if path.lstrip("/") in SAMPLE_MEDIA:
            download=env.get("QUERY_STRING")=="download=1"
            require(not download or operations.settings(db)["videoDownload"],"全站已关闭视频下载。",403)
            require(allowed_editor(u) or asset_allowed(db,u,"src",path[1:],download),"没有该资源的访问权限。",403)
            return file_response(env,PUBLIC/path[1:],"video/webm",Path(path).name if download else None)
        if path in {"/"+p.name for p in PUBLIC.glob("*.js")}:return file_response(env,PUBLIC/path[1:],"text/javascript; charset=utf-8")
    raise Problem(404,"页面或资源不存在。")

def app(env,start):
    try:
        with closing(database()) as db:
            with db:status,headers,body=routes(db,env)
    except Problem as ex:status,headers,body=json_reply({"error":str(ex)},ex.status)
    except (ValueError,KeyError,TypeError,OverflowError,UnicodeError):status,headers,body=json_reply({"error":"提交的数据格式无效。"},400)
    except Exception as ex:
        import traceback
        traceback.print_exc()
        status,headers,body=json_reply({"error":"处理失败，请查看服务终端。"},500)
    headers.extend([("X-Content-Type-Options","nosniff"),("Cache-Control","private, no-store"),("X-Frame-Options","SAMEORIGIN")])
    start(str(status)+" "+STATUSES[status],headers)
    return [] if env["REQUEST_METHOD"]=="HEAD" else body

class ThreadedServer(ThreadingMixIn,WSGIServer):
    daemon_threads=True

def show_accounts():
    with closing(database()) as db:
        accounts = db.execute("SELECT id, role FROM users WHERE status='active' ORDER BY id").fetchall()
    print("可登录账号")
    for account in accounts:
        print(f'{account["id"]:10}  {account["role"]}')

def main():
    global CONFIG
    p = argparse.ArgumentParser(description="知序学堂试点服务")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--data", type=Path, default=CONFIG)
    command = p.add_mutually_exclusive_group()
    command.add_argument("--list-accounts", action="store_true")
    command.add_argument("--reset-password", metavar="ACCOUNT")
    command.add_argument("--import-users", type=Path, metavar="CSV")
    args = p.parse_args()
    CONFIG = args.data.resolve()
    os.environ["ACADEMY_DATA"] = str(CONFIG)
    if args.list_accounts or args.reset_password:
        initialize(demo=False,seed=False,media_root=CONFIG/"media")
    if args.list_accounts:
        show_accounts()
        return
    if args.reset_password:
        with closing(database()) as db:
            row = db.execute("SELECT id FROM users WHERE id=? AND status!='removed'", (args.reset_password,)).fetchone()
            if not row:
                sys.exit("账号不存在。")
            print(PASSWORD_REQUIREMENTS)
            pw = getpass.getpass("请输入新密码：")
            error = password_error(pw)
            if error:
                sys.exit(error)
            if pw != getpass.getpass("请再次输入新密码："):
                sys.exit("两次密码输入不一致，请重新运行重置。")
            salt = secrets.token_hex(16)
            with db:
                updated = db.execute("UPDATE users SET salt=?,pw=?,must_change_password=TRUE,revision=revision+1 WHERE id=? AND status!='removed'",
                                     (salt, pw_hash(pw, salt), row["id"]))
                if not updated.rowcount:
                    sys.exit("该账号已移除。")
                db.execute("DELETE FROM sessions WHERE user_id=?", (row["id"],))
        from bootstrap import clear_initial_password
        clear_initial_password(CONFIG, row["id"])
        print("密码已重置，登录后请设置新密码。")
        return
    CONFIG.mkdir(parents=True, exist_ok=True)
    (CONFIG / "media").mkdir(exist_ok=True)
    from bootstrap import bootstrap, write_initial_passwords
    bootstrap(CONFIG)
    if args.import_users:
        try:
            with closing(database()) as db:
                with db:
                    db.execute("BEGIN")
                    added,updated=import_users(db,args.import_users)
            write_initial_passwords(CONFIG, added)
            print(f"新增 {len(added)} 人，更新 {updated} 人。")
        except (Problem,OSError,UnicodeError) as e:sys.exit(str(e))
        return
    with make_server(args.host,args.port,app,server_class=ThreadedServer) as http:
        if not first:
            show_accounts()
            print("忘记密码可双击「重置密码.command」，或另开终端运行")
            print("python3 service/server.py --reset-password admin")
        print(f"知序学堂已启动  http://{args.host}:{args.port}/",flush=True)
        try:http.serve_forever()
        except KeyboardInterrupt:pass

if __name__=="__main__":main()
