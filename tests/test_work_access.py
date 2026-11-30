"""sync grants each agent write access to the work dir outside the repo; uninstall takes back
only what sync added. Runs with HOME, CODEX_HOME and XDG_* in a temp dir (see TempHomeCase)."""
import json
import os
import tomllib
import unittest
from pathlib import Path

import test_instructions_block as base


class WorkAccessTests(base.TempHomeCase):
    def setUp(self):
        super().setUp()
        self.root = str(self.tmp / "home" / ".local" / "state" / "agent-plans")
        self.claude = self.tmp / "home" / ".claude" / "settings.json"
        self.codex = Path(self.env["CODEX_HOME"]) / "config.toml"
        self.opencode = self.tmp / "xdg-config" / "opencode" / "opencode.json"

    def sync(self, old=None):
        new = self.m.empty_manifest()
        self.m.sync_work_access(["claude", "codex", "opencode"], old or self.m.empty_manifest(), new, False)
        return new

    def test_grants_all_three_and_records_it(self):
        self.claude.parent.mkdir(parents=True)
        self.claude.write_text(json.dumps({"theme": "dark", "permissions": {"allow": ["Bash(ls:*)"]}}))
        new = self.sync()
        claude = json.loads(self.claude.read_text())
        self.assertEqual(claude["theme"], "dark")
        self.assertEqual(claude["permissions"]["allow"], ["Bash(ls:*)"])
        self.assertEqual(claude["permissions"]["additionalDirectories"], [self.root])
        self.assertEqual(tomllib.loads(self.codex.read_text())["sandbox_workspace_write"]["writable_roots"], [self.root])
        self.assertEqual(json.loads(self.opencode.read_text())["permission"]["external_directory"],
                         {self.root + "/**": "allow"})
        self.assertEqual(new["work_access"], {t: self.root for t in ("claude", "codex", "opencode")})
        self.assertTrue(Path(self.root).is_dir())

    def test_second_sync_changes_nothing(self):
        first = self.sync()
        texts = [p.read_text() for p in (self.claude, self.codex, self.opencode)]
        self.assertEqual(self.sync(first)["work_access"], first["work_access"])
        self.assertEqual([p.read_text() for p in (self.claude, self.codex, self.opencode)], texts)

    def test_leaves_the_users_own_codex_table_alone(self):
        self.codex.parent.mkdir(parents=True, exist_ok=True)
        own = '[sandbox_workspace_write]\nnetwork_access = true\n'
        self.codex.write_text(own)
        new = self.sync()
        self.assertEqual(self.codex.read_text(), own)
        self.assertNotIn("codex", new["work_access"])

    def test_already_allowed_by_the_user_is_not_recorded(self):
        self.claude.parent.mkdir(parents=True)
        self.claude.write_text(json.dumps({"permissions": {"additionalDirectories": [self.root]}}))
        self.assertNotIn("claude", self.sync()["work_access"])

    def test_uninstall_takes_back_only_what_sync_added(self):
        self.claude.parent.mkdir(parents=True)
        self.claude.write_text(json.dumps({"permissions": {"additionalDirectories": ["/mine"]}}))
        self.m.save_manifest(self.sync(), False)
        r = self.run_cli("uninstall")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(self.claude.read_text())["permissions"]["additionalDirectories"], ["/mine"])
        self.assertNotIn("sandbox_workspace_write", tomllib.loads(self.codex.read_text()))
        self.assertNotIn("permission", json.loads(self.opencode.read_text()))

    def test_agent_plans_dir_moves_the_grant(self):
        first = self.sync()
        os.environ["AGENT_PLANS_DIR"] = str(self.tmp / "elsewhere")
        try:
            new = self.sync(first)
        finally:
            os.environ.pop("AGENT_PLANS_DIR")
        dirs = json.loads(self.claude.read_text())["permissions"]["additionalDirectories"]
        self.assertEqual(dirs, [str(self.tmp / "elsewhere")])
        self.assertEqual(new["work_access"]["claude"], str(self.tmp / "elsewhere"))


if __name__ == "__main__":
    unittest.main()
