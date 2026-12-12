#!/usr/bin/env python3
"""Backup and restore the bundled PostgreSQL installation and its course files."""

import argparse
import csv
import hashlib
import io
import json
import os
import secrets
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
FORMAT = 1
WRITERS = ("academy", "media-worker", "notification-worker")
DB_MOUNT = "/var/lib/postgresql/data"
DUMP = "database.dump"
MANIFEST = "manifest.json"
DATA_TREES = ("media", "rendered", "initial-passwords")
KEY = Path(".secrets/dingtalk.key")
WECHAT_KEY = Path(".secrets/wechat.key")
KEYS = (KEY, WECHAT_KEY)
TRANSIENT_TABLES = ("sessions", "throttle", "sso_login_states", "study_clock",
                    "wechat_challenges")
BACKUP_PREFIX = "academy-"


class OpsError(Exception):
    pass


def docker(*args, **kwargs):
    result = subprocess.run(("docker", *args), cwd=ROOT, stderr=subprocess.PIPE, **kwargs)
    if result.returncode:
        # Commands can involve deployment settings. Keep credentials out of logs.
        raise OpsError(f"Docker 执行失败（{' '.join(args[:2])}，退出码 {result.returncode}）。请检查服务状态和 Docker 权限。")
    return result.stdout


def compose(*args, **kwargs):
    return docker("compose", *args, **kwargs)


def capture(command, *args):
    return command(*args, stdout=subprocess.PIPE).decode().strip()


def config():
    return json.loads(capture(compose, "config", "--format", "json"))["services"]


def deploy_directory(services):
    mounts = services["academy"]["volumes"]
    data = next((v["source"] for v in mounts if v["target"] == "/data" and v["type"] == "bind"), None)
    if not data:
        raise OpsError("无法识别应用的数据目录。")
    return Path(data).resolve()


def inspect_container(service, optional=False):
    ids = capture(compose, "ps", "--all", "--quiet", service).splitlines()
    if not ids and optional:
        return None
    if len(ids) != 1:
        raise OpsError(f"需要一个 {service} 容器，请先检查当前部署。")
    return json.loads(capture(docker, "inspect", ids[0]))[0]


def check_mount(container, destination, source):
    matches = [m for m in container["Mounts"] if m["Destination"] == destination]
    if len(matches) != 1 or matches[0]["Type"] != "bind" or Path(matches[0]["Source"]).resolve() != source:
        raise OpsError(f"{container['Name']} 的实际挂载与当前部署配置不一致，请核对数据目录。")


@contextmanager
def data_lock(data):
    lock = data.with_name(data.name + ".launch-lock")
    try:
        lock.mkdir(mode=0o700)
    except FileExistsError:
        raise OpsError(f"数据目录正在执行启动、备份或恢复，请检查 {lock}。") from None
    try:
        yield
    finally:
        lock.rmdir()


@contextmanager
def suspend_writers(running):
    try:
        if running:
            print("正在暂停应用和转码，数据库继续运行。", flush=True)
            compose("stop", "--timeout", "120", *reversed(running))
        yield
    finally:
        if running:
            compose("start", "--wait", "--wait-timeout", "90", *running)


def ordinary_kind(path):
    mode = path.lstat().st_mode
    if stat.S_ISDIR(mode):
        return "directory"
    if stat.S_ISREG(mode):
        return "file"
    raise OpsError(f"备份仅支持普通文件和目录，请检查 {path.name}。")


def tree_files(base, relative, *, skip_temp=False):
    path = base / relative
    if ordinary_kind(path) == "file":
        yield relative
        return
    for child in sorted(path.iterdir()):
        if skip_temp and child.name.startswith((".part-", ".upload-", ".pending-")):
            continue
        yield from tree_files(base, relative / child.name, skip_temp=skip_temp)


def data_files(data):
    for folder in DATA_TREES:
        top = data / folder
        if top.exists() or top.is_symlink():
            if ordinary_kind(top) != "directory":
                raise OpsError(f"{folder} 应为目录。")
            yield from tree_files(data, Path(folder), skip_temp=folder != "initial-passwords")
    keys = data / KEY.parent
    if keys.exists() or keys.is_symlink():
        if ordinary_kind(keys) != "directory":
            raise OpsError(".secrets 应为目录。")
        for key in KEYS:
            path = data / key
            if path.exists() or path.is_symlink():
                if ordinary_kind(path) != "file":
                    raise OpsError("通知渠道密钥应为文件。")
                yield key


def stream_file(source, destination=None):
    if ordinary_kind(source) != "file":
        raise OpsError(f"{source.name} 应为普通文件。")
    digest = hashlib.sha256()
    size = 0
    if destination:
        destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with source.open("rb") as reader:
        writer = destination.open("xb") if destination else None
        try:
            for block in iter(lambda: reader.read(1024 * 1024), b""):
                size += len(block)
                digest.update(block)
                if writer:
                    writer.write(block)
        finally:
            if writer:
                writer.close()
    return {"bytes": size, "sha256": digest.hexdigest()}


def pg_query(in_container, sql):
    return capture(in_container, "psql", "-XAt", "-v", "ON_ERROR_STOP=1", "-U", "zhixu", "-d", "zhixu", "-c", sql)


def require_users(in_container):
    users_table = pg_query(in_container, "SELECT to_regclass('public.users') IS NOT NULL")
    if users_table != "t" or pg_query(in_container, "SELECT EXISTS (SELECT 1 FROM public.users)") != "t":
        raise OpsError("数据库没有账号，请核对部署或备份。")


def encrypted_dingtalk(in_container):
    sso_table = pg_query(in_container, "SELECT to_regclass('public.sso_config') IS NOT NULL")
    return sso_table == "t" and pg_query(in_container, """
        SELECT EXISTS (SELECT 1 FROM public.sso_config WHERE app_secret LIKE 'fernet:v1:%')
    """) == "t"


def require_channel_keys(in_container, data):
    if encrypted_dingtalk(in_container) and not (data / KEY).is_file():
        raise OpsError("缺少钉钉解密密钥。")
    table = pg_query(in_container, "SELECT to_regclass('public.wechat_bindings') IS NOT NULL")
    if table == "t" and pg_query(in_container, "SELECT EXISTS (SELECT 1 FROM public.wechat_bindings)") == "t":
        if not (data / WECHAT_KEY).is_file():
            raise OpsError("缺少微信连接解密密钥。")


def source_version(container):
    return (container["Config"].get("Labels") or {}).get("org.opencontainers.image.version", "unknown")


def bundled_database_url(url):
    if not url:
        return True
    try:
        value = urlsplit(url)
        return (
            value.scheme in ("postgres", "postgresql")
            and value.hostname == "postgres" and value.port in (None, 5432)
            and value.username == "zhixu" and value.path == "/zhixu"
            and not value.query and not value.fragment
        )
    except ValueError:
        return False


def backup(output):
    services = config()
    data = deploy_directory(services)
    output = output.resolve()
    if output == data or data in output.parents:
        raise OpsError("备份存放位置必须在部署数据目录之外。")
    output.mkdir(mode=0o700, parents=True, exist_ok=True)

    with data_lock(data):
        writers = {}
        for service in WRITERS:
            container = inspect_container(service, optional=service == "notification-worker")
            if container:
                writers[service] = container
        database = inspect_container("postgres")
        check_mount(database, DB_MOUNT, data / "postgres")
        if not database["State"]["Running"]:
            raise OpsError("请先启动内置 PostgreSQL。")
        for service, container in writers.items():
            check_mount(container, "/data", data)
            urls = [services[service].get("environment", {}).get("DATABASE_URL")]
            urls.extend(
                value.partition("=")[2] for value in container["Config"].get("Env", [])
                if value.startswith("DATABASE_URL=")
            )
            if not all(bundled_database_url(url) for url in urls):
                raise OpsError("此脚本适用于内置 PostgreSQL。外置库请使用对应的数据库备份流程。")

        running = [service for service, container in writers.items() if container["State"]["Running"]]
        in_database = lambda *a, **kw: compose("exec", "-T", "postgres", *a, **kw)
        timestamp = datetime.now(timezone.utc)
        name = BACKUP_PREFIX + timestamp.strftime("%Y%m%dT%H%M%SZ") + "-" + secrets.token_hex(4)
        with tempfile.TemporaryDirectory(prefix=".academy-backup-", dir=output) as pending:
            stage = Path(pending)
            with suspend_writers(running):
                require_users(in_database)
                require_channel_keys(in_database, data)
                with (stage / DUMP).open("xb") as dump:
                    in_database(
                        "pg_dump", "-Fc", "--no-owner", "--no-privileges", "-U", "zhixu", "-d", "zhixu",
                        *("--exclude-table-data=public." + table for table in TRANSIENT_TABLES),
                        stdout=dump,
                    )
                inventory = {}
                for item in data_files(data):
                    destination = Path("files") / item
                    inventory[destination.as_posix()] = stream_file(data / item, stage / destination)

            with (stage / DUMP).open("rb") as dump:
                if dump.read(5) != b"PGDMP":
                    raise OpsError("PostgreSQL 备份文件格式无效。")
            inventory[DUMP] = stream_file(stage / DUMP)
            metadata = {
                "format": FORMAT,
                "created_at": timestamp.isoformat(),
                "app_version": source_version(writers["academy"]),
                "files": inventory,
            }
            (stage / MANIFEST).write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            stage.rename(output / name)
        return output / name


def backup_items(bundle):
    if ordinary_kind(bundle) != "directory" or ordinary_kind(bundle / MANIFEST) != "file":
        raise OpsError("请指定包含备份清单的目录。")
    metadata = json.loads((bundle / MANIFEST).read_text(encoding="utf-8"))
    if not isinstance(metadata, dict) or metadata.get("format") != FORMAT or not isinstance(metadata.get("files"), dict):
        raise OpsError("备份清单格式无效。")
    inventory = metadata["files"]
    if DUMP not in inventory:
        raise OpsError("备份缺少 PostgreSQL 导出文件。")
    actual = {path.as_posix() for path in tree_files(bundle, Path(".")) if path != Path(MANIFEST)}
    if set(inventory) != actual:
        raise OpsError("备份文件清单与实际内容不一致。")
    for name, info in inventory.items():
        parts = name.split("/")
        allowed = name == DUMP or (
            len(parts) >= 3 and parts[0] == "files" and
            (parts[1] in DATA_TREES or any(name == "files/" + key.as_posix() for key in KEYS))
        )
        if not allowed or any(p in ("", ".", "..") for p in parts) or not isinstance(info, dict):
            raise OpsError("备份包含无效文件路径或清单项。")
    return metadata


def verify(bundle, stage=None, metadata=None):
    metadata = metadata or backup_items(bundle)
    for name, expected in metadata["files"].items():
        target = stage / name.removeprefix("files/") if stage else None
        if stream_file(bundle / name, target) != expected:
            raise OpsError(f"文件校验失败：{name}")
    return metadata


def bind_mount(source, target, *, readonly=False):
    fields = ["type=bind", f"source={source}", f"target={target}"]
    if readonly:
        fields.append("readonly")
    buffer = io.StringIO()
    csv.writer(buffer).writerow(fields)
    return buffer.getvalue().removesuffix("\r\n")


def restore_database(stage, image):
    secret_dir = stage / ".secrets"
    secret_dir.mkdir(mode=0o700, exist_ok=True)
    password = secret_dir / "postgres"
    password.write_text(secrets.token_hex(32) + "\n", encoding="utf-8")
    pgdata = stage / "postgres"
    pgdata.mkdir(mode=0o700)
    container = "academy-restore-" + secrets.token_hex(6)
    launched = False
    try:
        docker(
            "run", "--detach", "--name", container, "--network", "none",
            "-e", "POSTGRES_USER=zhixu", "-e", "POSTGRES_DB=zhixu",
            "-e", "POSTGRES_PASSWORD_FILE=/run/secrets/postgres",
            "--mount", bind_mount(pgdata, DB_MOUNT),
            "--mount", bind_mount(password, "/run/secrets/postgres", readonly=True),
            image, stdout=subprocess.DEVNULL,
        )
        launched = True
        inside = lambda *a, **kw: docker("exec", "-i", container, *a, **kw)
        for _ in range(90):
            try:
                inside("pg_isready", "-h", "127.0.0.1", "-U", "zhixu", "-d", "zhixu", stdout=subprocess.DEVNULL)
                break
            except OpsError:
                time.sleep(1)
        else:
            raise OpsError("临时 PostgreSQL 启动超时。")
        with (stage / DUMP).open("rb") as dump:
            inside("pg_restore", "--exit-on-error", "--single-transaction",
                   "--no-owner", "--no-privileges", "-U", "zhixu", "-d", "zhixu", stdin=dump)
        require_users(inside)
        require_channel_keys(inside, stage)
        if pg_query(inside, "SELECT to_regclass('public.wechat_outbox') IS NOT NULL") == "t":
            pg_query(inside, """UPDATE public.wechat_outbox
                SET state=CASE WHEN state='sending' THEN 'unknown' ELSE 'cancelled' END
                WHERE state IN ('pending','sending')""")
        docker("stop", "--time", "60", container, stdout=subprocess.DEVNULL)
        if capture(docker, "inspect", "--format", "{{.State.ExitCode}}", container) != "0":
            raise OpsError("临时 PostgreSQL 未正常停止。")
        docker("rm", container, stdout=subprocess.DEVNULL)
        launched = False
    finally:
        if launched:
            docker("rm", "--force", container, stdout=subprocess.DEVNULL)


def restore(bundle, target):
    target = target.expanduser().absolute()
    if target.exists() or target.is_symlink():
        raise OpsError("恢复目标已存在，请指定全新的数据目录。")
    target = target.parent.resolve() / target.name
    if target == bundle or bundle in target.parents:
        raise OpsError("恢复目标必须在备份目录之外。")
    metadata = backup_items(bundle)
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    image = config()["postgres"]["image"]
    with data_lock(target):
        if target.exists() or target.is_symlink():
            raise OpsError("恢复目标已存在，请指定全新的数据目录。")
        stage = Path(tempfile.mkdtemp(prefix=".academy-restore-", dir=target.parent))
        try:
            verify(bundle, stage=stage, metadata=metadata)
            restore_database(stage, image)
            (stage / DUMP).unlink()
            (stage / ".academy-volume").touch()
            # Do not replace another deployment if a target appeared meanwhile.
            target.mkdir(mode=0o700)
            try:
                stage.rename(target)
            except OSError:
                target.rmdir()
                raise
        finally:
            if stage.exists():
                try:
                    shutil.rmtree(stage)
                except PermissionError:
                    print(f"临时恢复目录保留在 {stage}，可由运维账号检查并清理。", file=sys.stderr)
    return target


def show_status(backup_dir):
    services = config()
    data = deploy_directory(services)
    print(f"部署包版本：{(ROOT / 'VERSION').read_text().strip()}")
    print(f"数据目录：{data}")
    if data.is_dir():
        disk = shutil.disk_usage(data)
        print(f"数据盘剩余：{disk.free / 1024**3:.1f} GiB")
    backups = sorted(
        p for p in backup_dir.glob(BACKUP_PREFIX + "*")
        if p.is_dir() and (p / MANIFEST).is_file()
    )
    print(f"最近备份：{backups[-1] if backups else '该目录暂无备份'}")
    sys.stdout.flush()
    compose("ps", "--all")


def handle_termination(_signum, _frame):
    raise KeyboardInterrupt


def main():
    signal.signal(signal.SIGTERM, handle_termination)
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    default = ROOT / "backups"
    create = commands.add_parser("backup", help="备份内置 PostgreSQL 与课件")
    create.add_argument("--output", type=Path, default=default)
    check = commands.add_parser("verify", help="校验备份文件")
    check.add_argument("bundle", type=Path)
    recover = commands.add_parser("restore", help="恢复到独立的新目录")
    recover.add_argument("bundle", type=Path)
    recover.add_argument("--target", type=Path, required=True)
    status = commands.add_parser("status", help="查看部署状态、磁盘空间和最近备份")
    status.add_argument("--backups", type=Path, default=default)
    args = parser.parse_args()
    try:
        if args.action == "backup":
            print(f"备份完成：{backup(args.output.expanduser())}")
        elif args.action == "verify":
            metadata = verify(args.bundle.expanduser().resolve(strict=True))
            total = sum(item["bytes"] for item in metadata["files"].values())
            print(f"校验通过，{len(metadata['files'])} 个文件，共 {total / 1024**2:.1f} MiB。")
        elif args.action == "restore":
            print(f"恢复完成：{restore(args.bundle.expanduser().resolve(strict=True), args.target)}")
        else:
            show_status(args.backups.expanduser())
    except (OpsError, OSError, ValueError, KeyError, TypeError) as error:
        print(f"操作失败：{error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("操作已中断。", file=sys.stderr)
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
