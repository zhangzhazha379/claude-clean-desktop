"""Create local, independent desktops. Only the read-only Lab gateway is shared.

Creating a template never starts Docker or allocates containers.  The five data
volumes are created by Compose on first use, or by an explicit restore.
"""
import ctypes
import http.client
import json
import os
from pathlib import Path
import socket
import subprocess as sp
import time


MANAGER = Path(__file__).resolve().parents[1]
DESKTOPS = MANAGER / 'data' / 'desktops'
LAB = MANAGER.parent / 'GoldCage-Lab'
DOCKER_DIR = Path(r'C:\Program Files\Docker\Docker')
CLI = DOCKER_DIR / 'resources/bin/docker.exe'
EDGE = Path(r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe')
ENDPOINT = 'npipe:////./pipe/dockerDesktopLinuxEngine'
VOLUMES = {'home': '/config', 'skills': '/skills', 'desktop': '/workspace/Desktop',
           'downloads': '/workspace/Downloads', 'code': '/workspace/code'}
GATEWAY = 'ghcr.io/sagernet/sing-box:latest'
DIRECT = GATEWAY
DESKTOP = 'ccd-desktop:la'
OWNER = 'io.claudemanager.port'
LAUNCHER = '''"""Managed desktop. No passwords or network settings are stored here."""
from pathlib import Path
import sys

if __name__ == "__main__":
    folder = Path(__file__).resolve().parent
    sys.path.insert(0, str(folder.parents[2] / "backend"))
    import provision
    provision.run_launcher(folder)
'''


def get_item(port: int) -> dict:
    if type(port) is not int or not 3100 <= port <= 3999:
        raise RuntimeError('新桌面端口必须是 3100 到 3999 之间的整数。')
    folder = DESKTOPS / str(port)
    return dict(id=str(port), project=f'ccddesk{port}', port=port, folder=str(folder),
                launcher=str(folder / 'open_claude.py'), kind='custom')


def _docker(*args, timeout=12, error='无法检查本机 Docker，请先启动 Docker Desktop 并等待 Linux 引擎就绪。'):
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(('DOCKER_', 'COMPOSE_'))}
    env['COMPOSE_DISABLE_ENV_FILE'] = '1'
    try:
        result = sp.run([CLI, '--host', ENDPOINT, *args], env=env,
                        stdin=sp.DEVNULL, capture_output=True, encoding='utf-8', errors='replace',
                        creationflags=sp.CREATE_NO_WINDOW, timeout=timeout)
    except (OSError, sp.TimeoutExpired) as exc:
        raise RuntimeError(error) from exc
    if result.returncode:
        # Do not expose raw Docker errors or mounted configuration to the GUI.
        raise RuntimeError(error)
    return result.stdout


def _inventory():
    """Include port reservations on stopped containers, unlike docker ps .Ports."""
    rows = []
    for kind, sub, label in [('container', ['ps', '-a'], 'service'),
                              ('volume', ['volume', 'ls'], 'volume'),
                              ('network', ['network', 'ls'], 'network')]:
        name = 'Names' if kind == 'container' else 'Name'
        fmt = ('{{.' + name + '}}|{{.Label "com.docker.compose.project"}}|'
               '{{.Label "com.docker.compose.' + label + '"}}|{{.Label "' + OWNER + '"}}')
        for line in _docker(*sub, '--format', fmt).splitlines():
            cols = line.split('|')
            if len(cols) != 4:
                raise RuntimeError('无法核实本机 Docker 资源的归属。')
            rows.append((kind, *cols))
    bindings = []
    containers = [r[1] for r in rows if r[0] == 'container']
    for n in range(0, len(containers), 50):
        fmt = '{{.Name}}|{{json .HostConfig.PortBindings}}|{{range .Mounts}}{{.Name}};{{end}}'
        for line in _docker('container', 'inspect', '--format', fmt, *containers[n:n+50]).splitlines():
            try:
                name, ports, mounts = line.split('|')
                bindings.append((name.lstrip('/'), json.loads(ports) or {},
                                 set(mounts.split(';')) - {'', '<no value>'}))
            except (TypeError, ValueError, AttributeError) as exc:
                raise RuntimeError('读取本机容器端口失败，请刷新后重试。') from exc
    return rows, bindings


def _check(item, inventory, *, existing=False):
    project, port = item['project'], item['id']
    volumes = {project + '_' + key for key in VOLUMES}
    found = set()
    own = set()
    for kind, name, owner, role, mark in inventory[0]:
        if owner != project and name != project and not name.startswith((project + '-', project + '_')):
            continue
        if existing and owner == project:
            if kind == 'volume' and role in VOLUMES and name == project + '_' + role:
                found.add(name)
                continue
            if mark == port:
                if kind == 'network' and name == project + '_default' and role == 'default':
                    continue
                if kind == 'container' and role in ('desktop', 'net') and name == f'{project}-{role}-1':
                    own.add(name)
                    continue
        raise RuntimeError(f'桌面 {port} 与现有 Docker 资源冲突，未修改已有数据。')
    if existing and (found or own or (Path(item['folder']) / 'INITIALIZED').exists()) and found != volumes:
        raise RuntimeError(f'桌面 {port} 的数据卷不完整，请先检查备份。')
    assigned = False
    for name, bindings, mounts in inventory[1]:
        if mounts & volumes and name not in own:
            raise RuntimeError(f'桌面 {port} 的数据卷正在被其他容器使用。')
        if name in own:
            if name == project + '-net-1':
                if mounts or bindings != {'3000/tcp': [{'HostIp': '127.0.0.1', 'HostPort': port}]}:
                    raise RuntimeError(f'桌面 {port} 的网关端口或挂载发生变化，已阻止启动。')
                assigned = True
            elif mounts != volumes or bindings:
                raise RuntimeError(f'桌面 {port} 的数据卷或端口不符合原配置，已阻止启动。')
        elif any(p.get('HostPort') == port for pairs in bindings.values() for p in pairs or []):
            raise RuntimeError(f'端口 {port} 已由其他容器占用。')
    if not assigned:
        try:
            with socket.socket() as probe:
                probe.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                probe.bind(('127.0.0.1', int(port)))
        except OSError as exc:
            raise RuntimeError(f'本机端口 {port} 不可用，请改用其他端口。') from exc


def available_port() -> int:
    inventory = _inventory()
    for port in range(3100, 4000):
        item = get_item(port)
        if os.path.lexists(item['folder']):
            continue
        try:
            _check(item, inventory)
        except RuntimeError:
            continue
        return port
    raise RuntimeError('没有可用的新桌面端口，请检查 3100 至 3999 端口的占用情况。')


def gateway_file(key):
    key = str(key)
    if int(key) >= 3100:
        key = '3001'
    return LAB / 'private' / ('network.json' if key == '3001' else key + '.json')


def route(key):
    if uses_tunnel(key):
        return 'WireGuard · 专用转发'
    return '独立网关 · 代理' if gateway_file(key).is_file() else 'Docker 默认网络'


def uses_tunnel(key):
    path=gateway_file(key)
    if str(key) not in ('3002','3003') or not path.is_file():
        return False
    try:
        return json.loads(path.read_text('utf-8-sig'))['outbounds'][0]['type']=='http'
    except (KeyError,ValueError,IndexError,TypeError,OSError):
        raise RuntimeError('专用网关配置无法读取，请检查 private 目录。') from None


def _config(item):
    # JSON is a subset of YAML. Keep bind sources read-only and never create a
    # missing path on the host. The desktop never mounts the gateway credentials.
    def bind(source, target):
        return dict(type='bind', source=(LAB / source).as_posix(), target=target,
                    read_only=True, bind={'create_host_path': False})

    ports = ['127.0.0.1:' + item['id'] + ':3000']
    labels = {OWNER: item['id']}
    if item['id'] in ('3003','3000'):
        labels['local.claude.studio'] = item['id']
    config = gateway_file(item['id'])
    if not config.is_file() and (config.parent / (config.name + '.required')).exists():
        raise RuntimeError('缺少已指定的代理配置，已阻止启动。')
    resolv = bind('resolv.conf', '/etc/resolv.conf')
    net = dict(image=GATEWAY, hostname=item['project'], cap_add=['NET_ADMIN'],
               devices=['/dev/net/tun:/dev/net/tun'], ports=ports, restart='no', labels=labels,
               volumes=[bind(config, '/etc/sing-box/config.json'), resolv],
               command=['run', '-c', '/etc/sing-box/config.json'])
    if not config.is_file():
        net = dict(image=DIRECT, ports=ports, restart='no', labels=labels,
                   entrypoint=['/usr/bin/tail'], command=['-f', '/dev/null'])
    env = dict(PUID='1000', PGID='1000', TZ='America/Los_Angeles', LANG='en_US.UTF-8',
               LC_ALL='en_US.UTF-8', LANGUAGE='en_US:en', SELKIES_USE_CSS_SCALING='false',
               SELKIES_SCALING_DPI='96', GDK_SCALE='1', QT_SCALE_FACTOR='1',
               SELKIES_USE_BROWSER_CURSORS='true', SELKIES_ENCODER='h264enc,jpeg',
               SELKIES_VIDEO_CRF='20,5-50', SELKIES_VIDEO_PAINTOVER_CRF='12,5-50',
               SELKIES_VIDEO_FULLCOLOR='true', SELKIES_JPEG_QUALITY='92,1-100',
               SELKIES_PAINT_OVER_JPEG_QUALITY='100,1-100', SELKIES_CPU_ENCODE_THREADING='true',
               SELKIES_FRAMERATE='60,8-120', SELKIES_MAC_CMD_AS_CTRL='true',
               TITLE='GoldCage ' + item['id'])
    region = {'3000':'tw', '3001':'ny'}.get(item['id'], 'la')
    if region == 'tw':
        env.update(TZ='Asia/Taipei', LANG='zh_TW.UTF-8', LC_ALL='zh_TW.UTF-8', LANGUAGE='zh_TW:zh:en')
    elif region == 'ny':
        env['TZ'] = 'America/New_York'
    desktop = dict(image='ccd-desktop:' + region, network_mode='service:net', depends_on=['net'],
                   labels=labels, environment=env, shm_size='2gb', mem_limit='4g', restart='no',
                   cap_drop=['NET_RAW'], volumes=([resolv] if config.is_file() else []) +
                   [k + ':' + v for k, v in VOLUMES.items()])
    return dict(name=item['project'], services=dict(net=net, desktop=desktop),
                networks={'default': {'labels': labels}}, volumes={k: {} for k in VOLUMES})


def _dependencies(item):
    images = [service['image'] for service in _config(item)['services'].values()]
    _docker('image','inspect','--format','{{.Id}}',*images,
            error='缺少必需的镜像，请重新运行 Install.cmd。')


def _compose(item, *args, **kwargs):
    return _docker('compose', '-p', item['project'], '-f', str(Path(item['folder']) / 'compose.yaml'),
                   *args, **kwargs)


def create(port: int) -> dict:
    item = get_item(port)
    folder = Path(item['folder'])
    if os.path.lexists(folder):
        raise RuntimeError(f'桌面 {port} 的目录已存在，请使用其他端口。')
    _check(item, _inventory())
    _dependencies(item)
    written = []
    try:
        folder.mkdir(parents=True, exist_ok=False)
        try:
            for name, data in [('compose.yaml', json.dumps(_config(item), indent=2)),
                               ('open_claude.py', LAUNCHER)]:
                path = folder / name
                with path.open('x', encoding='utf-8', newline='\n') as stream:
                    written.append(path)
                    stream.write(data)
            _compose(item, 'config', '--quiet', error='新桌面模板未通过 Compose 检查，未启动容器。')
        except Exception:
            for path in written:
                path.unlink(missing_ok=True)
            folder.rmdir()
            raise
    except OSError as exc:
        raise RuntimeError(f'无法创建桌面 {port}，请检查目录和可用空间。') from exc
    return item


def _page_ready(port):
    conn = http.client.HTTPConnection('127.0.0.1', port, timeout=2)
    try:
        conn.request('GET', '/')
        return conn.getresponse().status == 200
    except (OSError, http.client.HTTPException):
        return False
    finally:
        conn.close()


def _wait(test, seconds, message):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            if test():
                return
        except RuntimeError:
            pass
        time.sleep(1.5)
    raise RuntimeError(message)


def _start(item):
    port, folder = item['port'], Path(item['folder'])
    if uses_tunnel(port):
        import sys
        sys.path.insert(0, str(MANAGER.parent/'CrownLA'))
        import claude_window
        claude_window.interface()
        claude_window.verify(18650+port-3000,False)
    if (folder / 'RESTORING').exists():
        raise RuntimeError('此桌面尚未完成恢复，已阻止启动。')
    if json.loads((folder / 'compose.yaml').read_text('utf-8')) != _config(item):
        raise RuntimeError('模板与预期配置不一致，未启动桌面。请检查目录或模板。')
    engine = lambda: _docker('version', '--format', '{{.Server.Version}}', timeout=6).strip()
    try:
        engine()
    except RuntimeError:
        sp.Popen([DOCKER_DIR / 'Docker Desktop.exe', '--minimized'], creationflags=sp.CREATE_NO_WINDOW)
        _wait(engine, 150, 'Docker Desktop 未就绪，请检查 Docker Desktop 和 WSL。')
    _check(item, _inventory(), existing=(folder / 'INITIALIZED').is_file() or item['kind']=='custom')
    _dependencies(item)
    _compose(item, 'up', '-d', '--no-recreate', '--pull', 'never', timeout=120,
             error=f'启动失败，请检查端口 {port}、Docker 和网关文件。')
    (folder / 'INITIALIZED').touch()
    _wait(lambda: _page_ready(port), 100, '桌面页面仍未就绪，请检查 Docker Desktop。')
    if uses_tunnel(port):
        import diagnostics
        results=[diagnostics.probe(t,item) for t in diagnostics.TARGETS]
        if not any(results) or any(r and r[0]!=claude_window.VPS for r in results):
            raise RuntimeError('桌面未通过 WireGuard 出口核验，未打开 Claude。')
    desktop = item['project'] + '-desktop-1'
    _wait(lambda: _docker('exec', '-u', 'abc', desktop, 'pgrep', '-x', 'xfce4-panel').strip(),
          65, '桌面仍在启动，请稍后重试。')
    app = """
import os, pathlib, subprocess as sp
pid = sp.check_output(['pgrep', '-o', '-x', 'xfce4-panel'], text=True).strip()
env = dict(kv.split('=', 1) for kv in pathlib.Path('/proc', pid, 'environ').read_bytes().decode().split(chr(0)) if '=' in kv)
visible = sp.run(['xdotool', 'search', '--onlyvisible', '--class', '^(com[.]anthropic[.])?claude(-desktop)?$'],
                 env=env, capture_output=True, text=True).stdout.splitlines()
if visible:
    sp.run(['xdotool', 'windowactivate', visible[-1]], env=env)
else:
    os.execve('/usr/bin/gio', ['gio', 'launch', '/config/Desktop/com.anthropic.Claude.desktop'], env)
"""
    if port in (3000, 3003):
        import sys
        sys.path.insert(0, str(folder))
        import install_mcp
        install_mcp.install()
    profile = Path(os.environ['LOCALAPPDATA']) / 'Claude-Clean' / str(port)
    sp.Popen([EDGE, f'--user-data-dir={profile}', '--no-first-run', '--disable-extensions', f'--app=http://127.0.0.1:{port}/', '--start-maximized'])
    _docker('exec', '-d', '-u', 'abc', '-w', '/config', desktop, 'python3', '-c', app,
            error='请在已打开的桌面内双击 Claude 图标。')


def run_launcher(folder: Path):
    try:
        item = get_item(int(folder.name))
        if Path(item['folder']) != folder:
            raise RuntimeError('桌面目录不匹配，无法确认归属。')
        _start(item)
    except Exception as exc:
        msg = str(exc) if isinstance(exc, RuntimeError) else '请检查模板文件、Docker Desktop 和 Edge。'
        ctypes.windll.user32.MessageBoxW(None, msg, 'Claude 隔离桌面 · ' + folder.name, 48)
