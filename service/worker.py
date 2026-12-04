"""Process pending media conversions in a single isolated worker container."""
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from contextlib import closing
from pathlib import Path

from media import PDF, PPTX, details, save_details
from course_admin import purge_expired_courses
from model import ASSET, database


def run(args, timeout=60):
    return subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, timeout=timeout,
                          text=True, env={**os.environ,"LC_ALL":"C"}).stdout


def inspect_video(path, mime):
    demuxer = {"video/mp4": "mov", "video/webm": "matroska"}[mime]
    fields = ("format=duration:format_tags=major_brand:"
              "stream=codec_type,codec_name,pix_fmt:stream_disposition=attached_pic")
    try:
        info = json.loads(run(["ffprobe", "-v", "error", "-protocol_whitelist", "file",
                               "-f", demuxer, "-show_entries", fields, "-of", "json", str(path)], 15))
        duration = float(info["format"]["duration"])
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        return None
    streams = info.get("streams", [])
    video = [track for track in streams if track.get("codec_type") == "video"
             and not track.get("disposition", {}).get("attached_pic")]
    audio = [track for track in streams if track.get("codec_type") == "audio"]
    if not video or not 0 < duration < 86400:
        return None
    brand = info["format"].get("tags", {}).get("major_brand", "").strip().lower()
    direct = (mime == "video/mp4" and bool(brand) and brand != "qt" and len(video) == 1
              and video[0].get("codec_name") == "h264"
              and video[0].get("pix_fmt") in ("yuv420p", "yuvj420p")
              and all(track.get("codec_name") == "aac" for track in audio))
    return {"duration": duration, "direct": direct}


def pages_for_pdf(path):
    count = re.search(r"^Pages:\s+(\d+)",run(["pdfinfo",str(path)],20),re.M)
    pages = int(count[1]) if count else 0
    if not 1 <= pages <= 1000:
        raise ValueError("课件页数必须为 1–1000。")
    return pages


def render_slides(root, mime, output, progress):
    if mime == PPTX:
        progress("office-pdf")
        file = output / "input.pptx"
        os.link(root,file)
        run(["soffice",f"-env:UserInstallation={(output/'office-profile').as_uri()}","--headless",
             "--convert-to","pdf","--outdir",str(output),str(file)],300)
        file.unlink()
        pdf=output/"input.pdf"
        shutil.rmtree(output/"office-profile",ignore_errors=True)
    else:
        pdf=root
    progress("page-images")
    pages = pages_for_pdf(pdf)
    run(["pdftoppm","-scale-to","1400","-jpeg","-jpegopt","quality=82",str(pdf),str(output/"slide")],480)
    for image in output.glob("slide-*.jpg"):
        image.rename(output/f'page-{int(image.stem.split("-")[-1])}.jpg')
    if pdf != root:
        pdf.unlink()
    if not all((output/f"page-{i}.jpg").is_file() for i in range(1,pages+1)):
        raise ValueError("课件未能完整转换。")
    return {"pages":pages,"kind":"slides"}


def encode_video(root, output, progress):
    for key,height,bitrate,maxrate in (("standard",480,"700k","1100k"),("high",720,"1500k","2300k")):
        progress(key+"-video")
        video=output/f"{key}.mp4"
        run(["ffmpeg","-nostdin","-v","error","-threads","2","-i",str(root),
             "-map","0:v:0","-map","0:a:0?","-vf",f"scale=-2:trunc(min(ih\\,{height})/2)*2",
             "-pix_fmt","yuv420p","-c:v","libx264","-threads","2","-preset","fast","-b:v",bitrate,
             "-maxrate",maxrate,"-bufsize","3M","-force_key_frames","expr:gte(t,n_forced*4)",
             "-c:a","aac","-b:a","96k","-movflags","+faststart",str(video)],1800)
        run(["ffmpeg","-nostdin","-v","error","-i",str(video),"-c","copy","-f","hls",
             "-hls_time","4","-hls_playlist_type","vod","-hls_segment_filename",
             str(output/f"{key}-%05d.ts"),str(output/f"{key}.m3u8")],240)
    (output/"master.m3u8").write_text("#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=1200000\nstandard.m3u8\n"
                                     "#EXT-X-STREAM-INF:BANDWIDTH=2400000\nhigh.m3u8\n")
    progress("video-poster")
    run(["ffmpeg","-nostdin","-v","error","-i",str(root),"-frames:v","1",
         "-vf","scale=640:-2","-threads","1",str(output/"poster.jpg")],60)
    return {"kind":"video","quality":["standard","high"]}


class Superseded(Exception):
    """The user queued this resource again while a conversion step was still running."""


def stamp():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def recover(db):
    with db:
        for row in db.execute("SELECT asset,body FROM asset_details").fetchall():
            body = json.loads(row["body"])
            if body.get("status") == "working":
                body["status"] = "queued"
                body.pop("stage",None)
                save_details(db,row["asset"],body)


def process_one(db, root):
    with db:
        db.execute("BEGIN IMMEDIATE")
        job = next((r for r in db.execute(
            "SELECT a.id,a.type,d.body FROM assets a JOIN asset_details d ON d.asset=a.id ORDER BY a.id"
        ) if json.loads(r["body"]).get("status") == "queued"),None)
        if not job:
            return False
        key, mime = job["id"],job["type"]
        body = json.loads(job["body"])
        generation = int(body.get("generation") or 0)
        body.update(status="working",stage="prepare",updated=stamp())
        save_details(db,key,body)

    def progress(stage):
        current = details(db, key)
        if int(current.get("generation") or 0) != generation:
            raise Superseded
        body["stage"] = stage
        body["updated"] = stamp()
        with db:
            fresh = details(db, key)
            if int(fresh.get("generation") or 0) != generation:
                raise Superseded
            save_details(db,key,body)

    if not ASSET.fullmatch(key):
        raise ValueError("Invalid resource identifier in database")
    output = root/"rendered"/key
    try:
        source = root/"media"/key
        # Older queued videos did not have their codecs inspected during upload.
        originally_unchecked = mime.startswith("video/") and "direct" not in body
        if originally_unchecked:
            progress("inspect-video")
            body.update(inspect_video(source, mime) or {})

        if originally_unchecked and body.get("direct"):
            body["status"] = "direct"
        else:
            with tempfile.TemporaryDirectory(prefix=".pending-",dir=output.parent) as tmp:
                pending = Path(tmp)/"output"
                pending.mkdir()
                if mime in (PPTX,PDF):
                    result = render_slides(source,mime,pending,progress)
                else:
                    result = encode_video(source,pending,progress)
                if output.exists():
                    shutil.rmtree(output)
                pending.rename(output)
                body.update(result,status="ready")
        body.pop("stage",None)
        body["updated"] = stamp()
    except Superseded:
        return True
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        print(f"Conversion failed for {key}: {type(exc).__name__}", file=sys.stderr, flush=True)
        body.update(status="failed", updated=stamp())
    with db:
        if int(details(db, key).get("generation") or 0) != generation:
            return True
        save_details(db,key,body)
    return True


def main(root):
    root = root.resolve()
    from bootstrap import bootstrap
    bootstrap(root)
    with closing(database()) as db:
        recover(db)
        next_cleanup = 0
        while True:
            if time.monotonic() >= next_cleanup:
                purge_expired_courses(db)
                next_cleanup = time.monotonic() + 300
            if not process_one(db,root):
                time.sleep(3)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
