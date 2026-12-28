import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
import provision as p


class ProvisionTests(unittest.TestCase):
    """Never start Docker, a real desktop, or the user's browser."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        lab = base / 'Lab'
        (lab / 'private').mkdir(parents=True)
        (lab / 'private/network.json').write_text('dummy-key')
        (lab / 'resolv.conf').touch()
        (lab / '30-user-setup').touch()
        self.enterContext(patch.object(p, 'DESKTOPS', base / 'data/desktops'))
        self.enterContext(patch.object(p, 'LAB', lab))
        self.sock = self.enterContext(patch.object(p.socket, 'socket'))
        self.docker = self.enterContext(patch.object(p, '_docker', return_value=''))
        self.launch = self.enterContext(patch.object(p.sp, 'Popen'))
        self.item = p.get_item(3100)
        self.folder = Path(self.item['folder'])
        self.volumes = [('volume', f'ccddesk3100_{k}', 'ccddesk3100', k, '') for k in p.VOLUMES]

    def test_invalid_port(self):
        for bad in (3000, 3099, '3100', 3100.5, 4000, True):
            with self.assertRaises(RuntimeError):
                p.create(bad)
        self.assertFalse(p.DESKTOPS.exists())
        self.docker.assert_not_called()

    def test_blank_template_only(self):
        self.assertEqual(p.create(3100), self.item)
        conf = json.loads((self.folder / 'compose.yaml').read_text())
        self.assertEqual(set(conf['volumes']), set(p.VOLUMES))
        self.assertTrue(all(not v for v in conf['volumes'].values()))
        self.assertNotIn('dummy-key', str(conf))
        gateway = conf['services']['net']
        desktop = conf['services']['desktop']
        self.assertEqual(gateway['ports'], ['127.0.0.1:3100:3000'])
        self.assertTrue(gateway['volumes'][0]['source'].endswith('/private/network.json'))
        self.assertNotIn('network.json', str(desktop))
        for mount in gateway['volumes'] + desktop['volumes']:
            if isinstance(mount, dict):
                self.assertTrue(mount['read_only'])
                self.assertFalse(mount['bind']['create_host_path'])
        self.assertEqual({x.name for x in self.folder.iterdir()}, {'open_claude.py', 'compose.yaml'})
        compile(Path(self.item['launcher']).read_text(), 'open_claude.py', 'exec')
        self.launch.assert_not_called()
        self.assertTrue(all('up' not in call.args for call in self.docker.call_args_list))
        with self.assertRaises(RuntimeError):
            p.create(3100)
        self.assertEqual(json.loads((self.folder / 'compose.yaml').read_text()), conf)

    def test_existing_project_volume_or_network(self):
        for resource in self.volumes + [
            ('network', 'ccddesk3100_default', '', '', ''),
            ('container', 'different-name', 'ccddesk3100', '', ''),
            ('container', 'ccddesk3100-net-1', '', '', ''),
        ]:
            with self.assertRaises(RuntimeError):
                p._check(self.item, ([resource], []))
        p._check(self.item, (self.volumes, []), existing=True)
        with self.assertRaises(RuntimeError):
            p._check(self.item, (self.volumes[1:], []), existing=True)
        with self.assertRaises(RuntimeError):
            p._check(self.item, (self.volumes, [('unrelated', {}, {'ccddesk3100_home'})]), existing=True)

    def test_existing_assignment_and_volume_mismatch(self):
        rows = self.volumes + [
            ('container', 'ccddesk3100-desktop-1', 'ccddesk3100', 'desktop', '3100'),
            ('container', 'ccddesk3100-net-1', 'ccddesk3100', 'net', '3100'),
            ('network', 'ccddesk3100_default', 'ccddesk3100', 'default', '3100'),
        ]
        portmap = {'3000/tcp': [{'HostIp': '127.0.0.1', 'HostPort': '3100'}]}
        mounts = {row[1] for row in self.volumes}
        bindings = [('ccddesk3100-net-1', portmap, set()), ('ccddesk3100-desktop-1', {}, mounts)]
        p._check(self.item, (rows, bindings), existing=True)
        self.sock.assert_not_called()
        portmap['3000/tcp'][0]['HostIp'] = '0.0.0.0'
        with self.assertRaises(RuntimeError):
            p._check(self.item, (rows, bindings), existing=True)
        portmap['3000/tcp'][0]['HostIp'] = '127.0.0.1'
        mounts.add('ccdlab_home')
        with self.assertRaises(RuntimeError):
            p._check(self.item, (rows, bindings), existing=True)

    def test_inventory_and_next_port(self):
        self.folder.mkdir(parents=True)
        self.docker.side_effect = ['old-container|other|net|\n', 'ccddesk3101_code|||\n',
                                   'othernet|ccddesk3102||\n',
                                   '/old-container|{"3000/tcp":[{"HostPort":"3103"}]}|;\n']
        self.sock.return_value.__enter__.return_value.bind.side_effect = [OSError(), None]
        self.assertEqual(p.available_port(), 3105)
        self.assertEqual(len(self.docker.call_args_list), 4)

    def test_failed_template_cleanup(self):
        with patch.object(p, '_compose', side_effect=RuntimeError('bad config')):
            with self.assertRaises(RuntimeError):
                p.create(3100)
        self.assertFalse(self.folder.exists())
        self.assertTrue((p.LAB / 'private/network.json').exists())

    def test_launch_blocks_partial_restore_or_unknown_config(self):
        p.create(3100)
        self.docker.reset_mock()
        (self.folder / 'RESTORING').touch()
        with self.assertRaises(RuntimeError):
            p._start(self.item)
        (self.folder / 'RESTORING').unlink()
        (self.folder / 'compose.yaml').write_text('{}')
        with self.assertRaises(RuntimeError):
            p._start(self.item)
        self.docker.assert_not_called()
        self.launch.assert_not_called()

    def test_launch_restored_project(self):
        p.create(3100)
        self.docker.return_value = 'ok'
        self.docker.reset_mock()
        with patch.object(p, '_inventory', return_value=(self.volumes, [])), \
                patch.object(p, '_page_ready', return_value=True):
            p._start(self.item)
        calls = self.docker.call_args_list
        compose = next(c for c in calls if c.args[0] == 'compose')
        self.assertIn('ccddesk3100', compose.args)
        self.assertIn('--no-recreate', compose.args)
        self.assertIn('ccddesk3100-desktop-1', calls[-1].args)
        self.assertTrue((self.folder / 'INITIALIZED').exists())
        self.assertIn('--app=http://127.0.0.1:3100/', self.launch.call_args.args[0])
        with self.assertRaises(RuntimeError):
            p._check(self.item, ([], []), existing=True)


if __name__ == '__main__':
    unittest.main()
