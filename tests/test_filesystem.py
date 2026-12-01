"""Filesystem MCP server: the per-person folder choice, the launcher and doctor's check.

Runs with HOME and XDG_* in a temp dir (see TempHomeCase). npx is never really started.
"""
import importlib.util
import io
import json
import shutil
import stat
import sys
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))  # also run as `-m unittest tests.test_filesystem`
import test_instructions_block as base
from test_selection import FAKE_CLAUDE

REPO = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("filesystem_launcher_under_test",
                                              REPO / "mcp" / "servers" / "filesystem.py")
launcher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launcher)


class FilesystemCase(base.TempHomeCase):
    def setUp(self):
        super().setUp()
        self.projects = self.tmp / "home" / "projects"
        self.projects.mkdir()
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        (self.bin / "git").symlink_to(shutil.which("git"))
        fake = self.bin / "claude"
        fake.write_text(FAKE_CLAUDE.format(python=sys.executable))
        fake.chmod(fake.stat().st_mode | stat.S_IEXEC)

    def folders(self):
        cfg = json.loads((self.tmp / "xdg-config" / "agent-setup" / "config.json").read_text())
        return cfg["settings"]["filesystem_folders"]

    def cli(self, *args):
        return self.run_cli(*args, path=str(self.bin))


class FoldersCommandTests(FilesystemCase):
    def test_set_saves_absolute_paths(self):
        r = self.cli("folders", "--set", f"{self.projects}, {self.projects}/")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.folders(), [str(self.projects)])
        self.assertIn("agent restart", r.stdout)

    def test_tilde_expands_to_home(self):
        r = self.cli("folders", "--set", "~/projects")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.folders(), [str(self.projects)])

    def test_missing_folder_and_root_are_refused(self):
        for raw, msg in ((str(self.tmp / "nope"), "not a folder"), ("/", "filesystem root")):
            with self.subTest(raw=raw):
                r = self.cli("folders", "--set", raw)
                self.assertEqual(r.returncode, 2)
                self.assertIn(msg, r.stderr)

    def test_home_folder_and_its_parents_are_refused(self):
        for raw in ("~", str(self.tmp)):
            with self.subTest(raw=raw):
                r = self.cli("folders", "--set", raw)
                self.assertEqual(r.returncode, 2)
                self.assertIn("whole home folder", r.stderr)

    def test_home_folder_with_force_warns(self):
        r = self.cli("folders", "--set", "~", "--force")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("warning: your whole home folder", r.stdout)

    def test_saving_folders_notes_secrets_are_readable(self):
        r = self.cli("folders", "--set", str(self.projects))
        self.assertIn(".env files", r.stdout)

    def test_if_selected_does_nothing_when_not_selected(self):
        self.cli("select", "--only", "memory")
        r = self.cli("folders", "--if-selected")
        self.assertEqual((r.returncode, r.stdout), (0, ""))

    def test_if_selected_reports_when_selected(self):
        self.cli("select", "--only", "memory,filesystem")
        r = self.cli("folders", "--if-selected")
        self.assertIn("none chosen", r.stdout)


class DoctorTests(FilesystemCase):
    def fake_npx(self):
        f = self.bin / "npx"
        f.write_text("#!/bin/sh\nexit 0\n")
        f.chmod(f.stat().st_mode | stat.S_IEXEC)

    def doctor(self):
        self.cli("select", "--only", "memory,filesystem")
        r = self.cli("sync")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return self.cli("doctor")

    def test_not_installed_until_folders_are_chosen(self):
        self.cli("select", "--only", "memory,filesystem")
        r = self.cli("sync")
        self.assertIn("filesystem: not installed until you choose its folders", r.stdout)
        self.assertNotIn("claude:filesystem", r.stdout)
        r = self.cli("doctor")
        self.assertIn("info filesystem: not installed until", r.stdout)
        self.assertNotIn("FIX", r.stdout)

    def test_installed_once_folders_are_chosen(self):
        self.cli("folders", "--set", str(self.projects))
        self.cli("select", "--only", "memory,filesystem")
        self.assertIn("claude:filesystem", self.cli("sync", "--dry-run").stdout)

    def test_flags_missing_npx(self):
        self.cli("folders", "--set", str(self.projects))
        r = self.doctor()
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("FIX  npx on PATH", r.stdout)

    def test_clean_with_folders_and_npx(self):
        self.fake_npx()
        self.cli("folders", "--set", str(self.projects))
        r = self.doctor()
        self.assertIn(f"info folders: {self.projects}", r.stdout)
        self.assertNotIn("FIX", r.stdout)

    def test_flags_a_folder_that_was_removed(self):
        self.fake_npx()
        gone = self.tmp / "home" / "gone"
        gone.mkdir()
        self.cli("folders", "--set", str(gone))
        gone.rmdir()
        self.assertIn(f"FIX  folder missing: {gone}", self.doctor().stdout)


class LauncherTests(FilesystemCase):
    def write_config(self, folders):
        p = self.tmp / "xdg-config" / "agent-setup" / "config.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"settings": {"filesystem_folders": folders}}))

    def test_command_is_read_only_and_pinned(self):
        cmd = launcher.command("/usr/bin/npx", ["/a", "--b"])
        self.assertEqual(cmd[:5], ["/usr/bin/npx", "-y", launcher.PACKAGE, "--read-only", "--confine-roots"])
        self.assertRegex(launcher.PACKAGE, r"@\d+\.\d+\.\d+$")
        self.assertEqual(cmd[5:], ["--", "/a", "--b"])  # `--` keeps folder names from being flags

    def test_no_folders_exits_with_the_fix(self):
        err = io.StringIO()
        with redirect_stderr(err):
            self.assertEqual(launcher.main(), 1)
        self.assertIn("agent-setup folders --ask", err.getvalue())

    def test_bad_config_counts_as_no_folders(self):
        p = self.tmp / "xdg-config" / "agent-setup" / "config.json"
        p.parent.mkdir(parents=True)
        p.write_text("{not json")
        self.assertEqual(launcher.chosen_folders(), [])
        self.write_config("not a list")
        self.assertEqual(launcher.chosen_folders(), [])

    def test_starts_npx_on_existing_folders_only(self):
        self.write_config([str(self.projects), str(self.tmp / "gone")])
        err = io.StringIO()
        with mock.patch.object(launcher.shutil, "which", return_value="/x/npx"), \
                mock.patch.object(launcher.os, "chdir") as chdir, \
                mock.patch.object(launcher.os, "execv") as execv, redirect_stderr(err):
            launcher.main()
        execv.assert_called_once_with("/x/npx", launcher.command("/x/npx", [str(self.projects)]))
        self.assertIn("skipping", err.getvalue())
        # npx runs outside any repo, so a project's .npmrc or node_modules can't change what it fetches
        chdir.assert_called_once_with(launcher.work_dir())
        self.assertTrue(launcher.work_dir().is_dir())
        self.assertNotIn(str(self.projects), str(launcher.work_dir()))

    def test_missing_npx_exits_with_the_fix(self):
        self.write_config([str(self.projects)])
        err = io.StringIO()
        with mock.patch.object(launcher.shutil, "which", return_value=None), redirect_stderr(err):
            self.assertEqual(launcher.main(), 1)
        self.assertIn("npx not found", err.getvalue())


if __name__ == "__main__":
    unittest.main()
