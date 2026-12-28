"""Synthetic data only. Never calls Docker."""
import io
import json
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import volumes as v


def sample(*entries):
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w:gz", format=tarfile.GNU_FORMAT) as tar:
        for name, kind, target in ((".", tarfile.DIRTYPE, ""), *entries):
            member = tarfile.TarInfo(name)
            member.type, member.linkname = kind, target
            data = b"x" * 512 if kind == tarfile.REGTYPE else b""
            member.size = len(data)
            tar.addfile(member, io.BytesIO(data))
    return stream.getvalue()


class VolumeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.destination = self.root / "3108"
        self.destination.mkdir()
        for name in ("compose.yaml", "open_claude.py"):
            (self.destination / name).touch()
        self.enterContext(patch.object(v, "_CUSTOM", self.root))
        self.docker = self.enterContext(patch.object(v, "_docker", side_effect=self.fake))
        self.source = dict(id="3001", port=3001, project="ccdlab", kind="lab")
        self.target = dict(id="3108", port=3108, project="ccddesk3108", kind="custom",
                           folder=str(self.destination))
        self.payload = sample(("./x", tarfile.REGTYPE, ""))
        self.mounts = [{"Type": "volume", "Name": "ccdlab_" + k, "Destination": dest}
                       for k, dest in v._MOUNTS.items()]
        self.status = "exited"
        self.token = ""
        self.studio_label = "3003"
        self.collision = ""
        self.attached = ""
        self.reads, self.writes = [], []

    def fake(self, *args, action, src=None, dst=None):
        if args[:2] == ("container", "inspect"):
            self.mounts.reverse()
            project = self.source["project"]
            self.assertEqual(args[-2:], (project + "-desktop-1", project + "-net-1"))
            label = self.studio_label + "|" if project == "ccdstudio" else ""
            return (f"{label}/{project}-desktop-1|{project}|desktop|{self.status}|a|b|{json.dumps(self.mounts)}\n"
                    f"{label}/{project}-net-1|{project}|net|exited|c|d|[]")
        if args[:2] == ("volume", "inspect"):
            return "\n".join(f"{key}|local|null|{self.token}" for key in args[-5:])
        if args[:2] == ("volume", "ls"):
            return self.collision
        if args[:2] == ("volume", "create"):
            self.token = next(a.split("=")[1] for a in args if a.startswith(v._TOKEN + "="))
            return args[-1]
        if args[0] == "ps":
            return self.attached
        if args[0] == "run":
            self.assertEqual(args[args.index("--network") + 1], "none")
            self.assertEqual(args[args.index("--pull") + 1], "never")
            self.assertIn("--read-only", args)
            mount = args[args.index("--mount") + 1]
            self.assertIn("volume-nocopy", mount)
            if dst is not None:
                self.assertIn(",readonly,", mount)
                self.reads.append(mount)
                dst.write(self.payload)
            else:
                self.assertIn("src=ccddesk3108_", mount)
                self.assertEqual(src.read(), self.payload)
                self.writes.append(mount)
            return ""
        self.fail("Unexpected Docker command " + repr(args))

    def test_round_trip_keeps_original_and_blocks_repeat(self):
        folder = v.backup(self.source, str(self.root))
        self.assertEqual(v.validate(folder)["project"], "ccdlab")
        self.assertEqual(len(self.reads), 5)
        v.restore(self.target, folder)
        self.assertEqual(len(self.writes), 5)
        self.assertTrue((self.destination / "INITIALIZED").exists())
        self.assertFalse((self.destination / "RESTORING").exists())
        with self.assertRaises(RuntimeError):
            v.restore(self.target, folder)
        self.assertEqual(len(self.writes), 5)

    def test_stopped_is_mandatory_and_mounts_must_match(self):
        self.status = "running"
        with self.assertRaises(RuntimeError):
            v.backup(self.source, str(self.root))
        self.status = "exited"
        self.attached = "another-container"
        with self.assertRaises(RuntimeError):
            v.backup(self.source, str(self.root))
        self.attached = ""
        self.mounts[0]["Name"] = "foreign"
        with self.assertRaises(RuntimeError):
            v.backup(self.source, str(self.root))
        self.assertFalse(self.reads)

    def test_studio_uses_its_own_five_volumes_and_never_overwrites(self):
        self.source = dict(id="3003", port=3003, project="ccdstudio", kind="studio")
        self.mounts = [{"Type": "volume", "Name": "ccdstudio_" + k, "Destination": dest}
                       for k, dest in v._MOUNTS.items()]
        self.mounts.append({"Type": "bind", "Destination": "/custom-cont-init.d"})
        self.studio_label = ""
        with self.assertRaisesRegex(RuntimeError, "3003"):
            v.backup(self.source, str(self.root))
        self.assertFalse(self.reads)
        self.studio_label = "3003"
        folder = v.backup(self.source, str(self.root))
        self.assertEqual(v.validate(folder)["project"], "ccdstudio")
        self.assertEqual(len(self.reads), 5)
        self.assertTrue(all("src=ccdstudio_" in mount for mount in self.reads))
        with self.assertRaises(RuntimeError):
            v.restore(dict(self.source, folder=str(self.destination)), folder)
        self.assertFalse(self.writes)
        v.restore(self.target, folder)
        self.assertEqual(len(self.writes), 5)
        self.assertTrue(all("src=ccddesk3108_" in mount for mount in self.writes))

    def test_corrupt_backup_and_non_custom_target(self):
        folder = v.backup(self.source, str(self.root))
        with self.assertRaises(RuntimeError):
            v.restore(self.source, folder)
        archive = Path(folder) / "skills.tar.gz"
        archive.write_bytes(b"!" + self.payload[1:])
        with self.assertRaises(RuntimeError):
            v.validate(folder)
        with self.assertRaises(RuntimeError):
            v.restore(self.target, folder)
        self.assertFalse(self.writes)
        self.assertFalse(self.token)

    def test_collision_blocks_restore(self):
        folder = v.backup(self.source, str(self.root))
        self.collision = "ccddesk3108_home"
        with self.assertRaises(RuntimeError):
            v.restore(self.target, folder)
        self.assertTrue((self.destination / "RESTORING").exists())
        self.assertFalse(self.token)
        self.assertFalse(self.writes)

    def test_cannot_reuse_volume_created_during_race(self):
        folder = v.backup(self.source, str(self.root))
        def race(*args, **kw):
            if args[:2] == ("volume", "inspect"):
                self.token = "not-ours"
            return self.fake(*args, **kw)
        self.docker.side_effect = race
        with self.assertRaises(RuntimeError):
            v.restore(self.target, folder)
        self.assertFalse(self.writes)

    def test_tar_hard_links_and_leaf_symlinks(self):
        data = sample(("./dir", tarfile.DIRTYPE, ""), ("./dir/x", tarfile.REGTYPE, ""),
                      ("./copy", tarfile.LNKTYPE, "./dir/x"),
                      ("./desktop", tarfile.SYMTYPE, "/workspace/Desktop"))
        v._safe_tar(io.BytesIO(data))

    def test_unsafe_tar_entries_are_rejected(self):
        for entries in [
            [("../x", tarfile.REGTYPE, "")],
            [("/x", tarfile.REGTYPE, "")],
            [("./x", tarfile.FIFOTYPE, "")],
            [("./x", tarfile.LNKTYPE, "../../tmp")],
            [("./x", tarfile.REGTYPE, ""), ("x", tarfile.REGTYPE, "")],
            [("./link", tarfile.SYMTYPE, "/tmp"), ("./link/escape", tarfile.REGTYPE, "")],
        ]:
            with self.subTest(entries=entries), self.assertRaises(RuntimeError):
                v._safe_tar(io.BytesIO(sample(*entries)))


if __name__ == "__main__":
    unittest.main()
