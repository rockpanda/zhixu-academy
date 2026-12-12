"""Deployment operations with isolated files and a simulated Docker process."""
import csv
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import academy_ops as ops


class DeploymentOperations(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="academy ops,")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.data = self.root / "data"
        self.output = self.root / "backups"
        self.target = self.root / "restore"
        for folder in ("media", "rendered", "initial-passwords", ".secrets", "postgres"):
            (self.data / folder).mkdir(parents=True, exist_ok=True)
        for name in ("media/课件.pptx", "rendered/001.jpg", ops.KEY.as_posix(), ops.WECHAT_KEY.as_posix(), "initial-passwords/fixture.txt"):
            (self.data / name).write_bytes(b"test file")
        for name in ("media/.part-123", "rendered/.pending-123", ".secrets/postgres", "postgres/PG_VERSION"):
            (self.data / name).write_bytes(b"excluded")
        self.calls = []
        self.dump = b"PGDMPfixture"
        self.failed = None
        self.worker_running = True
        self.db_url = ""
        self.configured = {
            "academy": {"volumes": [{"source": str(self.data), "target": "/data", "type": "bind"}]},
            "media-worker": {},
            "postgres": {"image": "postgres:16-alpine"},
        }

        for name, stub in (
            ("config", lambda: self.configured),
            ("inspect_container", self.inspect),
            ("compose", self.compose),
            ("docker", self.docker),
        ):
            patcher = patch.object(ops, name, stub)
            patcher.start()
            self.addCleanup(patcher.stop)

    def inspect(self, service, optional=False):
        if optional:
            return None
        is_pg = service == "postgres"
        return {
            "Name": "/fixture-" + service,
            "Mounts": [{
                "Type": "bind",
                "Source": str(self.data / "postgres" if is_pg else self.data),
                "Destination": ops.DB_MOUNT if is_pg else "/data",
            }],
            "Config": {
                "Labels": {"org.opencontainers.image.version": "v0.4.16-rc.1"},
                "Env": ["DATABASE_URL=" + self.db_url],
            },
            "State": {"Running": self.worker_running or service != "media-worker"},
        }

    def compose(self, *args, **kwargs):
        self.calls.append(("compose", *args))
        if args[0] != "exec":
            return b""
        if args[3] == "pg_dump":
            if self.failed == "dump":
                raise ops.OpsError("fixture failure")
            kwargs["stdout"].write(self.dump)
            return b""
        self.assertEqual(args[3], "psql")
        return b"t\n"

    def docker(self, *args, **kwargs):
        self.calls.append(("docker", *args))
        if args[0] == "run":
            self.assertEqual(args[args.index("--network") + 1], "none")
            mounts = [next(csv.reader([args[i + 1]])) for i, arg in enumerate(args) if arg == "--mount"]
            self.assertEqual(len(mounts), 2)
            self.assertTrue(any(str(self.root) in field for mount in mounts for field in mount))
        elif args[0] == "inspect":
            return b"0\n"
        elif args[0] == "exec" and args[3] == "pg_restore":
            self.assertEqual(kwargs["stdin"].read(), self.dump)
            if self.failed == "restore":
                raise ops.OpsError("fixture restore failure")
        elif args[0] == "exec" and args[3] == "psql":
            return b"t\n"
        return b""

    def test_backup_and_restore_preserve_files_and_exclude_transient_data(self):
        old_mask = os.umask(0o077)
        self.addCleanup(os.umask, old_mask)
        bundle = ops.backup(self.output)
        self.assertIn(("compose", "stop", "--timeout", "120", "media-worker", "academy"), self.calls)
        self.assertIn(("compose", "start", "--wait", "--wait-timeout", "90", "academy", "media-worker"), self.calls)
        manifest = ops.verify(bundle)
        self.assertEqual(manifest["app_version"], "v0.4.16-rc.1")
        self.assertEqual(set(manifest["files"]), {
            "database.dump", "files/media/课件.pptx", "files/rendered/001.jpg",
            "files/.secrets/dingtalk.key", "files/.secrets/wechat.key", "files/initial-passwords/fixture.txt",
        })
        dump_command = next(call for call in self.calls if "pg_dump" in call)
        self.assertIn("--exclude-table-data=public.sessions", dump_command)
        self.assertEqual(ops.restore(bundle, self.target), self.target)
        self.assertEqual((self.target / "media/课件.pptx").read_bytes(), b"test file")
        self.assertEqual((self.target / ops.KEY).read_bytes(), b"test file")
        self.assertTrue((self.target / ".academy-volume").is_file())
        password = self.target / ".secrets/postgres"
        self.assertRegex(password.read_text().strip(), r"^[0-9a-f]{64}$")
        self.assertEqual(password.stat().st_mode & 0o777, 0o600)
        self.assertFalse((self.target / ops.DUMP).exists())

    def test_backup_failure_restarts_only_services_that_were_running(self):
        self.worker_running = False
        self.failed = "dump"
        with self.assertRaises(ops.OpsError):
            ops.backup(self.output)
        self.assertIn(("compose", "start", "--wait", "--wait-timeout", "90", "academy"), self.calls)
        self.assertEqual(list(self.output.iterdir()), [])
        self.assertFalse(self.data.with_name("data.launch-lock").exists())

    def test_restore_failure_does_not_create_live_target(self):
        bundle = ops.backup(self.output)
        self.failed = "restore"
        with self.assertRaisesRegex(ops.OpsError, "fixture restore failure"):
            ops.restore(bundle, self.target)
        self.assertFalse(self.target.exists())
        self.assertFalse(self.target.with_name("restore.launch-lock").exists())
        self.assertTrue(any(call[:3] == ("docker", "rm", "--force") for call in self.calls))

    def test_corrupt_file_and_wrong_file_list_are_rejected_before_import(self):
        bundle = ops.backup(self.output)
        (bundle / "files/media/课件.pptx").write_bytes(b"corrupted")
        with self.assertRaisesRegex(ops.OpsError, "文件校验失败"):
            ops.restore(bundle, self.target)
        self.assertFalse(self.target.exists())
        self.assertFalse(any(call[:2] == ("docker", "run") for call in self.calls))
        manifest = bundle / ops.MANIFEST
        body = json.loads(manifest.read_text())
        body["files"]["../other"] = {"bytes": 1, "sha256": "0"}
        manifest.write_text(json.dumps(body))
        with self.assertRaisesRegex(ops.OpsError, "清单与实际内容不一致"):
            ops.verify(bundle)

    def test_existing_target_and_symlink_are_rejected(self):
        bundle = ops.backup(self.output)
        self.target.mkdir()
        (self.target / "keep").write_text("preserve")
        with self.assertRaisesRegex(ops.OpsError, "恢复目标已存在"):
            ops.restore(bundle, self.target)
        self.assertEqual((self.target / "keep").read_text(), "preserve")
        (bundle / "redirect").symlink_to(self.target, target_is_directory=True)
        with self.assertRaisesRegex(ops.OpsError, "普通文件"):
            ops.verify(bundle)

    def test_legacy_compose_postgres_connection_can_be_backed_up(self):
        self.db_url = "postgresql://zhixu:fixture@postgres:5432/zhixu"
        self.assertTrue(ops.backup(self.output).is_dir())
        self.assertFalse(ops.bundled_database_url(self.db_url + "?host=external"))

    def test_external_database_or_data_lock_prevents_backup(self):
        self.db_url = "postgresql://external/fixture"
        with self.assertRaisesRegex(ops.OpsError, "外置库"):
            ops.backup(self.output)
        self.assertFalse(self.calls)
        self.db_url = ""
        self.data.with_name("data.launch-lock").mkdir()
        with self.assertRaisesRegex(ops.OpsError, "正在执行"):
            ops.backup(self.output)
        self.assertFalse(self.calls)

    def test_mismatched_running_mount_does_not_stop_services(self):
        self.configured["academy"]["volumes"][0]["source"] = str(self.data / "other")
        (self.data / "other").mkdir()
        with self.assertRaisesRegex(ops.OpsError, "实际挂载"):
            ops.backup(self.output)
        self.assertFalse(self.calls)
