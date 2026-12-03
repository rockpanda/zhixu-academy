#!/usr/bin/env python3
"""Concurrent large-file upload / transcode probe for 知序学堂."""
from __future__ import annotations

import argparse
import json
import os
import secrets
import statistics
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.parse import quote


def http(opener, method, url, data=None, headers=None, timeout=600):
    req = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    started = time.perf_counter()
    with opener.open(req, timeout=timeout) as resp:
        body = resp.read()
        return resp.status, dict(resp.headers), body, time.perf_counter() - started


def login(base, user, password):
    jar = CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    payload = urllib.parse.urlencode({"username": user, "password": password}).encode()
    status, _, _, elapsed = http(
        opener, "POST", base + "/login", data=payload,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    if status not in (302, 303):
        raise SystemExit(f"登录失败 HTTP {status}")
    return opener, elapsed


def random_file(path: Path, size_mib: int, kind: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    chunk = secrets.token_bytes(1024 * 1024)
    with path.open("wb") as fh:
        for _ in range(size_mib):
            fh.write(chunk)
        if kind == "pptx":
            fh.seek(0)
            fh.write(b"PK\x03\x04" + b"\x00" * 28)


def upload_one(base, opener, path: Path, kind: str):
    content = path.read_bytes()
    status, _, raw, elapsed = http(
        opener, "POST", base + "/api/upload", data=content,
        headers={
            "Content-Type": "application/octet-stream",
            "Content-Length": str(len(content)),
            "X-File-Name": quote(path.name),
        },
        timeout=3600,
    )
    if status not in (200, 201):
        return {"ok": False, "phase": "upload", "status": status, "elapsed": elapsed, "error": raw[:200]}
    payload = json.loads(raw)
    return {"ok": True, "phase": "upload", "elapsed": elapsed, "asset": payload["id"], "status": payload.get("status")}


def wait_ready(base, opener, asset, timeout):
    deadline = time.time() + timeout
    started = time.perf_counter()
    last = None
    while time.time() < deadline:
        status, _, raw, _ = http(opener, "GET", base + "/api/library")
        if status != 200:
            time.sleep(1)
            continue
        items = json.loads(raw)
        last = next((row for row in items if row.get("id") == asset), None)
        state = ((last or {}).get("storage") or "").lower()
        if state in ("ready", "direct", "failed", "error"):
            return {
                "ok": state in ("ready", "direct"),
                "phase": "transcode",
                "elapsed": time.perf_counter() - started,
                "status": state,
                "detail": last,
            }
        time.sleep(1.5)
    return {"ok": False, "phase": "transcode", "elapsed": time.perf_counter() - started, "status": "timeout", "detail": last}


def percentile(values, pct):
    if not values:
        return None
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(round((pct / 100) * (len(ordered) - 1)))))
    return ordered[idx]


def main():
    parser = argparse.ArgumentParser(description="知序学堂大文件上传/转码压测")
    parser.add_argument("--base", default=os.environ.get("ACADEMY_BASE", "http://127.0.0.1:8765"))
    parser.add_argument("--user", default=os.environ.get("ACADEMY_LOADTEST_USER", "admin"))
    parser.add_argument("--password", default=os.environ.get("ACADEMY_LOADTEST_PASSWORD", ""))
    parser.add_argument("--concurrency", type=int, default=2)
    parser.add_argument("--files", type=int, default=2)
    parser.add_argument("--size-mib", type=int, default=32)
    parser.add_argument("--kind", choices=("video", "pptx"), default="video")
    parser.add_argument("--work", type=Path, default=Path("/tmp/zhixu-loadtest"))
    parser.add_argument("--wait-ready", type=int, default=600, help="秒；0 表示只测上传")
    args = parser.parse_args()
    if not args.password:
        raise SystemExit("请通过 --password 或 ACADEMY_LOADTEST_PASSWORD 提供管理员密码。")

    opener, login_elapsed = login(args.base.rstrip("/"), args.user, args.password)
    print(f"登录耗时 {login_elapsed:.2f}s")

    paths = []
    for i in range(args.files):
        suffix = ".mp4" if args.kind == "video" else ".pptx"
        target = args.work / f"load-{i}{suffix}"
        random_file(target, args.size_mib, args.kind)
        paths.append(target)

    upload_results = []
    with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
        futures = {pool.submit(upload_one, args.base.rstrip("/"), opener, path, args.kind): path for path in paths}
        for fut in as_completed(futures):
            result = fut.result()
            upload_results.append(result)
            print("上传", "OK" if result["ok"] else "FAIL", f"{result['elapsed']:.2f}s", result.get("asset") or result.get("error"))

    ok_uploads = [r for r in upload_results if r["ok"]]
    times = [r["elapsed"] for r in ok_uploads]
    report = {
        "uploads": {
            "total": len(upload_results),
            "ok": len(ok_uploads),
            "success_rate": (len(ok_uploads) / len(upload_results)) if upload_results else 0,
            "p50": percentile(times, 50),
            "p95": percentile(times, 95),
            "mean": statistics.mean(times) if times else None,
        }
    }

    if args.wait_ready > 0 and ok_uploads:
        transcode = []
        for item in ok_uploads:
            result = wait_ready(args.base.rstrip("/"), opener, item["asset"], args.wait_ready)
            transcode.append(result)
            print("转码", "OK" if result["ok"] else result["status"], f"{result['elapsed']:.2f}s", item["asset"])
        t_times = [r["elapsed"] for r in transcode if r["ok"]]
        report["transcode"] = {
            "total": len(transcode),
            "ok": len(t_times),
            "success_rate": (len(t_times) / len(transcode)) if transcode else 0,
            "p50": percentile(t_times, 50),
            "p95": percentile(t_times, 95),
            "mean": statistics.mean(t_times) if t_times else None,
        }

    print(json.dumps(report, ensure_ascii=False, indent=2))
    failed = report["uploads"]["ok"] < report["uploads"]["total"]
    if "transcode" in report and report["transcode"]["ok"] < report["transcode"]["total"]:
        failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except urllib.error.URLError as exc:
        print("请求失败：", exc, file=sys.stderr)
        sys.exit(2)
