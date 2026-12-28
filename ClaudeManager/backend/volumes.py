"""Explicit, offline backup and non-destructive restore of GoldCage data volumes."""
from __future__ import annotations

import gzip
import hashlib
import json
import os
import subprocess
from contextlib import ExitStack
from datetime import datetime
from pathlib import Path, PurePosixPath
import tarfile
import uuid
import zlib

_CLI = r"C:\Program Files\Docker\Docker\resources\bin\docker.exe"
_HOST = "npipe:////./pipe/dockerDesktopLinuxEngine"
_IMAGE = "ccd-desktop:la"
_CUSTOM = Path(__file__).resolve().parents[1] / "data" / "desktops"
_MOUNTS = {
    "home": "/config", "desktop": "/workspace/Desktop", "skills": "/skills",
    "downloads": "/workspace/Downloads", "code": "/workspace/code",
}
_PROJECTS = {3000: "ccdclassic", 3001: "ccdlab", 3002: "ccdcrown", 3003: "ccdstudio"}
_SCHEMA = "claude-manager.volumes.v1"
_TOKEN = "local.claudemanager.restore"
_OFFLINE = (
    "run", "--rm", "--pull", "never", "--network", "none", "--read-only",
    "--user", "0:0", "--security-opt", "no-new-privileges", "--cap-drop", "ALL",
    "--cap-add", "DAC_OVERRIDE", "--pids-limit", "32", "--memory", "512m",
)


def _docker(*args, action, src=None, dst=None):
    # Do not honor DOCKER_HOST, remote contexts or registry pull policies.
    env = {k: v for k, v in os.environ.items() if not k.startswith("DOCKER_")}
    try:
        proc = subprocess.run(
            [_CLI, "--host", _HOST, *args], env=env,
            stdin=src if src is not None else subprocess.DEVNULL,
            stdout=dst if dst is not None else subprocess.PIPE,
            stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW,
            timeout=None if args[0] == "run" else 30,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError(action + "失败，请确认本机 Docker Desktop 可用。") from exc
    if proc.returncode:
        raise RuntimeError(action + "失败，请核对 Docker Desktop、本地镜像及磁盘空间。")
    return proc.stdout.decode("utf-8", "replace").strip() if proc.stdout else ""


def _expected(port):
    if type(port) is int:
        if port in _PROJECTS:
            return _PROJECTS[port]
        if 3100 <= port <= 3999:
            return "ccddesk" + str(port)
    raise RuntimeError("该入口不支持桌面数据卷备份或恢复。")


def _names(project):
    return {key: project + "_" + key for key in _MOUNTS}


def _check_volumes(names, token=None):
    fmt = '{{.Name}}|{{.Driver}}|{{json .Options}}|{{with .Labels}}{{index . "' + _TOKEN + '"}}{{end}}'
    lines = _docker("volume", "inspect", "--format", fmt, *names.values(),
                    action="检查数据卷").splitlines()
    found = set()
    for row in lines:
        name, driver, opts, owner = row.split("|", 3)
        if driver != "local" or opts not in ("null", "{}") or (token and owner != token):
            raise RuntimeError("检测到非本地卷、挂载重定向或同名卷，已中止。")
        found.add(name)
    if found != set(names.values()):
        raise RuntimeError("数据卷列表异常，已中止。")


def _stopped(project, names):
    fmt = ('{{.Name}}|{{index .Config.Labels "com.docker.compose.project"}}|'
           '{{index .Config.Labels "com.docker.compose.service"}}|'
           '{{.State.Status}}|{{.State.StartedAt}}|{{.Id}}|{{json .Mounts}}')
    if project == "ccdstudio":
        fmt = '{{index .Config.Labels "local.claude.studio"}}|' + fmt
    rows = _docker("container", "inspect", "--format", fmt, project + "-desktop-1",
                   project + "-net-1", action="核对桌面和网关容器").splitlines()
    if len(rows) != 2:
        raise RuntimeError("桌面或网关容器缺失，无法备份。")
    if project == "ccdstudio":
        if not all(row.startswith("3003|") for row in rows):
            raise RuntimeError("容器缺少 3003 专用标识，无法备份。")
        rows = [row.removeprefix("3003|") for row in rows]
    for service, row in zip(("desktop", "net"), rows):
        name, label, role, state, _, _, mounts = row.split("|", 6)
        if name != f"/{project}-{service}-1" or label != project or role != service:
            raise RuntimeError("容器不属于所选桌面，无法备份。")
        if state not in ("created", "exited"):
            raise RuntimeError("请先保存工作并停止这套桌面和网关，再执行备份。")
        if service == "desktop":
            actual = {m["Destination"]: m.get("Name") for m in json.loads(mounts)
                      if m["Type"] == "volume"}
            if actual != {_MOUNTS[k]: v for k, v in names.items()}:
                raise RuntimeError("实际挂载与预期的五个命名卷不一致，无法备份。")
    _check_volumes(names)
    if _docker("ps", "--format", "{{.ID}}", *_filters(names), action="检查卷占用"):
        raise RuntimeError("另有运行中的容器占用这些卷，请先停止相关容器。")
    # Docker may change the order of the mount list between inspect calls.
    return tuple(row.split("|", 6)[:6] for row in rows)


def _filters(names):
    return [part for v in names.values() for part in ("--filter", "volume=" + v)]


def _checksum(f):
    f.seek(0)
    value = hashlib.file_digest(f, "sha256").hexdigest()
    f.seek(0)
    return value


def _archive(vol, output):
    _docker(*_OFFLINE, "--mount", f"type=volume,src={vol},dst=/config,readonly,volume-nocopy",
            "--entrypoint", "/usr/bin/tar", _IMAGE,
            "--format=gnu", "--numeric-owner", "-czf", "-", "-C", "/config", ".",
            action="备份 " + vol, dst=output)


def backup(item: dict, directory: str) -> str:
    """Write a new folder. Only complete backups receive a manifest."""
    target = None
    try:
        port = item["port"]
        project = _expected(port)
        if project != item["project"] or item["id"] != str(port):
            raise RuntimeError("桌面编号与项目不匹配。")
        root = Path(directory).resolve(strict=True)
        if not root.is_dir() or str(root).startswith("\\\\"):
            raise RuntimeError("请在本机磁盘选择备份目录。")
        names = _names(project)
        initial = _stopped(project, names)
        now = datetime.now().astimezone()
        folder = root / f"Claude-{port}-{now:%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:8]}"
        folder.mkdir()
        target = folder
        manifest = {"format": _SCHEMA, "project": project, "port": port,
                    "created": now.isoformat(timespec="seconds"), "files": {}}
        for key, vol in names.items():
            with (folder / (key + ".tar.gz")).open("x+b", buffering=0) as f:
                _archive(vol, f)
                f.flush()
                if os.fstat(f.fileno()).st_size == 0:
                    raise RuntimeError("归档为空。")
                manifest["files"][key] = {"size": os.fstat(f.fileno()).st_size,
                                          "sha256": _checksum(f)}
                _safe_tar(f)
        if _stopped(project, names) != initial:
            raise RuntimeError("备份期间容器状态或挂载发生变化。")
        with (folder / "manifest.json").open("x", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2)
        return str(folder)
    except (OSError, ValueError, TypeError, KeyError, RuntimeError, tarfile.TarError,
            zlib.error, EOFError, OverflowError, IndexError, RecursionError) as exc:
        msg = str(exc) if isinstance(exc, RuntimeError) else "备份失败，请检查目录权限和可用空间。"
        if target:
            msg += " 未完成的文件已保留，不能用于恢复。" + str(target)
        raise RuntimeError(msg) from exc


def _safe_tar(stream):
    """Only accept the top-down tree emitted by our GNU tar command.

    Absolute symlinks (e.g. /workspace/Desktop) must survive a desktop restore.
    They are permitted only as leaf nodes, never as archive write paths.
    """
    directories, files, seen = set(), set(), set()
    with gzip.GzipFile(fileobj=stream, mode="rb") as raw, \
            tarfile.open(fileobj=raw, mode="r|", bufsize=65536) as tar:
        for member in tar:
            path = PurePosixPath(member.name)
            if (path.is_absolute() or ".." in path.parts or not member.name
                    or path in seen or len(seen) > 2_000_000
                    or (path == PurePosixPath(".") and not member.isdir())
                    or (path != PurePosixPath(".") and path.parent not in directories)):
                raise RuntimeError("备份包含异常路径、重复文件或链接穿越，已中止。")
            seen.add(path)
            if member.isdir():
                directories.add(path)
            elif member.isreg() and not member.issparse():
                files.add(path)
            elif member.islnk() and PurePosixPath(member.linkname) in files:
                files.add(path)
            elif not member.issym():
                raise RuntimeError("备份含特殊设备、稀疏文件或异常硬链接，已中止。")
            tar.members.clear()
        # Finish the gzip stream and validate its CRC and length trailer.
        while raw.read(65536):
            pass
    if PurePosixPath(".") not in directories:
        raise RuntimeError("备份缺少根目录。")
    stream.seek(0)


def _verified(directory, stack, scan):
    folder = Path(directory).resolve(strict=True)
    index = folder / "manifest.json"
    if (str(folder).startswith("\\\\") or index.is_symlink() or not index.is_file()
            or index.stat().st_size > 65536):
        raise RuntimeError("请选择含 manifest.json 的本机备份目录。")
    manifest = json.loads(index.read_bytes())
    if (not isinstance(manifest, dict) or manifest.get("format") != _SCHEMA
            or _expected(manifest.get("port")) != manifest.get("project")
            or not isinstance(manifest.get("files"), dict)
            or set(manifest["files"]) != set(_MOUNTS)):
        raise RuntimeError("清单不属于此管理器或缺少必要数据卷。")
    datetime.fromisoformat(manifest["created"])
    handles = {}
    for key, record in manifest["files"].items():
        archive = folder / (key + ".tar.gz")
        if archive.is_symlink() or not archive.is_file():
            raise RuntimeError("缺少备份文件 " + key + ".tar.gz。")
        # Docker receives the underlying Windows file handle directly.
        f = stack.enter_context(archive.open("rb", buffering=0))
        if (not isinstance(record, dict) or os.fstat(f.fileno()).st_size != record.get("size")
                or _checksum(f) != record.get("sha256")):
            raise RuntimeError(key + " 校验失败，备份可能不完整或已受损。")
        if scan:
            _safe_tar(f)
        handles[key] = f
    return manifest, handles


def validate(directory: str) -> dict:
    """Check the manifest, sizes and SHA-256 hashes before provisioning."""
    try:
        with ExitStack() as stack:
            return _verified(directory, stack, False)[0]
    except (OSError, KeyError, ValueError, TypeError, RecursionError) as exc:
        raise RuntimeError("无法校验备份，请选择包含完整清单和五个归档的目录。") from exc


def _fresh_volumes(project, names):
    existing = _docker("volume", "ls", "--format", "{{.Name}}", action="核对新卷").splitlines()
    busy = _docker("ps", "-a", "--format", "{{.ID}}",
                   "--filter", "label=com.docker.compose.project=" + project,
                   action="核对新桌面")
    if busy or set(existing).intersection(names.values()):
        raise RuntimeError("目标项目已存在容器或数据卷。请使用其他空闲端口。")
    token = uuid.uuid4().hex
    for key, vol in names.items():
        _docker("volume", "create", "--driver", "local",
                "--label", _TOKEN + "=" + token,
                "--label", "com.docker.compose.project=" + project,
                "--label", "com.docker.compose.volume=" + key,
                vol, action="创建新卷 " + vol)
    # Docker volume create silently reuses same-name volumes. Prove ownership.
    _check_volumes(names, token)
    if _docker("ps", "-a", "--format", "{{.ID}}", *_filters(names), action="核对新卷占用"):
        raise RuntimeError("新卷已被其他容器占用，已中止。")


def _unpack(vol, stream):
    # No extracted paths or source folders are ever mounted on the Windows host.
    _docker(*_OFFLINE, "-i", "--cap-add", "CHOWN", "--cap-add", "FOWNER",
            "--cap-add", "FSETID", "--mount", f"type=volume,src={vol},dst=/config,volume-nocopy",
            "--entrypoint", "/bin/sh", _IMAGE, "-ec",
            'entries="$(ls -A /config)"; test -z "$entries"; '
            'exec /usr/bin/tar --keep-old-files --numeric-owner --same-owner '
            '--same-permissions --delay-directory-restore -xzf - -C /config',
            action="恢复新卷 " + vol, src=stream)


def restore(item: dict, directory: str) -> str:
    """Restore solely into a just-provisioned custom project. Never overwrite."""
    mark = None
    try:
        port = item["port"]
        project = _expected(port)
        folder = Path(item["folder"]).resolve(strict=True)
        if (item["kind"] != "custom" or port < 3100 or item["id"] != str(port)
                or project != item["project"] or folder != _CUSTOM / str(port)
                or os.path.lexists(folder / "INITIALIZED")
                or not (folder / "compose.yaml").is_file()
                or not (folder / "open_claude.py").is_file()):
            raise RuntimeError("只允许恢复到管理器刚创建的空白桌面。")
        marker = folder / "RESTORING"
        marker.touch(exist_ok=False)
        mark = marker
        with ExitStack() as stack:
            _, handles = _verified(directory, stack, True)
            names = _names(project)
            _fresh_volumes(project, names)
            for key, vol in names.items():
                _unpack(vol, handles[key])
        (folder / "INITIALIZED").touch(exist_ok=False)
        marker.unlink()
        return f"已将五个数据卷恢复至新桌面 {port}，原桌面保持不变。"
    except (OSError, ValueError, TypeError, KeyError, RuntimeError, RecursionError,
            tarfile.TarError, EOFError, OverflowError, zlib.error, IndexError) as exc:
        msg = str(exc) if isinstance(exc, RuntimeError) else "恢复失败，请检查备份格式和目录权限。"
        if mark:
            msg += f" 端口 {port} 已保留为未完成状态，未覆盖原桌面。请另选端口重试。"
        raise RuntimeError(msg) from exc
