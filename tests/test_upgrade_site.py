"""Git update safety checks. No Docker or network required."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import upgrade_site as site


class GitUpgrade(unittest.TestCase):
    def test_stable_tag_order(self):
        self.assertGreater(site.version('v0.5.11'), site.version('v0.5.9'))
        for tag in ['v0.5.12-rc.1', 'v0.5.0-dev', 'v0.4.20', 'v0.6.0', 'v0.5.01']:
            with self.assertRaises(site.OpsError):
                site.version(tag)

    def test_dirty_tree_rejected_even_in_local_mode(self):
        with patch.object(site, 'read', return_value=' M README.md'), patch.object(site, 'run') as run:
            with self.assertRaises(site.OpsError):
                site.target_revision(True)
            run.assert_not_called()

    def test_only_remote_stable_tag_on_main_selected(self):
        with patch.object(site, 'read', side_effect=[
                '', 'main', 'v0.5.998\nv0.5.999\nv0.5.999-rc.2',
                'abc refs/tags/v0.5.998\ndef refs/tags/v0.5.999-rc.2', 'abc', 'commit', 'v0.5.998'
        ]), patch.object(site, 'run') as run:
            self.assertEqual(site.target_revision(False), ('v0.5.998', 'commit'))
            run.assert_called_with('git', 'merge-base', '--is-ancestor', 'HEAD', 'commit')

    def test_backup_error_restarts_original_containers_without_switch(self):
        import tempfile
        old = {key: (key, 'img', 'tag') for key in site.SERVICES}
        pinned = {key: {'image': key} for key in old}
        with patch.object(site, 'read', return_value='img'), tempfile.TemporaryDirectory() as d, patch.object(site, 'ROOT', Path(d)), \
                patch.object(site, 'run') as run, patch.object(site, 'stop'), \
                patch.object(site, 'snapshot', side_effect=OSError('disk full')):
            with self.assertRaises(OSError):
                site.switch(old, 'new', 'a'*32, b'compose', pinned)
            run.assert_called_with('docker', 'start', 'postgres', *site.WRITERS)
            self.assertFalse(any('up' in call.args for call in run.call_args_list))

    def test_rebuild_preserves_original_and_failed_start_restores_it(self):
        import tempfile
        old = {'academy': ('container', 'old-id', 'app:v1')}
        refs = {'old-id': 'old-id', 'app:v1': 'old-id'}
        def command(*args):
            if args[:3] == ('docker', 'image', 'tag'):
                refs[args[-1]] = refs[args[-2]]
            elif 'build' in args:
                refs.pop('old-id')
                refs['app:v1'] = 'new-id'
            elif args == (*site.COMPOSE, *site.UP):
                raise OSError('unhealthy')
        with tempfile.TemporaryDirectory() as d, patch.object(site, 'ROOT', Path(d)), \
                patch.object(site, 'run', side_effect=command), patch.object(site, 'stop'), \
                patch.object(site, 'read', side_effect=lambda *args: 'backup-export' if args[-1] == '--services' else refs[args[-1]]), \
                patch.object(site, 'snapshot') as snapshot:
            pinned = site.build_with_rollback(old, 'token')
            self.assertEqual(refs['app:v1'], 'new-id')
            with self.assertRaisesRegex(site.OpsError, '已恢复'):
                site.switch(old, 'app:v1', 'token', b'compose', pinned)
            snapshot.assert_called_with('app:v1', 'rollback', 'token')
            self.assertEqual(refs['app:v1'], 'old-id')

    def test_replaced_pin_blocks_shutdown(self):
        with patch.object(site, 'read', return_value='wrong'), patch.object(site, 'stop') as stop:
            with self.assertRaises(site.OpsError):
                site.switch({'app': ('id', 'expected', 'app:v1')}, 'new', 'token', b'', {'app': {'image': 'pin'}})
            stop.assert_not_called()

    def test_conflicting_shared_tag_rejected(self):
        with patch.object(site, 'read', return_value='one'), self.assertRaisesRegex(site.OpsError, '多个'):
            site.verify_images({'app': ('a', 'one', 'shared'), 'worker': ('b', 'two', 'shared')})
