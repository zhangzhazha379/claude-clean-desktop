"""No Docker, real configuration, or live bridge required."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import install_mcp as m

PAYLOAD = b"print('synthetic')\n"
ENTRY = {"command": "/usr/bin/python3",
         "args": ["-u", "/config/.local/share/windows-studio/studio_mcp.py"]}
CID = "f" * 64
MOUNT = {"Destination": "/config", "Type": "volume", "Name": "ccdstudio_home", "RW": True}


class StudioInstallTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.desktop = self.root / ".config/Claude/claude_desktop_config.json"
        self.code = self.root / ".claude.json"
        self.script = self.root / ".local/share/windows-studio/studio_mcp.py"
        self.run_mock = self.enterContext(patch.object(m.subprocess, "run"))
        if os.name == "nt":
            # The Windows app sandbox may restrict hard links. NT rename has
            # the same no-overwrite semantics for publishing a new temp file.
            original = os.link
            def nt_link(src, dst):
                try:
                    original(src, dst)
                except PermissionError:
                    os.rename(src, dst)
            self.enterContext(patch.object(os, "link", nt_link))

    def test_clean_and_repeat(self):
        self.assertTrue(m._register(self.root, PAYLOAD))
        self.assertEqual(self.script.read_bytes(), PAYLOAD)
        for config in (self.desktop, self.code):
            self.assertEqual(json.loads(config.read_bytes()), {"mcpServers": {"windows-studio": ENTRY}})
        with patch("tempfile.mkstemp", side_effect=AssertionError("unexpected write")):
            self.assertFalse(m._register(self.root, PAYLOAD))
        self.run_mock.assert_not_called()

    def test_preserve_preferences_and_back_up_locally(self):
        self.desktop.parent.mkdir(parents=True)
        self.desktop.write_bytes(b'{"mcpServers":{"other":{"command":"dummy"}},"theme":1}')
        self.code.write_bytes(b'{"onboarding":true}')
        for file in (self.desktop, self.code):
            self.assertFalse(list(file.parent.glob(file.name + ".pre-studio-*")))
        before = {file: file.read_bytes() for file in (self.desktop, self.code)}
        m._register(self.root, PAYLOAD)
        for file, old in before.items():
            backups = list(file.parent.glob(file.name + ".pre-studio-*"))
            self.assertEqual([b.read_bytes() for b in backups], [old])
            expected = json.loads(old)
            expected.setdefault("mcpServers", {})["windows-studio"] = ENTRY
            self.assertEqual(json.loads(file.read_bytes()), expected)
        self.assertFalse(m._register(self.root, PAYLOAD))

    def test_conflicts_and_malformed_data_are_not_overwritten(self):
        for data in (b'{', b'{"a":1,"a":2}', b'{"mcpServers":[]}', b'[]',
                     b'{"mcpServers":{"windows-studio":{"command":"different"}}}'):
            with self.subTest(data=data):
                self.code.write_bytes(data)
                with self.assertRaises((RuntimeError, ValueError)):
                    m._register(self.root, PAYLOAD)
                self.assertEqual(self.code.read_bytes(), data)
                self.assertFalse(self.script.exists())
                self.assertFalse(self.desktop.exists())

    def test_foreign_script_and_hardlinks(self):
        self.script.parent.mkdir(parents=True)
        self.script.write_bytes(b"# custom")
        with self.assertRaisesRegex(RuntimeError, "script"):
            m._register(self.root, PAYLOAD)
        self.script.write_bytes(PAYLOAD)
        original = Path.lstat
        def linked(path):
            info = original(path)
            return SimpleNamespace(st_mode=info.st_mode, st_nlink=2) if path == self.script else info
        with patch.object(Path, "lstat", linked), self.assertRaisesRegex(RuntimeError, "unsafe"):
            m._register(self.root, PAYLOAD)
        self.assertFalse(self.desktop.exists())

    def mock_calls(self, mounts, response=b"changed", project="ccdstudio"):
        source = self.root / "studio_mcp.py"
        source.write_bytes(PAYLOAD)
        self.enterContext(patch.object(m, "SOURCE", source))
        inspect = f"{CID}|/ccdstudio-desktop-1|true|{project}|desktop|3003|" + json.dumps(mounts)
        self.run_mock.side_effect = [
            subprocess.CompletedProcess([], 0, inspect.encode(), b""),
            subprocess.CompletedProcess([], 0, response, b""),
        ]

    def test_only_local_engine_and_verified_container(self):
        self.mock_calls([MOUNT])
        with patch.dict(m.os.environ, {"DOCKER_HOST": "tcp://invalid", "DOCKER_CONTEXT": "remote"}):
            self.assertTrue(m.install())
        first, second = self.run_mock.call_args_list
        for call in (first, second):
            self.assertEqual(call.args[0][:3], [m.CLI, "--host", m.HOST])
            self.assertNotIn("DOCKER_HOST", call.kwargs["env"])
            self.assertNotIn("DOCKER_CONTEXT", call.kwargs["env"])
        self.assertEqual(first.args[0][-1], "ccdstudio-desktop-1")
        self.assertEqual(second.args[0][3:], ["exec", "-i", "-u", "abc", "-w", "/config",
                                             CID, "/usr/bin/python3", "-I", "-B", "-"])
        compile(second.kwargs["input"], "synthetic-remote.py", "exec")

    def test_refuse_unverified_mounts_or_wrong_project(self):
        for mounts, project in [
            ([dict(MOUNT, Name="ccdlab_home")], "ccdstudio"),
            ([dict(MOUNT, Type="bind")], "ccdstudio"),
            ([MOUNT, {"Destination": "/config/.config"}], "ccdstudio"),
            ([MOUNT], "other"),
        ]:
            self.run_mock.reset_mock()
            self.mock_calls(mounts, project=project)
            with self.assertRaises(RuntimeError):
                m.install()
            self.assertEqual(self.run_mock.call_count, 1)

    def test_never_forward_raw_container_data(self):
        self.mock_calls([MOUNT], b"private-synthetic-detail")
        with self.assertRaises(RuntimeError) as exc:
            m.install()
        self.assertNotIn("private", str(exc.exception))


if __name__ == "__main__":
    unittest.main()
