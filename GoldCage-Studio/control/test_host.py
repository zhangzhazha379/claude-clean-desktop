"""Offline tests. No Docker commands, editors, screen captures or real media."""
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import time
import unittest
import struct
import uuid
from unittest.mock import Mock, patch

spec = importlib.util.spec_from_file_location('host3003', Path(__file__).with_name('host.py'))
host = importlib.util.module_from_spec(spec)
spec.loader.exec_module(host)


def request(name, **args):
    return {'name': name, 'args': args}


class HostTest(unittest.TestCase):
    def setUp(self):
        self.s = host.Session()
        self.addCleanup(self.s.close)
        self.child = Mock()
        self.child.poll.return_value = None
        self.s.child = self.child
        self.s._online(self.child)
        self.s.bridge.windows = Mock(return_value={})
        self.s.bridge.apps = {}
        self.s.bridge.ImageGrab = Mock()

    def test_paused_by_default_expiry_and_stale_view(self):
        self.assertNotEqual(host.MUTEX, r'Local\GCStudioSession')
        self.assertEqual(len(self.s.bridge.tools), 9)
        self.assertFalse(self.s.is_set())
        self.assertTrue(self.s.handle(request('studio_status'))['isError'])
        self.s.bridge.windows.assert_not_called()
        self.s.grant([])
        result = self.s.handle(request('studio_status'))
        self.assertEqual(json.loads(result['content'][0]['text'])['roots'], [])
        self.assertGreater(self.s.remaining(), 7190)
        self.s.bridge.view = ('old token',)
        self.s.deadline = time.monotonic() - 1
        self.assertTrue(self.s.handle(request('studio_status'))['isError'])
        self.assertIsNone(self.s.bridge.view)
        self.s.grant([])
        self.s.wall_deadline = time.time() - 1
        self.assertFalse(self.s.is_set())

    def test_paused_result_is_discarded(self):
        self.s.grant([])
        def late(*args):
            self.s.pause()
            self.s.bridge.view = 'expired'
            return ['private preview']
        self.s.bridge.dispatch = late
        reply = self.s.handle(request('editor_view', app='Jianying'))
        self.assertTrue(reply['isError'])
        self.assertNotIn('private preview', str(reply))
        self.assertIsNone(self.s.bridge.view)

    def test_disconnect_does_not_restore_permission(self):
        self.s.grant([])
        ticket = self.s.serial
        self.child.poll.return_value = 1
        self.assertFalse(self.s.is_set())
        self.s._offline(self.child, 'disconnected')
        self.assertFalse(self.s.connected.is_set())
        with self.assertRaises(RuntimeError):
            self.s.grant([])
        self.child.poll.return_value = None
        self.s.child = self.child
        self.s._online(self.child)
        self.assertFalse(self.s.is_set())
        with self.assertRaises(RuntimeError):
            self.s.grant([], serial=ticket)

    def test_session_separation_and_request_filter(self):
        second = host.Session()
        self.addCleanup(second.close)
        self.s.grant([])
        self.assertIsNot(self.s.bridge, second.bridge)
        self.assertFalse(second.is_set())
        for req in [request('shell'), request('studio_status', command='x'),
                    request('editor_open', app='PowerShell'),
                    request('editor_key', view='unknown', key='save'),
                    {'args': {}}, request('media_info', path='C:/Windows/anything.mp4')]:
            self.assertTrue(self.s.handle(req)['isError'])
        self.s.bridge.windows.assert_not_called()
        self.s.bridge.ImageGrab.grab.assert_not_called()

    def test_time_and_scope(self):
        for minutes in (0, -1, 14, 180, True):
            with self.assertRaises(ValueError): self.s.grant([],minutes=minutes)
        for mode in (-1, 3, False):
            with self.assertRaises(ValueError): self.s.grant([],mode=mode)
        for minutes in (15,30,60,120):
            self.s.grant([],minutes=minutes,mode=1)
            self.assertAlmostEqual(self.s.remaining(),minutes*60,delta=2)
            self.s.pause()

    def test_media_only_denies_editor_requests(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp).resolve()
            self.s.bases=(folder,)
            with self.assertRaises(ValueError): self.s.grant([],mode=0)
            self.s.grant([folder],mode=0,minutes=15)
            self.assertEqual(self.s.bridge.apps,{})
            self.assertNotIn('isError',self.s.handle(request('media_list',path=str(folder))))
            with patch.object(self.s.bridge,'dispatch') as dispatch:
                for name in host.NAMES-host.MEDIA:
                    self.assertTrue(self.s.handle(request(name,app='Jianying'))['isError'])
                dispatch.assert_not_called()

    def test_jianying_scope(self):
        self.s.grant([],mode=1)
        self.assertEqual(set(self.s.bridge.apps),{'Jianying'})
        with patch.object(self.s.bridge,'dispatch',return_value=[]) as dispatch:
            for app in ('Premiere','Photoshop'):
                for tool in ('editor_open','editor_view'):
                    self.assertTrue(self.s.handle(request(tool,app=app))['isError'])
                self.s.bridge.view=('old',1,app)
                self.assertTrue(self.s.handle(request('editor_mouse',view='old'))['isError'])
            dispatch.assert_not_called()
            self.assertNotIn('isError',self.s.handle(request('editor_view',app='Jianying')))
            dispatch.assert_called_once()
        self.s.pause()
        self.assertFalse(self.s.bridge.apps)
        self.s.grant([],mode=2)
        self.assertEqual(set(self.s.bridge.apps),{'Jianying','Photoshop','Premiere'})

    def test_live_state_and_pause(self):
        link=host.Signals(host.IPC+uuid.uuid4().hex)
        self.addCleanup(link.close)
        self.s.grant([],mode=1,minutes=30)
        self.assertFalse(link.sync(self.s))
        stamp,mode,seconds,count,version=struct.unpack('<qiiii',link.status[:24])
        self.assertEqual((mode,count,version),(2,0,2))
        self.assertTrue(1798<seconds<=1800)
        host.win32event.SetEvent(link.halt)
        link.sync(self.s)
        self.assertFalse(self.s.is_set())
        self.assertEqual(struct.unpack('<qiiii',link.status[:24])[1:4],(0,0,0))
        host.win32event.SetEvent(link.show)
        self.assertTrue(link.sync(self.s))
        self.assertFalse(self.s.is_set())

    def test_root_restrictions(self):
        for path in [r'H:\\', 'C:/', 'C:/Windows', 'D:/', '//server/share/videos',
                     'H:/foo/../', 'D:/tasks', 'E:/', 'relative']:
            with self.assertRaises(ValueError):
                self.s.grant([path])
        self.assertFalse(self.s.bridge.roots)

    def test_synthetic_media_and_scope(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            selected = base / 'chosen'
            selected.mkdir()
            clip = selected / 'sample.png'
            self.s.bridge.Image.new('RGB', (24, 16), (10, 90, 115)).save(clip)
            (selected / 'hidden.txt').touch()
            self.s.bases = (base,)
            with patch.object(host, 'DEFAULT', selected):
                self.s.grant()
            self.assertEqual(self.s.bridge.roots, [selected])
            listed = self.s.handle(request('media_list', path=str(selected)))
            self.assertEqual(json.loads(listed['content'][0]['text'])['items'], ['sample.png'])
            self.assertTrue(self.s.handle(request('media_list', path=str(base)))['isError'])
            self.assertTrue(self.s.handle(request('media_info', path=str(selected / 'hidden.txt')))['isError'])
            ffprobe = self.s.bridge.binpath / 'ffprobe.exe'
            if ffprobe.is_file():
                info = self.s.handle(request('media_info', path=str(clip)))
                self.assertNotIn('isError', info)
                self.assertEqual(json.loads(info['content'][0]['text'])['streams'][0]['width'], 24)
            self.s.pause()
            self.assertFalse(self.s.bridge.roots)
            self.assertTrue(self.s.handle(request('media_info', path=str(clip)))['isError'])

    def test_identity_and_local_pipe(self):
        desk, net = 'd' * 64, 'a' * 64
        owned = [{'Type': 'volume', 'Destination': '/config', 'Name': 'ccdstudio_home', 'RW': True}]
        ports = {'3000/tcp': [{'HostIp': '127.0.0.1', 'HostPort': '3003'}]}
        raw = (f'{desk}|/ccdstudio-desktop-1|ccdstudio|desktop|running|container:{net}|{{}}|3003|{json.dumps(owned)}\n'
               f'{net}|/ccdstudio-net-1|ccdstudio|net|running|ccdstudio_default|{json.dumps(ports)}|3003|[]\n')
        with patch.object(host.sp, 'run') as run:
            run.return_value.returncode = 0
            run.return_value.stdout = raw.encode()
            self.assertEqual(host._identity(), (desk, net))
            self.assertIn(host.PIPE, run.call_args.args[0])
            self.assertIn(host.DESK, run.call_args.args[0])
            for token, new in [('ccdstudio_home', 'desktop_config'), ('127.0.0.1', '0.0.0.0'),
                               ('|3003|', '|3000|'), ('|running|', '|exited|'),
                               ('ccdstudio-desktop-1', 'ccdclassic-desktop-1')]:
                run.return_value.stdout = raw.replace(token, new).encode()
                with self.assertRaises(RuntimeError):
                    host._identity()

    def test_simulated_broker_disconnect(self):
        self.s._offline(self.child, 'offline')
        self.child.reset_mock()
        stream = self.child.stdout = Mock()
        stream.readline.side_effect = [b'READY\n', b'{"name":"studio_status","args":{}}\n', b'']
        self.child.stdin = io.BytesIO()
        self.child.stdin.close = Mock()
        with patch.object(host, '_identity', return_value=('a' * 64, 'b' * 64)), \
                patch.object(host.sp, 'Popen', return_value=self.child) as popen, \
                patch.object(host, '_monitor'), patch.object(self.s.stop, 'wait', side_effect=lambda _: self.s.stop.set()):
            host.worker(self.s)
            args = popen.call_args.args[0]
            self.assertIn(host.PIPE, args)
            self.assertIn(host.CLIENT, args)
            self.assertIn('a' * 64, args)
            self.assertNotIn('ccdclassic-desktop-1', args)
            self.assertIn('-i', args)
            self.assertTrue(json.loads(self.child.stdin.getvalue())['isError'])
            self.assertFalse(self.s.connected.is_set())
            self.assertFalse(self.s.is_set())


if __name__ == '__main__':
    unittest.main(verbosity=2)
