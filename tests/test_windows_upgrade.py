import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from scripts.windows import upgrade


class WindowsUpgrade(unittest.TestCase):
    root = r'E:\知序学堂-offline'
    version = 'v0.4.20-rc.6'

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.site = Path(directory.name) / '知序学堂-offline'
        self.release = Path(directory.name) / 'release'
        self.release.mkdir()
        self.data = self.site / 'data'
        for item in ['postgres/global', 'postgres/base', 'rendered', 'media']:
            (self.data / item).mkdir(parents=True)
        (self.data / 'postgres/PG_VERSION').write_text('16\n')
        (self.data / 'postgres/global/pg_control').write_bytes(b'test')
        (self.site / 'compose.yaml').write_text('old')
        (self.site / 'VERSION').write_text('v0.4.14')
        (self.release / 'VERSION').write_text(self.version)
        (self.release / 'compose.yaml').write_text('new')
        (self.release / 'COMMIT').write_text('new revision')
        for name in ('04-start.bat','05-online-update.bat','online.ps1','online_update.py','06-backup.bat','07-verify-backup.bat','08-restore.bat','09-resume.bat','recovery.ps1','deploy.ps1','env.example','rotate.sh'):
            (self.release / name).write_text(name)
        mount = lambda target, extra: dict(type='bind', target=target, source=self.root+'/data'+extra)
        services = {k:dict(volumes=[mount('/data','')], image=k+':'+self.version)
                    for k in ('academy','notification-worker','media-worker')}
        services['postgres'] = dict(volumes=[mount('/var/lib/postgresql/data','/postgres'),
                                             mount('/run/secrets/postgres','/.secrets/postgres')])
        services['academy']['ports'] = [dict(target=8765, host_ip='127.0.0.1', published='8765')]
        self.cfg = dict(name='zhixu-academy',services=services)
        self.containers = [
            dict(Config=dict(Labels={'com.docker.compose.project':'zhixu-academy',
                                     'com.docker.compose.service':'academy'}),
                 HostConfig=dict(PortBindings={'8765/tcp':[dict(HostIp='127.0.0.1',HostPort='8765')]}),
                 Mounts=[dict(Destination='/data',Type='bind',Source='/run/desktop/mnt/host/e/知序学堂-offline/data')])]

        self.containers.append(dict(Config=dict(Labels={'com.docker.compose.project':'zhixu-academy',
                     'com.docker.compose.service':'postgres'}), Mounts=[dict(Destination='/var/lib/postgresql/data',
                      Type='bind', Source='/host_mnt/e/知序学堂-offline/data/postgres')]))

    def check(self):
        upgrade.preflight(self.site,self.root,self.version,self.cfg,self.containers)

    def test_in_place_keeps_files_and_configuration(self):
        env = self.site / '.env'
        env.write_bytes(b'ACADEMY_PORT=8765\r\n')
        media = self.data / 'media/large.mp4'
        with media.open('wb') as stream:
            stream.truncate(2**31 + 1)
        before = media.stat()
        self.check()
        upgrade.activate(self.site,self.release)
        self.assertEqual((media.stat().st_ino,media.stat().st_size,media.stat().st_mtime_ns),
                         (before.st_ino,before.st_size,before.st_mtime_ns))
        self.assertEqual(env.read_bytes(), b'ACADEMY_PORT=8765\r\n')
        self.assertEqual((self.site/'compose.yaml').read_text(),'new')
        self.assertEqual(next((self.site/'upgrade-history').glob('*/compose.yaml')).read_text(),'old')
        self.assertEqual({p.name for p in (self.site/'upgrade-history').glob('*/*')},{'compose.yaml','VERSION'})
        self.assertTrue((self.data/'.secrets/rotate-postgres').is_file())
        secret = self.data/'.secrets/postgres'
        key = secret.read_bytes()
        (self.data/'.secrets/rotate-postgres').unlink()
        upgrade.activate(self.site,self.release)
        self.assertEqual(secret.read_bytes(),key)
        self.assertFalse((self.data/'.secrets/rotate-postgres').exists())

    def test_wrong_container(self):
        self.containers[0]['Mounts'][0]['Source'] = '/host_mnt/d/other/data'
        with self.assertRaises(ValueError):
            self.check()

    def test_wrong_config(self):
        self.cfg['services']['postgres']['volumes'][0]['source'] = 'D:/other'
        with self.assertRaises(ValueError):
            self.check()

    def test_missing_db(self):
        (self.data/'postgres/global/pg_control').unlink()
        with self.assertRaises(ValueError):
            self.check()
        self.assertFalse((self.data/'.secrets').exists())

    def test_external_db(self):
        self.cfg['services']['academy']['environment'] = {'DATABASE_URL':True}
        with self.assertRaises(ValueError):
            self.check()

    def test_running_db(self):
        (self.data/'postgres/postmaster.pid').touch()
        with self.assertRaises(ValueError):
            upgrade.activate(self.site,self.release)
        self.assertFalse((self.site/'upgrade-history').exists())

    def test_lost_key(self):
        (self.site/'VERSION').write_text(self.version)
        with self.assertRaises(ValueError):
            self.check()

    def test_observed_lan_binding(self):
        bind = self.containers[0]['HostConfig']['PortBindings']['8765/tcp'][0]
        bind['HostIp'] = '0.0.0.0'
        capture = io.StringIO()
        with contextlib.redirect_stdout(capture):
            self.check()
        self.assertIn('PRESERVE_LEGACY_BIND',capture.getvalue())
        self.assertFalse((self.site/'.env').exists())
        upgrade.activate(self.site,self.release,True)
        self.assertIn('ACADEMY_HOST=0.0.0.0',(self.site/'.env').read_text())

    def test_port_drift(self):
        self.containers[0]['HostConfig']['PortBindings']['8765/tcp'][0]['HostPort']='80'
        with self.assertRaises(ValueError):
            self.check()

    def test_legacy_db_and_wrong_db(self):
        self.containers[0]['Config']['LegacyDb'] = True
        self.check()
        self.containers[0]['Config']['ExternalDb'] = True
        with self.assertRaises(ValueError):
            self.check()

    def test_wrong_pg_mount(self):
        self.containers[1]['Mounts'][0]['Source'] = '/other/postgres'
        with self.assertRaises(ValueError):
            self.check()

    def test_no_project(self):
        self.containers.clear()
        with self.assertRaises(ValueError):
            self.check()

    def test_upgrade_rc3(self):
        (self.site/'VERSION').write_text('v0.4.20-rc.3')
        secret = self.data / '.secrets/postgres'
        secret.parent.mkdir()
        secret.write_text('1'*64)
        self.check()
        upgrade.activate(self.site,self.release)
        self.assertEqual(secret.read_text(),'1'*64)
        self.assertFalse((secret.parent/'rotate-postgres').exists())
        self.assertTrue((self.site/'04-start.bat').is_file())
        for name in ('05-online-update.bat', 'online.ps1', 'online_update.py'):
            self.assertEqual((self.site/name).read_text(), name)

    def test_unsupported_or_newer(self):
        (self.site/'VERSION').write_text('v0.5.0')
        (self.data/'.secrets').mkdir()
        (self.data/'.secrets/postgres').write_text('2'*64)
        with self.assertRaises(ValueError):
            self.check()

    def test_upgrade_rc4_preserves_rotation_helper(self):
        (self.site/'VERSION').write_text('v0.4.20-rc.4')
        secret = self.data/'.secrets/postgres'
        secret.parent.mkdir()
        secret.write_text('3'*64)
        self.check()
        upgrade.activate(self.site,self.release)
        self.assertEqual((self.site/'rotate.sh').read_text(),'rotate.sh')
        self.assertEqual(secret.read_text(),'3'*64)

    def test_upgrade_rc5_preserves_database_secret(self):
        (self.site/'VERSION').write_text('v0.4.20-rc.5')
        secret = self.data/'.secrets/postgres'
        secret.parent.mkdir()
        secret.write_text('4'*64)
        self.check()
        upgrade.activate(self.site,self.release)
        self.assertEqual(secret.read_text(),'4'*64)
        self.assertEqual((self.site/'VERSION').read_text(),self.version)

    def test_missing_release_file_leaves_site_untouched(self):
        (self.release/'rotate.sh').unlink()
        with self.assertRaises(ValueError):
            upgrade.activate(self.site,self.release)
        self.assertFalse((self.site/'upgrade-history').exists())
        self.assertFalse((self.data/'.secrets').exists())
        self.assertEqual((self.site/'VERSION').read_text(),'v0.4.14')

    def set_current_site(self, tag='v0.4.20-rc.6'):
        (self.site/'VERSION').write_text(tag)
        (self.data/'.secrets').mkdir(exist_ok=True)
        (self.data/'.secrets/postgres').write_text('1'*64)
        self.version = 'v0.5.11'
        (self.release/'VERSION').write_text(self.version)
        for svc in ('academy','notification-worker','media-worker'):
            self.cfg['services'][svc]['image'] = svc + ':' + self.version

    def test_stable_upgrade_matrix(self):
        for tag in ('v0.4.20-rc.6','v0.5.0','v0.5.9','v0.5.10','v0.5.11'):
            self.set_current_site(tag)
            self.check()
        for tag in ('v0.5.12','v0.6.0','v0.4.20-rc.7','v0.5.1-dev'):
            self.set_current_site(tag)
            with self.assertRaises(ValueError):
                self.check()

    def test_recover_data_env_and_descriptors_after_failed_start(self):
        self.set_current_site()
        marker = self.data/'media/课程.mp4'
        marker.write_bytes(b'original')
        (self.site/'.env').write_bytes(b'ACADEMY_PORT=8765\r\n')
        token = 'b'*32
        before = upgrade.manifest(self.site)
        upgrade.checkpoint(self.site, token, 'space')
        self.assertFalse((self.site/'upgrade-history').exists())
        upgrade.checkpoint(self.site, token, 'backup')
        upgrade.activate(self.site, self.release)
        marker.write_bytes(b'changed')
        (self.data/'.secrets/postgres').write_text('2'*64)
        (self.site/'.env').unlink()
        upgrade.checkpoint(self.site, token, 'rollback')
        self.assertEqual(before, upgrade.manifest(self.site))
        self.assertEqual((self.site/'upgrade-history'/(token+'-failed')/'data/media/课程.mp4').read_bytes(),b'changed')

    def test_verified_backup_required_before_restore(self):
        self.set_current_site()
        token = 'c'*32
        upgrade.checkpoint(self.site, token, 'backup')
        (self.site/'upgrade-history'/token/'data/postgres/PG_VERSION').write_text('17')
        before = upgrade.manifest(self.site)
        with self.assertRaises(ValueError):
            upgrade.checkpoint(self.site, token, 'rollback')
        self.assertEqual(before, upgrade.manifest(self.site))

    def test_running_site_cannot_be_copied(self):
        self.set_current_site()
        (self.data/'postgres/postmaster.pid').touch()
        with self.assertRaises(ValueError):
            upgrade.checkpoint(self.site, 'c'*32, 'backup')

    def test_preflight_space_and_invalid_paths(self):
        from unittest.mock import patch
        self.set_current_site()
        with patch.object(upgrade.shutil, 'disk_usage') as usage:
            usage.return_value.free = 0
            with self.assertRaisesRegex(ValueError, '空间不足'):
                upgrade.checkpoint(self.site, 'c'*32, 'space')
        with self.assertRaises(ValueError):
            upgrade.checkpoint(self.site, '../oops', 'backup')
