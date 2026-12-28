"""Local filesystem fixtures, without touching installed applications."""
from pathlib import Path
import sys
import os
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
import windows_apps as apps


class WindowsAppsTests(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.system = folder / 'system'
        self.user = folder / 'user'
        self.custom = folder / 'custom'
        self.enterContext(patch.dict(os.environ, {
            'ProgramFiles':str(self.system), 'ProgramFiles(x86)':str(folder/'x86'),
            'LOCALAPPDATA':str(self.user)}))
        self.which = self.enterContext(patch.object(apps.shutil,'which',return_value=None))

    @staticmethod
    def desktop(folder):
        (folder/'resources/bin').mkdir(parents=True)
        (folder/'resources/bin/docker.exe').touch()
        (folder/'Docker Desktop.exe').touch()

    def test_discover_per_user(self):
        directory = self.user/'Programs/DockerDesktop'
        self.desktop(directory)
        self.assertEqual(apps.docker_dir(), directory)

    def test_choose_complete_installation(self):
        self.desktop(self.system/'Docker/Docker')
        self.desktop(self.user/'Programs/DockerDesktop')
        self.assertEqual(apps.docker_dir(),self.system/'Docker/Docker')
        (self.system/'Docker/Docker/Docker Desktop.exe').unlink()
        self.assertEqual(apps.docker_dir(),self.user/'Programs/DockerDesktop')

    def test_custom_location_requires_desktop(self):
        self.which.return_value = str(self.custom/'resources/bin/docker.exe')
        self.assertNotEqual(apps.docker_dir(),self.custom)
        self.desktop(self.custom)
        self.assertEqual(apps.docker_dir(),self.custom)

    def test_edge_per_user(self):
        executable = self.user/'Microsoft/Edge/Application/msedge.exe'
        executable.parent.mkdir(parents=True)
        executable.touch()
        self.assertEqual(apps.edge_path(),executable)
