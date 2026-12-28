"""Separate Edge web app for the user-controlled CrownLA WireGuard tunnel."""
import ctypes
import http.client
import ipaddress
import json
import os
from pathlib import Path
import re
import select
import socket
import socketserver
import subprocess as sp
import sys
import threading

CONFIG = Path(__file__).resolve().parents[1] / 'network/wireguard.local.json'
VPS = SOURCE = ALIAS = None


def configure():
    global VPS, SOURCE, ALIAS
    config = json.loads(CONFIG.read_text('utf-8-sig'))
    VPS = str(ipaddress.IPv4Address(config['expected']))
    SOURCE = str(ipaddress.IPv4Address(config['source']))
    ALIAS = config['interface']
    if not re.fullmatch(r'[a-zA-Z0-9_. -]{1,64}', ALIAS) or not ipaddress.ip_address(VPS).is_global:
        raise RuntimeError('请核对网卡名称与出口配置。')


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'ClaudeManager/backend'))
from windows_apps import EDGE
DATA = Path(os.environ['LOCALAPPDATA']) / 'Claude-Clean-Web'
URL = 'https://claude.ai/'
TITLE = 'Claude · CrownLA'


def interface():
    configure()
    ps = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
    result = sp.run([ps, '-NoProfile', '-NonInteractive', '-Command',
        f"(Get-NetIPAddress -InterfaceAlias '{ALIAS}' -AddressFamily IPv4 "
        f"-IPAddress '{SOURCE}' -AddressState Preferred -ErrorAction Stop).InterfaceIndex"],
        capture_output=True, timeout=20, creationflags=sp.CREATE_NO_WINDOW)
    if result.returncode or not result.stdout.strip().isdigit():
        raise RuntimeError('请先在 WireGuard 中手动激活 CrownLA，再双击新快捷方式。')
    return int(result.stdout.strip())


def connect(host, index):
    # The OS must accept both the WireGuard source and its outgoing interface.
    with socket.socket() as probe:
        probe.bind((SOURCE, 0))
    for entry in socket.getaddrinfo(host, 443, socket.AF_INET, socket.SOCK_STREAM):
        addr = entry[4]
        if not ipaddress.ip_address(addr[0]).is_global:
            continue
        s = socket.socket()
        try:
            s.settimeout(10)
            s.setsockopt(socket.IPPROTO_IP, 31, index.to_bytes(4, 'big'))  # IP_UNICAST_IF
            s.bind((SOURCE, 0))
            s.connect(addr)
            return s
        except OSError:
            s.close()
    raise OSError('No CrownLA route')


class Relay(socketserver.BaseRequestHandler):
    def handle(self):
        local = self.request
        local.settimeout(12)
        try:
            head = bytearray()
            while b'\r\n\r\n' not in head and len(head) < 16384:
                chunk = local.recv(4096)
                if not chunk:
                    return
                head.extend(chunk)
            line = head.split(b'\r\n', 1)[0]
            match = re.fullmatch(rb'CONNECT ([a-zA-Z0-9_.-]{1,253}):443 HTTP/1\.[01]', line)
            if not match or b'\r\n\r\n' not in head:
                local.sendall(b'HTTP/1.1 403 Forbidden\r\nConnection: close\r\n\r\n')
                return
            try:
                remote = connect(match[1].decode('ascii'), self.server.index)
            except (OSError, UnicodeError):
                local.sendall(b'HTTP/1.1 502 Bad Gateway\r\nConnection: close\r\n\r\n')
                return
            with remote:
                local.sendall(b'HTTP/1.1 200 Connection Established\r\n\r\n')
                remote.sendall(head.partition(b'\r\n\r\n')[2])
                # Relay opaque TLS records. No certificates, interception or logs.
                while True:
                    ready = select.select([local, remote], [], [], 300)[0]
                    if not ready:
                        return
                    for src in ready:
                        data = src.recv(65536)
                        if not data:
                            return
                        (local if src is remote else remote).sendall(data)
        except OSError:
            return


class Gateway(socketserver.ThreadingTCPServer):
    daemon_threads = True
    request_queue_size = 64

    def __enter__(self):
        self.worker = threading.Thread(target=self.serve_forever, daemon=True)
        self.worker.start()
        return self

    def __exit__(self, *args):
        self.shutdown()
        self.worker.join()
        self.server_close()


def verify(port, verbose):
    matched = 0
    for host, path in [('api.ipify.org', '/'), ('1.1.1.1', '/cdn-cgi/trace')]:
        c = http.client.HTTPSConnection('127.0.0.1', port, timeout=12)
        c.set_tunnel(host, 443)
        try:
            c.request('GET', path)
            res = c.getresponse()
            body = res.read(4096).decode('ascii', 'replace').strip()
            if res.status != 200:
                continue
            addr = body if path == '/' else next((x[3:] for x in body.splitlines() if x.startswith('ip=')), '')
            if addr != VPS:
                raise RuntimeError('出口与 CrownLA 不一致，已停止启动。请检查 WireGuard 和其他代理。')
            matched += 1
            if verbose:
                print(host, addr, 'OK', flush=True)
        except (OSError, http.client.HTTPException):
            if verbose:
                print(host, 'unavailable', flush=True)
        finally:
            c.close()
    if not matched:
        raise RuntimeError('无法核实 VPS 出口，未打开 Claude。请检查 CrownLA 最近握手和当前网络。')


def launch():
    check = '--check' in sys.argv
    if not CONFIG.exists():
        if check:
            raise RuntimeError('未配置 WireGuard。')
        sp.Popen([EDGE, f'--user-data-dir={DATA / "Edge"}', '--no-first-run',
                  '--disable-extensions', '--disable-background-mode', '--app=' + URL])
        return
    index = interface()
    with Gateway(('127.0.0.1', 0), Relay) as server:
        server.index = index
        port = server.server_address[1]
        verify(port, check)
        if check:
            return
        profile = DATA / 'TunnelEdge'
        downloads = DATA / 'Downloads'
        downloads.mkdir(parents=True, exist_ok=True)
        if not profile.exists():
            (profile / 'Default').mkdir(parents=True)
            with (profile / 'Default/Preferences').open('x', encoding='utf-8') as file:
                json.dump({'download': {'default_directory': str(downloads)}}, file)
        proc = sp.Popen([EDGE, f'--user-data-dir={profile}', '--no-first-run',
                         '--no-default-browser-check', '--disable-background-mode',
                         f'--proxy-server=http://127.0.0.1:{port}', '--disable-quic', '--disable-extensions',
                         '--app=' + URL])
        proc.wait()


if __name__ == '__main__':
    try:
        launch()
    except Exception as exc:
        if '--check' in sys.argv:
            raise
        msg = str(exc) if isinstance(exc, RuntimeError) else '启动失败，请检查 Edge、WireGuard 和网络。'
        ctypes.windll.user32.MessageBoxW(None, msg, TITLE, 48)
