"""Optional foreground WireGuard relay for desktops 3002/3003."""
import contextlib
import socket
import sys
import threading
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import claude_window as tunnel


class LocalRelay(tunnel.Gateway):
    def server_bind(self):
        self.socket.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
        super().server_bind()


def main():
    index=tunnel.interface()
    with contextlib.ExitStack() as stack:
        for key in (3002,3003):
            port=18650+key-3000
            relay=LocalRelay(('127.0.0.1',port),tunnel.Relay)
            relay.index=index
            stack.enter_context(relay)
            tunnel.verify(port,False)
            print(f'{key} 已通过网卡出口核验，本地转发端口 {port}。')
        print('请保持此窗口打开。关闭窗口或按 Ctrl+C 停止本机转发。')
        while not threading.Event().wait(6):
            with socket.socket() as probe:
                probe.bind((tunnel.SOURCE,0))


if __name__=='__main__':
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (RuntimeError,ValueError,KeyError,OSError) as err:
        print('转发未启动或已停止，请检查 network 目录下的 WireGuard 配置、网卡连接及端口。')
        if isinstance(err,RuntimeError):
            print(err)
        sys.exit(1)
