"""Resolve the same local desktop applications for all manager components."""
import os
from pathlib import Path
import shutil


def docker_dir():
    system = Path(os.environ['ProgramFiles']) / 'Docker/Docker'
    per_user = Path(os.environ['LOCALAPPDATA']) / 'Programs/DockerDesktop'
    candidates = [system, per_user]
    cli = shutil.which('docker.exe')
    if cli and len(Path(cli).parents) >= 3:
        candidates.append(Path(cli).resolve().parents[2])
    return next((p for p in candidates if (p/'Docker Desktop.exe').is_file()
                 and (p/'resources/bin/docker.exe').is_file()), system)


def edge_path():
    options = [Path(os.environ[key]) / 'Microsoft/Edge/Application/msedge.exe'
               for key in ('ProgramFiles(x86)', 'ProgramFiles', 'LOCALAPPDATA')]
    return next((p for p in options if p.is_file()), options[0])


DOCKER_DIR = docker_dir()
DOCKER = DOCKER_DIR / 'resources/bin/docker.exe'
EDGE = edge_path()
