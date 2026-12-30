"""Exercise deployment path selection without requiring a Docker daemon."""
import os
import shutil
import sqlite3
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

DOCKER_FIXTURE = """#!/bin/sh
set -eu
printf '%s\\n' "$*" >> "$DOCKER_TEST_TRACE"
case "$1 $2" in
    'compose config')
        if [ "${3:-}" = --images ]; then
            # Mirror Compose, which may include dependency images in its output.
            printf '%s\\n' "postgres:16-alpine"
            if [ "${4:-}" = academy ] || [ "${4:-}" = media-worker ]; then
                printf '%s\\n' "zhixu-academy-academy:$ACADEMY_VERSION"
            fi
            if [ "${4:-}" = media-worker ]; then
                printf '%s\\n' "zhixu-academy-media-worker:$ACADEMY_VERSION"
            fi
            exit 0
        fi
        printf 'ACADEMY_DATA_DIR=%s\\n' "${ACADEMY_DATA_DIR:-${DOCKER_TEST_DOTENV_DIR:-}}"
        ;;
    'compose ps')
        if [ "${3:-}" = --quiet ] && [ "${4:-}" = postgres ] && [ -n "${DOCKER_TEST_PG:-}" ]; then
            echo previous-db
        fi
        if [ "${3:-}" = --all ] && [ -f "$DOCKER_TEST_SOURCE" ]; then
            printf '%s\\n' previous-app previous-worker
        fi
        ;;
    'inspect previous-app'|'inspect previous-worker')
        case "$4" in
            *State.Running*) printf '%s\\n' true ;;
            *) printf 'bind %s\\n' "$(cat "$DOCKER_TEST_SOURCE")" ;;
        esac
        ;;
    'image inspect')
        [ -f "$DOCKER_TEST_TRACE.$3" ]
        ;;
    'compose pull') test "$3" = postgres && touch "$DOCKER_TEST_TRACE.postgres:16-alpine" ;;
    'compose build')
        shift 2
        for service in "$@"; do
            case "$service" in academy|media-worker) ;; *) exit 71 ;; esac
            touch "$DOCKER_TEST_TRACE.zhixu-academy-$service:$ACADEMY_VERSION"
        done
        ;;
    'compose stop'|'start previous-app'|'start previous-db') ;;
    'compose exec')
        [ -z "${DOCKER_TEST_FAIL_ROTATE:-}" ] || exit 77
        ;;
    'compose up')
        test -d "$ACADEMY_DATA_DIR"
        printf '%s\\n' "$ACADEMY_DATA_DIR" > "$DOCKER_TEST_SOURCE"
        ;;
    *) exit 71 ;;
esac
"""


class DeploymentPersistence(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.home = self.root / "deploy-home"
        self.home.mkdir()
        self.trace = self.root / "docker.log"
        self.mount = self.root / "docker-mounted-path"
        self.bin = self.root / "bin"
        self.bin.mkdir()
        executable = self.bin / "docker"
        executable.write_text(DOCKER_FIXTURE)
        executable.chmod(0o755)
        self.release = self.release_directory("new release")
        self.data = self.release / "data"

    def release_directory(self, name):
        release = self.root / name
        release.mkdir()
        for name in ("启动容器.command", "VERSION"):
            shutil.copy2(ROOT / name, release / name)
        return release

    def start(self, *args, release=None, **overrides):
        env = {key: value for key, value in os.environ.items() if not key.startswith("ACADEMY_")}
        env.update(
            HOME=str(self.home),
            PATH=str(self.bin) + os.pathsep + env["PATH"],
            DOCKER_TEST_TRACE=str(self.trace),
            DOCKER_TEST_SOURCE=str(self.mount),
            **overrides,
        )
        return subprocess.run(
            [str((release or self.release) / "启动容器.command"), *args],
            cwd=self.root, env=env, text=True, capture_output=True, check=False,
        )

    def create_data(self, path):
        (path / "media").mkdir(parents=True)
        (path / "rendered").mkdir()
        (path / "media" / "lesson.pptx").write_bytes(b"test-original-pptx")
        (path / "media" / "intro.mp4").write_bytes(b"test-original-video")
        (path / "rendered" / "page-1.jpg").write_bytes(b"test-preview")
        (path / ".academy-volume").write_text("pg\n")
        # Retain a legacy SQLite snapshot so upgrades can still copy historical backups.
        with sqlite3.connect(path / "academy.sqlite3") as db:
            db.executescript("""
                CREATE TABLE users(id TEXT PRIMARY KEY);
                CREATE TABLE courses(id TEXT PRIMARY KEY);
                CREATE TABLE records(person TEXT, course TEXT);
                INSERT INTO users VALUES('learner');
                INSERT INTO courses VALUES('introduction');
                INSERT INTO records VALUES('learner','introduction');
            """)

    def verify_data(self, path):
        self.assertTrue((path / ".academy-volume").is_file())
        with sqlite3.connect((path / "academy.sqlite3").as_uri() + "?mode=ro", uri=True) as db:
            self.assertEqual(db.execute("SELECT id FROM users").fetchall(), [("learner",)])
            self.assertEqual(db.execute("SELECT id FROM courses").fetchall(), [("introduction",)])
            self.assertEqual(db.execute("SELECT * FROM records").fetchall(), [("learner", "introduction")])
        self.assertEqual((path / "media" / "lesson.pptx").read_bytes(), b"test-original-pptx")
        self.assertEqual((path / "media" / "intro.mp4").read_bytes(), b"test-original-video")
        self.assertEqual((path / "rendered" / "page-1.jpg").read_bytes(), b"test-preview")

    def test_upgrade_uses_old_mount_and_next_release_reuses_new_data(self):
        old = self.root / "old release" / "runtime"
        self.create_data(old)
        self.mount.write_text(str(old))
        upgraded = self.start()
        self.assertEqual(upgraded.returncode, 0, upgraded.stderr)
        self.assertEqual(Path(self.mount.read_text().rstrip("\n")), self.data)
        self.verify_data(self.data)
        self.verify_data(old)
        trace = self.trace.read_text().splitlines()
        self.assertLess(trace.index("compose build academy media-worker"), trace.index("compose stop notification-worker media-worker academy backup-export"))
        self.assertLess(trace.index("compose stop notification-worker media-worker academy backup-export"), trace.index("compose up -d --no-build --pull never --wait"))

        self.trace.write_text("")
        self.mount.unlink()  # Simulate docker compose down before the next upgrade.
        newer_release = self.release_directory("different release")
        self.assertEqual(self.start(release=newer_release).returncode, 0)
        self.assertNotIn("compose stop", self.trace.read_text())
        self.assertNotIn("compose build", self.trace.read_text())
        self.assertIn("compose up -d --no-build --pull never --wait", self.trace.read_text())
        self.verify_data(self.data)

    def test_rebuilds_only_missing_images_and_reports_startup_separately(self):
        version = (self.release / "VERSION").read_text().strip()
        for missing in ("academy", "media-worker"):
            with self.subTest(missing=missing):
                self.trace.write_text("")
                for service in ("academy", "media-worker"):
                    image = Path(f"{self.trace}.zhixu-academy-{service}:{version}")
                    if service == missing:
                        image.unlink(missing_ok=True)
                    else:
                        image.touch()
                result = self.start()
                self.assertEqual(result.returncode, 0, result.stderr)
                actions = self.trace.read_text().splitlines()
                self.assertEqual([line for line in actions if line.startswith("compose build")],
                                 [f"compose build {missing}"])
                self.assertIn("镜像构建完成，耗时", result.stdout)
                self.assertIn("容器已就绪，启动耗时", result.stdout)
                self.assertLess(actions.index(f"compose build {missing}"),
                                actions.index("compose up -d --no-build --pull never --wait"))

    def test_private_database_password_persists(self):
        self.assertEqual(self.start().returncode,0)
        key = self.data / ".secrets" / "postgres"
        self.assertEqual(key.stat().st_mode & 0o777, 0o600)
        value = key.read_text().strip()
        self.assertRegex(value, r"^[0-9a-f]{64}$")
        self.assertNotIn(value,self.trace.read_text())
        self.assertEqual(self.start().returncode,0)
        self.assertEqual(key.read_text().strip(),value)
        self.assertEqual(self.trace.read_text().count("compose pull postgres"),1)

    def test_pg_cold_copy_stops_server_and_rotates_once(self):
        old = self.root / "pg source"
        self.create_data(old)
        pg = old / "postgres"
        (pg / "global").mkdir(parents=True)
        (pg / "PG_VERSION").write_text("16")
        (pg / "global" / "pg_control").write_bytes(b"test")
        self.mount.write_text(str(old))
        result = self.start(DOCKER_TEST_PG="1", DOCKER_TEST_FAIL_ROTATE="1")
        self.assertNotEqual(result.returncode,0)
        trace = self.trace.read_text()
        self.assertLess(trace.index("compose stop -t 120 postgres"), trace.index("compose up"))
        self.assertEqual((self.data / "postgres/global/pg_control").read_bytes(), b"test")
        marker = self.data / ".secrets/rotate-postgres"
        self.assertTrue(marker.exists())
        self.assertEqual(self.start().returncode,0)
        self.assertFalse(marker.exists())
        self.assertEqual(self.start().returncode,0)
        self.assertEqual(self.trace.read_text().count("compose exec -T postgres"),2)

    def test_running_postgres_source_is_rejected(self):
        old = self.root / "other"
        self.create_data(old)
        (old / "postgres").mkdir()
        (old / "postgres/postmaster.pid").write_text("123")
        result = self.start("--from",str(old))
        self.assertNotEqual(result.returncode,0)
        self.assertIn("尚未正常停止",result.stderr)
        self.assertFalse(self.data.exists())
        self.assertNotIn("compose up",self.trace.read_text())

    def test_recover_old_backup_when_current_container_points_to_other_data(self):
        old = self.root / "backup"
        self.create_data(old)
        current = self.root / "partly replaced release" / "runtime"
        self.mount.write_text(str(current))
        recovered = self.root / "data disk" / "recovered"
        result = self.start("--from", str(old), DOCKER_TEST_DOTENV_DIR=str(recovered))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(Path(self.mount.read_text().rstrip("\n")), recovered)
        self.verify_data(recovered)
        self.verify_data(old)

    def test_missing_previous_database_stops_before_initializing(self):
        old = self.root / "missing database"
        old.mkdir()
        self.mount.write_text(str(old))
        result = self.start()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("找不到有效数据库", result.stderr)
        self.assertFalse(self.data.exists())
        self.assertNotIn("compose up", self.trace.read_text())

    def test_explicit_restore_cannot_overwrite_existing_database(self):
        self.create_data(self.data)
        other = self.root / "other backup"
        self.create_data(other)
        result = self.start("--from", str(other))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("目标目录已有数据库", result.stderr)
        self.assertNotIn("compose up", self.trace.read_text())
        self.verify_data(self.data)
        self.verify_data(other)
