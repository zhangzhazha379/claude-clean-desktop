"""Read local desktop status and invoke the user's existing launchers.

No public network requests, WSL commands, compose actions or VPN changes during
status collection. Only explicit launch/stop may change a desktop's state.
"""
from concurrent.futures import ThreadPoolExecutor
import ctypes
from ctypes import wintypes
import http.client
import json
import os
from pathlib import Path
import re
import subprocess as sp
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
DOCKER_DIR = Path(r'C:\Program Files\Docker\Docker')
DOCKER = DOCKER_DIR / 'resources/bin/docker.exe'
ENGINE = 'npipe:////./pipe/dockerDesktopLinuxEngine'
POWERSHELL = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
HIDDEN = sp.CREATE_NO_WINDOW
BUILTINS = {
    '3000': ('legacy', 'ccdclassic', ROOT / 'StudioLink/open_claude.py'),
    '3001': ('lab', 'ccdlab', ROOT / 'GoldCage-Lab/open_claude.py'),
    '3002': ('crown', 'ccdcrown', ROOT / 'GoldCage-Crown/open_claude.py'),
    '3003': ('studio', 'ccdstudio', ROOT / 'GoldCage-Studio/open_claude.py'),
    'web': ('web', '', ROOT / 'CrownLA/claude_window.py'),
}



def docker_env():
    env = {key: val for key, val in os.environ.items()
           if not key.upper().startswith(('DOCKER_', 'COMPOSE_'))}
    env['DOCKER_HOST'] = ENGINE
    return env


def _docker(*args, timeout=7):
    try:
        return sp.run([DOCKER, *args], stdin=sp.DEVNULL, capture_output=True,
                      encoding='utf-8', errors='replace', env=docker_env(),
                      creationflags=HIDDEN, timeout=timeout)
    except (OSError, sp.TimeoutExpired):
        return None


def _identity(item):
    key = item['id']
    if key in BUILTINS:
        kind, project, script = BUILTINS[key]
    elif re.fullmatch(r'3[1-9][0-9]{2}', key):
        kind, project = 'custom', 'ccddesk' + key
        script = ROOT / 'ClaudeManager/data/desktops' / key / 'open_claude.py'
    else:
        raise RuntimeError('无法匹配本机桌面。')
    if (item['kind'] != kind or item['project'] != project or
            item['port'] != (0 if key == 'web' else int(key)) or
            Path(item['launcher']) != script or Path(item['folder']) != script.parent):
        raise RuntimeError('项目、端口或启动器路径不匹配，已取消操作。')
    return script


# Keep Edge arguments and other processes' paths out of application data.
# One query, restricted to this session. Only flags and relevant process/window
# identifiers cross the stdout boundary.
_HOST_SCRIPT = r"""
$ErrorActionPreference='Stop'
$listeners=[System.Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners()
foreach ($listen in $listeners) {
  if ($listen.Address.IPAddressToString -in '127.0.0.1','0.0.0.0') {'TCP|'+$listen.Port}
}
$sid=(Get-Process -Id $PID).SessionId
$profilePath=[regex]::Escape([IO.Path]::Combine($env:LOCALAPPDATA,'Claude-Clean-Web',$env:CCD_PROFILE))
$studioScript='^\s*(?:"[^"]+"|\S+)(?:\s+-(?:I|B))*\s+"?'+[regex]::Escape($env:GC_STUDIO_SCRIPT)+'"?(?:\s|$)'
$query="SELECT CommandLine,ProcessId,Name,ExecutablePath FROM Win32_Process WHERE SessionId=$sid AND (Name='msedge.exe' OR Name='pythonw.exe' OR Name='python.exe')"
foreach ($proc in (Get-CimInstance -Query $query)) {
  $cmd=$proc.CommandLine
  if (-not $cmd) {continue}
  if ($proc.Name -eq 'msedge.exe' -and $cmd -notmatch '--type=' -and
      $cmd -match ('--user-data-dir="?'+$profilePath+'(?:"|\s|$)')) {
    $port=0
    if ($cmd -match '--proxy-server=http://127[.]0[.]0[.]1:(\d+)') {$port=$Matches[1]}
    $handle=(Get-Process -Id $proc.ProcessId -ErrorAction SilentlyContinue).MainWindowHandle
    'EDGE|'+$proc.ProcessId+'|'+$port+'|'+[long]$handle
  } elseif ($proc.Name -in 'pythonw.exe','python.exe') {
    if ($proc.ExecutablePath -in $env:GC_PYTHON,$env:GC_PYTHONW -and $cmd -match $studioScript) {
      'STUDIO|'+$proc.ProcessId
    }
    if ($proc.Name -eq 'pythonw.exe') {
      if ($cmd.IndexOf($env:GC_WEB_SCRIPT,[StringComparison]::OrdinalIgnoreCase) -ge 0) {'WEB'}
      if ($env:GC_OPEN_SCRIPT -and $cmd.IndexOf($env:GC_OPEN_SCRIPT,[StringComparison]::OrdinalIgnoreCase) -ge 0) {'OPEN'}
    }
  }
}
"""


def _host(script=None):
    status = dict(wg=False, known=False, ports=set(), edge=0, handle=0, proxy=0,
                  web=False, opening=False, studio_owned=False)
    studio_pids = set()
    env = dict(os.environ, CCD_PROFILE='TunnelEdge' if (ROOT/'network/wireguard.local.json').exists() else 'Edge',
               GC_WEB_SCRIPT=str(BUILTINS['web'][2]),
               GC_STUDIO_SCRIPT=str(BUILTINS['3003'][2]),
               GC_PYTHON=str(Path(sys.executable).with_name('python.exe')),
               GC_PYTHONW=str(Path(sys.executable).with_name('pythonw.exe')),
               GC_OPEN_SCRIPT=str(script) if script else '')
    try:
        proc = sp.run([POWERSHELL, '-NoProfile', '-NonInteractive', '-Command', _HOST_SCRIPT],
                      stdin=sp.DEVNULL, capture_output=True, encoding='ascii', errors='replace',
                      creationflags=HIDDEN, timeout=7, env=env)
        for line in proc.stdout.splitlines():
            if line == 'WG':
                status['wg'] = True
            elif line.startswith('TCP|'):
                status['ports'].add(int(line.split('|')[1]))
            elif line.startswith('STUDIO|'):
                studio_pids.add(int(line.split('|')[1]))
            elif line.startswith('EDGE|'):
                _, pid, port, handle = line.split('|')
                status.update(edge=int(pid), proxy=int(port), handle=int(handle))
            elif line == 'WEB':
                status['web'] = True
            elif line == 'OPEN':
                status['opening'] = True
        status['known'] = proc.returncode == 0
    except (OSError, sp.TimeoutExpired, ValueError):
        pass
    return status


def _relay(item, host):
    kind = item['kind']
    return False


def _focus_web(host):
    """Only focus an existing window verified to belong to the dedicated Edge PID."""
    handle = wintypes.HWND(host['handle'])
    if not handle or not host['edge']:
        return False
    user = ctypes.windll.user32
    pid = wintypes.DWORD()
    user.GetWindowThreadProcessId(handle, ctypes.byref(pid))
    if pid.value != host['edge'] or not user.IsWindowVisible(handle):
        return False
    if user.IsIconic(handle):
        user.ShowWindowAsync(handle, 9)  # SW_RESTORE
    return bool(user.SetForegroundWindow(handle))


def _names(item):
    return (item['project'] + '-desktop-1', item['project'] + '-net-1')


_FORMAT = (
    '{{.Id}}|{{.Name}}|{{index .Config.Labels "com.docker.compose.project"}}|'
    '{{index .Config.Labels "com.docker.compose.service"}}|{{.State.Status}}|'
    '{{json .HostConfig.PortBindings}}|{{.HostConfig.NetworkMode}}|'
    '{{index .Config.Labels "local.claude.studio"}}|'
    '{{range .Mounts}}{{if eq .Type "volume"}}{{.Name}}:{{.Destination}} {{end}}{{end}}'
)
_MOUNTS = {'/config', '/skills', '/workspace/Desktop', '/workspace/Downloads', '/workspace/code'}
_STUDIO_VOLUMES = {'/config': 'ccdstudio_home', '/skills': 'ccdstudio_skills',
                   '/workspace/Desktop': 'ccdstudio_desktop', '/workspace/Downloads': 'ccdstudio_downloads',
                   '/workspace/code': 'ccdstudio_code'}


def _inspect(items):
    names = [name for item in items for name in _names(item)]
    if not names:
        probe = _docker('version', '--format', '{{.Server.Version}}')
        return {} if probe and not probe.returncode else None
    proc = _docker('inspect', '--type', 'container', '--format', _FORMAT, *names)
    if proc is None:
        return None
    rows = {}
    try:
        for line in proc.stdout.strip().splitlines():
            if not line.strip():
                continue
            cid, name, project, role, state, ports, network, studio, mounts = line.split('|')
            name = name.lstrip('/')
            if not re.fullmatch('[0-9a-f]{64}', cid) or name not in names or name in rows:
                return None
            volumes = {path: volume for volume, path in
                       (entry.split(':', 1) for entry in mounts.split()) if path in _MOUNTS}
            rows[name] = dict(cid=cid, project=project, role=role, state=state,
                              ports=json.loads(ports), network=network, volumes=volumes)
            if studio:
                rows[name]['studio'] = studio
    except (ValueError, TypeError):
        return None
    if proc.returncode:
        # Don't report every desktop missing when the engine is inaccessible.
        missing = set(names) - set(rows)
        absent = set(re.findall(r'No such (?:container|object): ([\w.-]+)', proc.stderr))
        if not missing or missing != absent:
            return None
    elif set(rows) != set(names):
        return None
    return rows


def _pair(item, rows):
    if rows is None:
        raise RuntimeError('Docker 引擎未就绪，请检查 Docker Desktop。')
    desk, net = (rows.get(n) for n in _names(item))
    for container, role in ((desk, 'desktop'), (net, 'net')):
        if container and (container['project'] != item['project'] or container['role'] != role):
            raise RuntimeError('容器归属与桌面不匹配，请检查 Docker Desktop。')
        if item['kind'] == 'studio' and container and container.get('studio') != '3003':
            raise RuntimeError('容器缺少 3003 专用标识，请核对桌面归属。')
    if item['kind'] == 'studio' and desk and desk['volumes'] != _STUDIO_VOLUMES:
        raise RuntimeError('3003 的数据卷归属异常，请核对桌面目录。')
    if net and net['ports'] != {'3000/tcp': [{'HostIp': '127.0.0.1', 'HostPort': str(item['port'])}]}:
        raise RuntimeError('桌面端口映射不匹配，请核对本机项目配置。')
    if desk and net and desk['network'] != 'container:' + net['cid']:
        raise RuntimeError('桌面未连接到所属的网络容器，请检查项目配置。')
    return desk, net


def _page(port):
    conn = http.client.HTTPConnection('127.0.0.1', port, timeout=1.5)
    try:
        conn.request('GET', '/')
        return conn.getresponse().status == 200
    except (OSError, http.client.HTTPException):
        return False
    finally:
        conn.close()


def _row(state, detail, http=False, relay=False):
    return dict(state=state, detail=detail, http=http, relay=relay,
                cpu='', memory='', disk='')


def _web_status(host):
    if host['edge']:
        return _row('running','专用 Edge 正在运行。')
    return _row('ready','使用本机默认网络。')


def _status(item, host, rows):
    if item['kind'] == 'web':
        return _web_status(host)
    try:
        desk, net = _pair(item, rows)
    except RuntimeError as exc:
        return _row('unknown', str(exc))
    if item['kind'] == 'custom' and (Path(item['folder']) / 'RESTORING').exists():
        return _row('unknown', '恢复尚未完成，已阻止启动。')
    if not desk and not net:
        return _row('missing', '首次打开时会创建桌面。')
    if not desk or not net:
        return _row('partial', '桌面或网络容器缺失，请检查 Docker Desktop。')
    states = {desk['state'], net['state']}
    if states <= {'exited', 'created'}:
        return _row('stopped', '两个容器均未运行。')
    if states != {'running'}:
        return _row('partial', '桌面 ' + desk['state'] + '，网络 ' + net['state'] + '。')
    http = _page(item['port'])
    relay = _relay(item, host)
    problems = []
    if not http:
        problems.append('桌面页面未就绪')
    return _row('running', '，'.join(problems) + '。' if problems else '本机桌面页面已就绪。',
                http=http, relay=relay)


def _bytes(raw):
    m = re.fullmatch(r'([\d.]+)\s*([KMGTPE]?)(I?)B', raw.strip().upper())
    if not m:
        raise ValueError('未识别的容量单位')
    return float(m[1]) * (1024 if m[3] else 1000) ** ' KMGTPE'.find(m[2])


def _size(n):
    for unit in ('B', 'KiB', 'MiB', 'GiB', 'TiB', 'PiB'):
        if abs(n) < 1024 or unit == 'PiB':
            return f'{n:.1f} {unit}' if unit != 'B' else f'{n:.0f} B'
        n /= 1024


def _usage(active):
    if not active:
        return {}
    result = _docker('stats', '--no-stream', '--format', '{{.Name}}|{{.CPUPerc}}|{{.MemUsage}}',
                     *active, timeout=10)
    values = {}
    if result and result.returncode == 0:
        for line in result.stdout.splitlines():
            try:
                name, cpu, mem = line.split('|')
                values[name] = (float(cpu.rstrip('%')), _bytes(mem.split('/')[0]))
            except ValueError:
                continue
    return values


def _volume_sizes():
    # Only requested by the manual resource action. Do not include image sizes,
    # the anonymous relay volume, or the same shared Docker layers repeatedly.
    fmt = '{{range .Volumes}}{{.Name}}|{{.Size}}{{println}}{{end}}'
    result = _docker('system', 'df', '-v', '--format', fmt, timeout=18)
    sizes = {}
    if result and result.returncode == 0:
        for line in result.stdout.splitlines():
            try:
                volume, size = line.split('|')
                sizes[volume] = _bytes(size)
            except ValueError:
                continue
    return sizes


def snapshot(items: list[dict], metrics: bool = False) -> dict:
    for item in items:
        _identity(item)
    desktops = [it for it in items if it['kind'] != 'web']
    with ThreadPoolExecutor(max_workers=8) as pool:
        hosts = pool.submit(_host)
        rows = _inspect(desktops)
        host = hosts.result()
        if metrics and rows:
            active = [n for n, row in rows.items() if row['state'] == 'running']
            usage = pool.submit(_usage, active)
            disk = pool.submit(_volume_sizes)
        result = {it['id']: row for it, row in
                  zip(items, pool.map(lambda it: _status(it, host, rows), items))}
        if metrics and rows:
            stats, sizes = usage.result(), disk.result()
            for item in desktops:
                entry = result[item['id']]
                if entry['state'] in ('unknown', 'missing'):
                    continue
                desk, net = _pair(item, rows)
                running = [name for name in _names(item) if name in active]
                if running and all(n in stats for n in running):
                    entry['cpu'] = f'{sum(stats[n][0] for n in running):.1f}%'
                    entry['memory'] = _size(sum(stats[n][1] for n in running))
                if desk and set(desk['volumes']) == _MOUNTS:
                    volumes = set(desk['volumes'].values())
                    if len(volumes) == 5 and volumes.issubset(sizes):
                        entry['disk'] = _size(sum(sizes[v] for v in volumes))
    return dict(docker=rows is not None, wireguard=host['wg'], items=result)


def _spawn(args, folder):
    try:
        sp.Popen(args, cwd=folder, env=docker_env(), creationflags=HIDDEN,
                 stdin=sp.DEVNULL, stdout=sp.DEVNULL, stderr=sp.DEVNULL)
    except OSError:
        raise RuntimeError('启动失败，请检查 Docker Desktop、Python 和启动器目录。') from None


def _ensure_engine(item):
    rows = _inspect([item])
    if rows is not None:
        return rows
    # If the engine responds but inspect failed, don't attempt a blind launch.
    if _inspect([]) is not None:
        raise RuntimeError('无法核实项目容器的归属，请检查 Docker Desktop。')
    _spawn([DOCKER_DIR / 'Docker Desktop.exe', '--minimized'], DOCKER_DIR)
    end = time.monotonic() + 120
    while time.monotonic() < end:
        time.sleep(2)
        rows = _inspect([item])
        if rows is not None:
            return rows
    raise RuntimeError('Docker Desktop 未就绪，请检查本机 Linux 引擎和 WSL。')


def launch(item) -> str:
    script = _identity(item)
    py = Path(sys.executable).with_name('pythonw.exe')
    if not script.is_file() or not py.is_file():
        raise RuntimeError('找不到 Python 或原启动器，请检查安装目录。')
    if item['kind'] == 'custom' and (script.parent / 'RESTORING').exists():
        raise RuntimeError('此桌面尚未完成恢复，无法启动。')
    host = _host(script)
    if item['kind'] == 'web' and host['edge']:
        if _focus_web(host):
            return '已切换到 独立窗口。'
        return '独立窗口已打开，请从任务栏切换。'
    if host['opening'] and not _relay(item, host):
        return '原启动器仍在运行，请等待窗口打开或检查启动提示。'
    if item['kind'] != 'web':
        desk, net = _pair(item, _ensure_engine(item))
        if (not net or net['state'] != 'running') and item['port'] in host['ports']:
            raise RuntimeError('本机端口已被其他程序占用，已取消启动。')
    _spawn([py, '-I', '-B', script], script.parent)
    return '已调用专用启动器，请稍候并留意启动提示。'


def stop(item) -> str:
    script = _identity(item)
    if item['kind'] == 'web':
        raise RuntimeError('请关闭 独立 Edge 窗口。')
    host = _host(script)
    if host['opening'] and not _relay(item, host):
        raise RuntimeError('启动器正在运行，请等它完成后再停止。')
    pair = _pair(item, _inspect([item]))
    if not any(pair):
        return '此桌面尚未创建容器。'
    for container in pair:  # preserve networking until desktop shutdown succeeds
        if not container or container['state'] in ('exited', 'created'):
            continue
        result = _docker('stop', '--time', '20', container['cid'], timeout=27)
        if not result or result.returncode:
            raise RuntimeError('停止操作未完成，请刷新并检查 Docker Desktop。')
    pair = _pair(item, _inspect([item]))
    if any(c and c['state'] not in ('exited', 'created') for c in pair):
        raise RuntimeError('容器仍在运行，请刷新并检查 Docker Desktop。')
    return '桌面已停止，数据卷保留。'
