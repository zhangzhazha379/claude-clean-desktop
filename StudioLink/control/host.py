"""Manual, per-session host controls for the local Studio 3000 desktop."""
import ctypes
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import subprocess as sp
import sys
import threading
import time
import mmap
import struct
import win32event

SOURCE = Path(__file__).resolve().parents[2] / 'StudioLink'
DEFAULT = Path.home() / 'Documents' / 'ClaudeStudio'
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'ClaudeManager/backend'))
from windows_apps import DOCKER
PIPE = 'npipe:////./pipe/dockerDesktopLinuxEngine'
DESK, NET = 'ccdclassic-desktop-1', 'ccdclassic-net-1'
CLIENT = '/config/.local/share/windows-studio/studio_mcp.py'
MUTEX = r'Local\CCDStudio3000ManualSession'
TITLE = 'Claude 本机控制 · Studio 3000'
DURATION = 7200
MODES = ('仅查看素材', '剪映和素材', '全部编辑器')
MINUTES = (15, 30, 60, 120)
MEDIA = {'studio_status', 'media_list', 'media_info', 'media_frame'}
ACTIVITY = dict(studio_status='查询授权范围', media_list='查看素材列表', media_info='读取素材参数',
                media_frame='提取预览帧',editor_open='打开编辑器',editor_view='查看编辑器画面',
                editor_mouse='操作鼠标',editor_key='使用快捷键',jianying_import='向剪映导入素材')
IPC = r'Local\CCDStudio3000.v2.'
TICK = ctypes.windll.kernel32.GetTickCount64
TICK.restype = ctypes.c_ulonglong
NAMES = frozenset(('studio_status', 'media_list', 'media_info', 'media_frame',
                   'editor_open', 'editor_view', 'editor_mouse', 'editor_key', 'jianying_import'))


def _load_dispatcher():
    # Import the original allowlisted dispatcher into a private namespace. Its
    # old GUI, broker, session and command-line handling are never invoked.
    spec = importlib.util.spec_from_file_location('_studio_dispatch_3000', SOURCE / 'host.py')
    bridge = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(SOURCE))
    try:
        spec.loader.exec_module(bridge)
    finally:
        sys.path.pop(0)
    bridge.tools = [t for t in bridge.tools if t['name'] in NAMES]
    return bridge


def _directory(value, bases):
    p = Path(value)
    if (not p.is_absolute() or p.parent == p or p.drive.upper() != DEFAULT.drive.upper()
            or ':' in str(p)[2:] or not any(p.is_relative_to(base) for base in bases)
            or any(s.startswith(('.', '$')) or s.endswith((' ', '.'))
                   or s.lower() == 'system volume information' for s in p.parts)):
        raise ValueError('请选择原有许可范围内的素材子目录，不能授权整盘。')
    try:
        if any(q.is_symlink() or q.is_junction() for q in (p, *p.parents)):
            raise ValueError('不能授权符号链接或目录联接。')
        resolved = p.resolve(strict=True)
        if (resolved != p or not resolved.is_dir() or resolved.parent == resolved
                or not any(resolved.is_relative_to(base) for base in bases)):
            raise ValueError('目录不在许可范围内。')
        return resolved
    except OSError:
        raise ValueError('目录不可用，请检查硬盘连接或重新选择素材目录。') from None


class Session:
    """Only the verified worker can mark a connection ready. Reconnects pause."""
    def __init__(self):
        self.bridge = _load_dispatcher()
        self.apps = dict(self.bridge.apps)
        self.bridge.apps = {}
        self.mode = -1
        self.bases = tuple(self.bridge.roots)
        self.bridge.roots = []
        self.bridge.enabled = self
        self.lock = threading.RLock()
        self.connected = threading.Event()
        self.stop = threading.Event()
        self.child = None
        self.serial = 0
        self.deadline = self.wall_deadline = 0
        self.message = '正在等待 Studio 3000 桌面'
        self.activity = ''

    def _pause_locked(self):
        self.deadline = self.wall_deadline = 0
        self.mode = -1
        self.bridge.apps = {}
        self.bridge.roots = []
        self.bridge.view = None
        self.serial += 1

    def pause(self):
        with self.lock:
            self._pause_locked()
            self.activity = '已暂停，重新开启需手动确认。'

    def _offline(self, child, message):
        with self.lock:
            if self.child is not child:
                return
            self.connected.clear()
            self._pause_locked()
            self.message = message
            self.child = None
            self.activity = ''
        if child is not None and child.poll() is None:
            try:
                child.terminate()  # Only this local Docker exec client.
            except OSError:
                pass

    def close(self):
        self.stop.set()
        self._offline(self.child, '连接已关闭')

    def _online(self, child):
        with self.lock:
            if self.stop.is_set() or child is not self.child or child.poll() is not None:
                raise RuntimeError('连接已失效。')
            self._pause_locked()
            self.message = '已连接 Studio 3000'
            self.connected.set()

    def _live(self):
        return (not self.stop.is_set() and self.connected.is_set()
                and self.child is not None and self.child.poll() is None)

    def grant(self, directories=None, *, serial=None, mode=2, minutes=120):
        if type(mode) is not int or not 0 <= mode < len(MODES) or type(minutes) is not int or minutes not in MINUTES:
            raise ValueError('请选择有效的授权范围和时长。')
        if directories is None:
            directories = [DEFAULT]
        roots = list(dict.fromkeys(_directory(p, self.bases) for p in directories))
        if mode == 0 and not roots:
            raise ValueError('请先添加一个素材目录。')
        with self.lock:
            if not self._live() or (serial is not None and self.serial != serial):
                raise RuntimeError('桌面连接已变化，请等连接成功后重新授权。')
            if self.is_set():
                raise RuntimeError('请先暂停控制。')
            self._pause_locked()
            self.mode = mode
            self.bridge.apps = {k:v for k,v in self.apps.items() if mode==2 or (mode==1 and k=='Jianying')}
            self.bridge.roots = roots
            self.deadline = time.monotonic() + minutes*60
            self.wall_deadline = time.time() + minutes*60
            self.activity = '仅本次授权有效，断开后自动暂停。'

    def remaining(self):
        with self.lock:
            if not self.deadline:
                return 0
            left = min(self.deadline - time.monotonic(), self.wall_deadline - time.time())
            if left <= 0 or not self._live():
                self._pause_locked()
                self.activity = '已到期或连接中断，请重新授权。'
                return 0
            return left

    def is_set(self):
        # Original dispatcher rechecks this gate during foreground operations.
        return self.remaining() > 0

    def handle(self, request):
        try:
            with self.lock:
                if not self.is_set():
                    raise ValueError('Windows session paused')
                ticket = self.serial
            if (not isinstance(request, dict) or set(request) != {'name', 'args'}
                    or not isinstance(request['name'], str) or request['name'] not in NAMES
                    or not isinstance(request['args'], dict)):
                raise ValueError('Unsupported request')
            name = request['name']
            args = request['args']
            with self.lock:
                if ticket != self.serial or not self.is_set():
                    raise ValueError('Windows session paused')
                if name not in MEDIA:
                    if self.mode == 0:
                        raise ValueError('Media-only session. Editor control not granted.')
                    if self.mode == 1:
                        if name in ('editor_open','editor_view') and args.get('app')!='Jianying':
                            raise ValueError('Only Jianying is authorized.')
                        if name in ('editor_mouse','editor_key','jianying_import') and (
                                not self.bridge.view or self.bridge.view[2]!='Jianying'):
                            raise ValueError('Request a fresh Jianying view first.')
            self.activity = '最近请求   ' + time.strftime('%H:%M:%S') + '   ' + ACTIVITY[name]
            result = self.bridge.dispatch(name, request['args'])
            if name=='studio_status':
                status=json.loads(result[0]['text'])
                status['mode']=('read-only media, no editor access','read-only media, foreground Jianying only',
                                'read-only media, foreground Jianying, Photoshop and Premiere')[self.mode]
                result=[self.bridge.text(status)]
            with self.lock:
                if ticket != self.serial or not self.is_set():
                    self.bridge.view = None
                    raise ValueError('Windows session paused')
                return {'content': result}
        except Exception as exc:
            error = str(exc) if type(exc) is ValueError else 'Tool unavailable or access denied'
            return {'isError': True, 'content': [self.bridge.text(error[:150])]}


def _options():
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(('DOCKER_', 'COMPOSE_'))}
    return dict(env=env, stderr=sp.DEVNULL, creationflags=sp.CREATE_NO_WINDOW)


def _identity():
    fmt = ('{{.Id}}|{{.Name}}|{{index .Config.Labels "com.docker.compose.project"}}|'
           '{{index .Config.Labels "com.docker.compose.service"}}|{{.State.Status}}|'
           '{{.HostConfig.NetworkMode}}|{{json .HostConfig.PortBindings}}|'
           '{{index .Config.Labels "local.claude.studio"}}|{{json .Mounts}}')
    r = sp.run([DOCKER, '--host', PIPE, 'container', 'inspect', '--format', fmt, DESK, NET],
               **_options(), stdout=sp.PIPE, stdin=sp.DEVNULL, timeout=6)
    if r.returncode:
        raise RuntimeError('请先打开 Studio 3000 桌面')
    desk, net = [line.split('|') for line in r.stdout.decode().splitlines()]
    for row, name, role in ((desk, DESK, 'desktop'), (net, NET, 'net')):
        if (len(row) != 9 or not re.fullmatch('[0-9a-f]{64}', row[0]) or row[7] != '3000'
                or row[1:4] != ['/' + name, 'ccdclassic', role]):
            raise RuntimeError('容器归属不匹配，已拒绝连接')
        if row[4] != 'running':
            raise RuntimeError('Studio 3000 已停止或仍在启动')
    owned = [m for m in json.loads(desk[8]) if m['Destination'] == '/config'
             or m['Destination'].startswith('/config/')]
    if (desk[5] not in {'container:' + net[0], 'container:' + NET}
            or len(owned) != 1 or owned[0]['Destination'] != '/config'
            or owned[0]['Type'] != 'volume' or owned[0]['Name'] != 'ccdclassic_home'
            or owned[0].get('RW') is not True or json.loads(desk[6])
            or json.loads(net[6]) != {'3000/tcp': [{'HostIp': '127.0.0.1', 'HostPort': '3000'}]}):
        raise RuntimeError('Studio 3000 的挂载或网络配置不符，已暂停')
    return desk[0], net[0]


def _monitor(s, child, identity):
    while not s.stop.wait(6):
        if child is not s.child or child.poll() is not None:
            return
        try:
            if _identity() == identity:
                continue
        except Exception:
            pass
        s._offline(child, '桌面连接中断，控制已暂停')
        return


def worker(s):
    while not s.stop.is_set():
        child = None
        message = '连接中断，等待 Studio 3000'
        try:
            identity = _identity()
            with s.lock:
                if s.stop.is_set():
                    break
                # Pin the process to the inspected ID of ccdclassic-desktop-1.
                child = sp.Popen([DOCKER, '--host', PIPE, 'exec', '-i', '-u', 'abc', identity[0],
                                  '/usr/bin/python3', '-I', '-B', '-u', CLIENT, '--broker'],
                                 **_options(), stdin=sp.PIPE, stdout=sp.PIPE)
                s.child = child
            timer = threading.Timer(15, s._offline, (child, '桌面控制服务响应超时'))
            timer.daemon = True
            timer.start()
            try:
                if child.stdout.readline(50).strip() != b'READY' or _identity() != identity:
                    raise RuntimeError('等待 Studio 3000 的控制服务就绪')
                s._online(child)
            finally:
                timer.cancel()
            threading.Thread(target=_monitor, args=(s, child, identity), daemon=True).start()
            while not s.stop.is_set() and s.child is child:
                raw = child.stdout.readline(32000)
                if not raw or not raw.endswith(b'\n'):
                    break
                result = s.handle(json.loads(raw))
                if child is not s.child or s.stop.is_set():
                    break
                child.stdin.write(s.bridge.line(result))
                child.stdin.flush()
        except RuntimeError as exc:
            message = str(exc)[:80]
        except Exception:
            message = '无法核实 3000 连接，控制已暂停'
        finally:
            s._offline(child, message)
            if child is not None:
                for stream in (child.stdin, child.stdout):
                    try:
                        stream.close()
                    except OSError:
                        pass
                try:
                    child.wait(timeout=2)
                except sp.TimeoutExpired:
                    pass
        s.stop.wait(5)


class Signals:
    """Both events are one-way. Neither event can enable access."""
    def __init__(self, prefix=IPC):
        self.show=win32event.CreateEvent(None,False,False,prefix+'Show')
        self.halt=win32event.CreateEvent(None,False,False,prefix+'Pause')
        self.status=mmap.mmap(-1,32,tagname=prefix+'Status')

    def sync(self,session):
        if win32event.WaitForSingleObject(self.halt,0)==0:
            session.pause()
        with session.lock:
            left=math.ceil(session.remaining())
            mode=session.mode+1 if left else (0 if session.connected.is_set() else -1)
            count=len(session.bridge.roots) if left else 0
            self.status[:24]=struct.pack('<qiiii',TICK(),mode,left,count,2)
        return win32event.WaitForSingleObject(self.show,0)==0

    def close(self):
        self.status.close()
        self.halt.Close()
        self.show.Close()


def gui():
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.CreateMutexW.restype=ctypes.c_void_p
    mutex=kernel.CreateMutexW(None, False, MUTEX)
    if not mutex or ctypes.get_last_error()==183:
        for _ in range(15):
            try:
                event=win32event.OpenEvent(2,False,IPC+'Show')
                win32event.SetEvent(event)
                event.Close()
                return
            except Exception:
                time.sleep(.08)
        ctypes.windll.user32.MessageBoxW(None,'现有面板正在运行，请从任务栏打开。',TITLE,64)
        return
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    import panel
    session=Session()
    signals=Signals()
    try:
        threading.Thread(target=worker,args=(session,),daemon=True).start()
        panel.run(session,signals,TITLE,DEFAULT,MODES,MINUTES,_directory)
    finally:
        session.close()
        signals.close()
        kernel.CloseHandle(ctypes.c_void_p(mutex))


if __name__ == '__main__':
    gui()
