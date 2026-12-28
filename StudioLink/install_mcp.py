"""Register Windows Studio in the new 3000 desktop. No bridge is started here."""
import inspect
import json
import os
import sys
from pathlib import Path
import re
import subprocess

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'ClaudeManager/backend'))
from windows_apps import DOCKER as CLI
HOST = "npipe:////./pipe/dockerDesktopLinuxEngine"
DESKTOP = "ccdclassic-desktop-1"
SOURCE = Path(__file__).resolve().parents[1] / "StudioLink" / "studio_mcp.py"
FORMAT = ('{{.Id}}|{{.Name}}|{{.State.Running}}|'
          '{{index .Config.Labels "com.docker.compose.project"}}|'
          '{{index .Config.Labels "com.docker.compose.service"}}|'
          '{{index .Config.Labels "local.claude.studio"}}|{{json .Mounts}}')


def _register(root, payload):
    """Runs as abc inside the target container. Only fixed status codes leave it."""
    import json
    import os
    import stat
    import tempfile
    from pathlib import Path

    base = Path(root)
    script = base / ".local/share/windows-studio/studio_mcp.py"
    entry = {"command": "/usr/bin/python3",
             "args": ["-u", "/config/.local/share/windows-studio/studio_mcp.py"]}
    configs = (base / ".config/Claude/claude_desktop_config.json", base / ".claude.json")

    def read(path):
        parent = base
        for part in path.relative_to(base).parts[:-1]:
            parent = parent / part
            if not os.path.lexists(parent):
                return None
            if not stat.S_ISDIR(parent.lstat().st_mode):
                raise RuntimeError("unsafe")
        if not os.path.lexists(path):
            return None
        file = path.lstat()
        if not stat.S_ISREG(file.st_mode) or file.st_nlink != 1:
            raise RuntimeError("unsafe")
        return path.read_bytes()

    def unique(pairs):
        data = dict(pairs)
        if len(data) != len(pairs):
            raise RuntimeError("invalid")
        return data

    def stage(path, data, prefix):
        # mkstemp creates the file with owner-only permissions.
        fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=prefix)
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        return Path(tmp)

    if not stat.S_ISDIR(base.lstat().st_mode):
        raise RuntimeError("unsafe")
    compile(payload, "studio_mcp.py", "exec")
    changes = []
    previous = read(script)
    if previous is None:
        changes.append((script, None, payload))
    elif previous != payload:
        raise RuntimeError("script")
    for cfg in configs:
        raw = read(cfg)
        data = {} if raw is None else json.loads(raw, object_pairs_hook=unique)
        if not isinstance(data, dict):
            raise RuntimeError("invalid")
        servers = data.setdefault("mcpServers", {})
        if not isinstance(servers, dict):
            raise RuntimeError("invalid")
        if "windows-studio" in servers:
            found = servers["windows-studio"]
            if not isinstance(found, dict) or any(found.get(k) != v for k, v in entry.items()):
                raise RuntimeError("conflict")
            continue
        servers["windows-studio"] = entry
        encoded = json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2) + "\n"
        changes.append((cfg, raw, encoded.encode("utf-8")))

    # Validate the entire batch before changing either client. A backup of each
    # modified config stays inside the same private volume, never on Windows.
    staged = []
    try:
        for path, old, new in changes:
            path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
            if read(path) != old:
                raise RuntimeError("race")
            temp = stage(path, new, ".studio-pending-")
            staged.append((path, old, temp))
            if old is not None:
                stage(path, old, path.name + ".pre-studio-")
        for path, old, temp in staged:
            if read(path) != old:
                raise RuntimeError("race")
            if old is None:
                os.link(temp, path)  # No overwrite if another process created it.
            else:
                os.replace(temp, path)
    finally:
        for _, _, temp in staged:
            temp.unlink(missing_ok=True)
    return bool(changes)


def _docker(*args, stdin=None):
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("DOCKER_")}
    try:
        p = subprocess.run(
            [CLI, "--host", HOST, *args], input=stdin, capture_output=True,
            timeout=25, creationflags=subprocess.CREATE_NO_WINDOW, env=env)
    except (OSError, subprocess.TimeoutExpired):
        raise RuntimeError("无法连接本机 Docker，请检查 3000 桌面。") from None
    if p.returncode:
        raise RuntimeError("3000 工具安装失败，请检查桌面状态及容器内 Python。")
    return p.stdout.decode("utf-8", "replace").strip()


def _identity():
    row = _docker("container", "inspect", "--format", FORMAT, DESKTOP)
    try:
        cid, name, running, project, service, tag, mounts = row.split("|", 6)
        owned = [m for m in json.loads(mounts)
                 if m["Destination"] == "/config" or m["Destination"].startswith("/config/")]
        if (re.fullmatch("[a-f0-9]{64}", cid) and name == "/" + DESKTOP
                and running == "true" and project == "ccdclassic" and service == "desktop" and tag == "3000"
                and len(owned) == 1 and owned[0]["Destination"] == "/config"
                and owned[0]["Type"] == "volume" and owned[0]["Name"] == "ccdclassic_home"
                and owned[0].get("RW") is True):
            return cid
    except (ValueError, KeyError, TypeError, AttributeError):
        pass
    raise RuntimeError("无法核实 3000 的独立配置卷或容器归属，已停止安装。")


_RUN = """
import fcntl, os
os.umask(0o077)
try:
    lock = os.open('/config', os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    fcntl.flock(lock, fcntl.LOCK_EX)
    print('changed' if _register('/config', payload) else 'same')
except RuntimeError as exc:
    print(str(exc) if str(exc) in ('unsafe','script','invalid','conflict','race') else 'failed')
except (ValueError, TypeError, SyntaxError):
    print('invalid')
except Exception:
    print('failed')
"""


def install() -> bool:
    """Return whether the script or client registrations changed."""
    try:
        source = SOURCE.read_bytes()
        if not source.strip():
            raise ValueError()
        compile(source, SOURCE.name, "exec")
        code = inspect.getsource(_register) + "\npayload = " + repr(source) + "\n" + _RUN
    except (OSError, ValueError, SyntaxError):
        raise RuntimeError("请检查 StudioLink 目录中的 studio_mcp.py 和安装脚本。") from None
    # Exec by the verified immutable ID even if the container is renamed.
    result = _docker("exec", "-i", "-u", "abc", "-w", "/config", _identity(),
                     "/usr/bin/python3", "-I", "-B", "-", stdin=code.encode("utf-8"))
    if result in ("changed", "same"):
        return result == "changed"
    messages = {
        "unsafe": "3000 的工具目录存在异常链接或文件，未覆盖。",
        "script": "3000 已有不同版本的 studio_mcp.py，请先核对，未覆盖。",
        "conflict": "3000 已有同名 windows-studio 配置，请先核对，未覆盖。",
        "invalid": "3000 的 Claude 配置格式异常，请核对原文件，未覆盖。",
        "race": "3000 的 Claude 配置正在变化，请退出该桌面内的 Claude 后重试。",
    }
    raise RuntimeError(messages.get(result, "3000 工具安装失败，请检查配置目录权限及磁盘空间。"))
