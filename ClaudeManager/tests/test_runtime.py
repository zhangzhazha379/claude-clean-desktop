"""Hermetic status/launch/stop tests. No actual processes or desktop actions."""
from pathlib import Path
import ctypes
import json
import os
import subprocess
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
import runtime as rt
import diagnostics as diag


def item(key='3001'):
    if key in rt.BUILTINS:
        kind, project, script = rt.BUILTINS[key]
    else:
        kind, project = 'custom', 'ccddesk' + key
        script = rt.ROOT / 'ClaudeManager/data/desktops' / key / 'open_claude.py'
    return dict(id=key, kind=kind, project=project, port=0 if key == 'web' else int(key),
                folder=str(script.parent), launcher=str(script))


def rows(key='3001', state='running'):
    it = item(key)
    desk, net = rt._names(it)
    mounts = {dest: 'testvol' + str(i) for i, dest in enumerate(sorted(rt._MOUNTS))}
    mapping = {
        desk: dict(cid='a' * 64, project=it['project'], role='desktop', state=state,
                   ports={}, network='container:' + 'b' * 64, volumes=mounts),
        net: dict(cid='b' * 64, project=it['project'], role='net', state=state,
                  ports={'3000/tcp': [{'HostIp': '127.0.0.1', 'HostPort': key}]},
                  network='test_default', volumes={}),
    }
    if key == '3003':
        mapping[desk].update(studio='3003', volumes=dict(rt._STUDIO_VOLUMES))
        mapping[net].update(studio='3003')
    return mapping


def result(stdout='', code=0, stderr=''):
    return subprocess.CompletedProcess([], code, stdout, stderr)


def inspect_text(key='3001'):
    lines = []
    for name, row in rows(key).items():
        mounts = ''.join(f'{volume}:{dest} ' for dest, volume in row['volumes'].items())
        lines.append('|'.join([row['cid'], '/' + name, row['project'], row['role'], row['state'],
                               json.dumps(row['ports']), row['network'], row.get('studio', ''), mounts]))
    return '\n'.join(lines)


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.host = dict(wg=True, known=True, ports=set(), edge=0, proxy=0, handle=0,
                         web=False, opening=False)
        self.host_mock = self.enterContext(patch.object(rt, '_host', return_value=self.host))
        self.inspect = self.enterContext(patch.object(rt, '_inspect', return_value=rows()))
        self.docker = self.enterContext(patch.object(rt, '_docker'))
        self.page = self.enterContext(patch.object(rt, '_page', return_value=True))
        self.spawn = self.enterContext(patch.object(rt, '_spawn'))
        self.enterContext(patch.object(rt.sp, 'run', side_effect=AssertionError('real process')))
        self.enterContext(patch.object(rt.sp, 'Popen', side_effect=AssertionError('real launch')))

    def test_normal_status_does_not_start_or_request_stats(self):
        snap = rt.snapshot([item()])
        self.assertTrue(snap['docker'])
        self.assertEqual(snap['items']['3001']['state'], 'running')
        self.page.assert_called_once_with(3001)
        self.docker.assert_not_called()
        self.spawn.assert_not_called()

    def test_engine_off_does_not_imply_missing(self):
        self.inspect.return_value = None
        snap = rt.snapshot([item(), item('web')])
        self.assertFalse(snap['docker'])
        self.assertEqual(snap['items']['3001']['state'], 'unknown')
        self.assertEqual(snap['items']['web']['state'], 'ready')
        self.page.assert_not_called()




    def test_studio_resource_totals(self):
        self.inspect.return_value = rows('3003')
        stats = {'ccdstudio-desktop-1': (1.25, 1024), 'ccdstudio-net-1': (0.25, 1024)}
        disk = {name: 1024 for name in rt._STUDIO_VOLUMES.values()}
        with patch.object(rt, '_usage', return_value=stats), patch.object(rt, '_volume_sizes', return_value=disk):
            rec = rt.snapshot([item('3003')], metrics=True)['items']['3003']
        self.assertEqual((rec['cpu'], rec['memory'], rec['disk']), ('1.5%', '2.0 KiB', '5.0 KiB'))

    def test_studio_ownership_guard(self):
        for service in ('desktop', 'net', 'volume'):
            data = rows('3003')
            if service == 'volume':
                data['ccdstudio-desktop-1']['volumes']['/config'] = 'ccdcrown_home'
            else:
                del data['ccdstudio-' + service + '-1']['studio']
            self.inspect.return_value = data
            with self.subTest(service=service):
                self.assertEqual(rt.snapshot([item('3003')])['items']['3003']['state'], 'unknown')
                with self.assertRaisesRegex(RuntimeError, '3003'):
                    rt.stop(item('3003'))
                self.docker.assert_not_called()
                self.page.assert_not_called()


    def test_aggregates_only_correct_containers_and_desktop_volumes(self):
        self.docker.side_effect = lambda action, *a, **kw: (
            result('ccdlab-desktop-1|0.70%|1GiB / 4GiB\nccdlab-net-1|0.30%|32MiB / 12GiB\n')
            if action == 'stats' else
            result(''.join(f'testvol{i}|1.024MB\n' for i in range(5)) + 'irrelevant|1GB\n'))
        row = rt.snapshot([item()], metrics=True)['items']['3001']
        self.assertEqual(row['cpu'], '1.0%')
        self.assertEqual(row['memory'], '1.0 GiB')
        self.assertEqual(row['disk'], '4.9 MiB')
        self.assertEqual(rt._bytes('45B'), 45)
        self.assertEqual(rt._bytes('128kB'), 128000)

    def test_existing_web_profile_switches_instead_of_launching(self):
        self.host.update(edge=123, proxy=1234, ports={1234})
        self.assertEqual(rt._web_status(self.host)['state'], 'running')
        with patch.object(rt, '_focus_web', return_value=True) as focus:
            self.assertIn('切换', rt.launch(item('web')))
            focus.assert_called_once()
        self.spawn.assert_not_called()
        self.inspect.assert_not_called()

    def test_no_docker_or_vpn_stop_for_web(self):
        self.host.update(wg=False)
        self.assertEqual(rt._web_status(self.host)['state'], 'ready')
        with self.assertRaises(RuntimeError):
            rt.stop(item('web'))
        rt.launch(item('web'))
        self.spawn.assert_called_once()
        self.inspect.assert_not_called()
        self.docker.assert_not_called()

    def test_custom_missing_first_launch(self):
        self.inspect.return_value = {}
        it = item('3751')
        with patch.object(Path, 'is_file', return_value=True), patch.object(Path, 'exists', return_value=False):
            self.assertEqual(rt.snapshot([it])['items']['3751']['state'], 'missing')
            rt.launch(it)
        args, folder = self.spawn.call_args.args
        self.assertEqual(args[1:3], ['-I', '-B'])
        self.assertEqual(args[-1], Path(it['launcher']))
        self.assertEqual(folder, Path(it['folder']))

    def test_custom_restoring_blocked(self):
        with patch.object(Path, 'is_file', return_value=True), patch.object(Path, 'exists', return_value=True):
            with self.assertRaises(RuntimeError):
                rt.launch(item('3751'))
        self.spawn.assert_not_called()

    def test_conflicting_local_listener_blocks_start(self):
        self.host['ports'].add(3001)
        self.inspect.return_value = rows(state='exited')
        with self.assertRaises(RuntimeError):
            rt.launch(item())
        self.spawn.assert_not_called()

    def test_untrusted_paths_and_ownership(self):
        for changed in ({'launcher': 'untrusted.py'}, {'project': 'ccdcrown'}, {'port': 3000}):
            with self.assertRaises(RuntimeError):
                rt.launch(dict(item(), **changed))
        for field, value in [('project', 'other'), ('role', 'other'), ('ports', {})]:
            listing = rows()
            listing['ccdlab-net-1'][field] = value
            self.inspect.return_value = listing
            self.assertEqual(rt.snapshot([item()])['items']['3001']['state'], 'unknown')
            with self.assertRaises(RuntimeError):
                rt.stop(item())
        self.docker.assert_not_called()
        self.spawn.assert_not_called()
        self.page.assert_not_called()

    def test_stop_by_verified_id_desktop_before_network(self):
        self.inspect.side_effect = [rows(), rows(state='exited')]
        self.docker.return_value = result()
        rt.stop(item())
        self.assertEqual([call.args for call in self.docker.call_args_list],
                         [('stop', '--time', '20', char * 64) for char in ('a', 'b')])

    def test_stop_failed_does_not_tear_down_network(self):
        self.docker.return_value = result(code=1)
        with self.assertRaises(RuntimeError):
            rt.stop(item())
        self.docker.assert_called_once()

    def test_docker_start_followed_by_recheck(self):
        self.inspect.side_effect = [None, None, rows()]
        with patch.object(rt.time, 'sleep'):
            rt.launch(item())
        self.assertEqual(self.spawn.call_count, 2)
        self.assertEqual(self.spawn.call_args_list[0].args[0][0].name, 'Docker Desktop.exe')

    def test_opening_blocks_another_launcher(self):
        self.host.update(opening=True)
        self.assertIn('仍在运行', rt.launch(item()))
        self.spawn.assert_not_called()


class DockerFormatTests(unittest.TestCase):
    def test_env_removes_remote_context(self):
        with patch.dict(os.environ, {'DOCKER_HOST': 'tcp://example.invalid:2375',
                                    'DOCKER_CONTEXT': 'other', 'COMPOSE_PROJECT_NAME': 'other'}):
            env = rt.docker_env()
        self.assertEqual(env['DOCKER_HOST'], rt.ENGINE)
        self.assertNotIn('DOCKER_CONTEXT', env)
        self.assertNotIn('COMPOSE_PROJECT_NAME', env)

    def test_parse_valid_and_missing_projects_together(self):
        with patch.object(rt, '_docker', return_value=result(inspect_text('3003'))):
            self.assertEqual(rt._inspect([item('3003')]), rows('3003'))
        stderr = '\n'.join('Error response from daemon: No such container: ' + name
                           for name in rt._names(item('3751')))
        with patch.object(rt, '_docker', return_value=result(inspect_text(), 1, stderr)):
            self.assertEqual(rt._inspect([item(), item('3751')]), rows())
        with patch.object(rt, '_docker', return_value=result('', 1, 'access denied')):
            self.assertIsNone(rt._inspect([item()]))





if __name__ == '__main__':
    unittest.main()
