"""Run the installer against isolated Cursor Agent and Antigravity homes."""
import json
import os
import shutil
import sys
from pathlib import Path
from unittest.mock import patch

from test_instructions_block import TempHomeCase


class CursorAntigravityTests(TempHomeCase):
    def setUp(self):
        super().setUp()
        self.home = Path(self.env["HOME"])
        self.cursor = self.home / ".cursor"
        self.plugin = self.cursor / "plugins/local/agent-setup"
        self.rule = self.plugin / "rules/agent-setup.mdc"
        self.agy = self.home / ".gemini/config"
        self.instructions = self.agy / "AGENTS.md"
        self.cursor_mcp = self.cursor / "mcp.json"
        self.agy_mcp = self.agy / "mcp_config.json"

    def ok(self, *args):
        result = self.run_cli(*args)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def sync(self, targets="cursor,antigravity", *args):
        return self.ok("sync", "--targets", targets, *args)

    def test_preview_install_and_repeat(self):
        self.ok("trackers", "--set", "linear")
        self.ok("select", "--only", "eng-review,memory,codegraph")
        preview = self.sync("cursor-agent,agy", "--dry-run")
        self.assertIn(str(self.rule), preview)
        self.assertIn("add       antigravity:memory", preview)
        self.assertFalse(self.cursor.exists())
        self.assertFalse(self.agy.exists())
        self.assertFalse(self.m.state_file().exists())

        self.agy.mkdir(parents=True)
        self.agy_mcp.touch()
        self.sync()
        link = self.home / ".agents/skills/eng-review"
        self.assertTrue(link.is_symlink())
        self.assertEqual(self.m.load_manifest()["skills"], [str(link)])
        self.assertFalse((self.home / ".claude").exists())
        self.assertFalse((self.home / ".codex").exists())
        self.assertFalse((self.cursor / "cli-config.json").exists())
        self.assertEqual(self.m.load_manifest()["work_access"], {})
        manifest = self.plugin / ".cursor-plugin/plugin.json"
        self.assertEqual(json.loads(manifest.read_text())["name"], "agent-setup")
        self.assertTrue(self.rule.read_text().startswith("---\nalwaysApply: true\n---\n"))
        for path in (self.rule, self.instructions):
            self.assertIn(self.m.instr_begin("git"), path.read_text())
            self.assertIn(self.m.INSTR_BEGIN, path.read_text())
            self.assertNotIn(self.m.instr_begin("devservers"), path.read_text())
        for root in (self.plugin, self.agy):
            meta, body = self.m.read_frontmatter(root / "agents/code-reviewer.md")
            self.assertEqual(meta["name"], "code-reviewer")
            self.assertNotIn("<!-- include:", body)
            self.assertNotIn("<!-- load:", body)
            if root == self.plugin:
                self.assertEqual(meta["permissionMode"], "readonly")
            else:
                self.assertTrue(meta["subagent"])
                self.assertIn("read_file", meta["tools"])
                self.assertNotIn("write_file", meta["tools"])
        cursor = json.loads(self.cursor_mcp.read_text())["mcpServers"]
        agy = json.loads(self.agy_mcp.read_text())["mcpServers"]
        self.assertEqual(cursor["codegraph"]["args"][-2:], ["--path", "${workspaceFolder}"])
        self.assertEqual(agy["codegraph"]["args"], ["serve", "--mcp"])
        self.assertEqual(agy["linear"]["serverUrl"], "https://mcp.linear.app/mcp/readonly")
        self.assertEqual(cursor["linear"]["url"], agy["linear"]["serverUrl"])
        self.assertEqual(cursor["memory"]["args"], [str(self.m.REPO / "mcp/servers/memory.py")])
        self.assertEqual(agy["memory"]["args"], cursor["memory"]["args"])

        before = {p: p.stat().st_mtime_ns for p in self.home.rglob("*") if p.is_file()}
        self.sync("cursor-agent,agy")
        self.assertEqual(before, {p: p.stat().st_mtime_ns for p in before})
        self.assertIn(str(manifest), self.ok("status"))

    def test_selection_prunes_only_chosen_targets_and_uninstall_preserves_user_files(self):
        self.ok("select", "--only", "eng-review,memory,devservers")
        original = {"mcpServers": {"mine": {"command": "mine"}}, "extra": True}
        for path in (self.cursor_mcp, self.agy_mcp):
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps(original))
        self.instructions.write_text("Personal instructions\n")
        self.sync()
        self.ok("select", "--only", "context7")
        self.sync("antigravity")
        self.assertIn(self.m.INSTR_BEGIN, self.rule.read_text())
        self.assertNotIn(self.m.INSTR_BEGIN, self.instructions.read_text())
        self.assertTrue((self.plugin / "agents/code-reviewer.md").is_file())
        self.assertFalse((self.agy / "agents/code-reviewer.md").exists())
        self.assertEqual(set(self.m.load_manifest()["mcp"]["cursor"]), {"memory", "devservers"})
        self.sync("cursor")
        self.assertNotIn(self.m.INSTR_BEGIN, self.rule.read_text())
        self.assertFalse((self.plugin / "agents/code-reviewer.md").exists())
        self.assertIn("context7", self.m.load_manifest()["mcp"]["antigravity"])
        self.ok("uninstall")
        self.assertEqual(self.instructions.read_text(), "Personal instructions\n")
        self.assertFalse(self.plugin.exists())
        for path in (self.cursor_mcp, self.agy_mcp):
            self.assertEqual(json.loads(path.read_text()), original)
        self.sync()

    def test_mcp_conflict_needs_adoption(self):
        self.ok("select", "--only", "memory")
        for tool, path in (("cursor", self.cursor_mcp), ("antigravity", self.agy_mcp)):
            with self.subTest(tool=tool):
                path.parent.mkdir(parents=True)
                original = '{"mcpServers":{"memory":{"command":"mine"}}}'
                path.write_text(original)
                result = self.run_cli("sync", "--targets", tool)
                self.assertEqual(result.returncode, 1)
                self.assertIn(f"CONFLICT  {tool}:memory", result.stdout)
                self.assertEqual(path.read_text(), original)
                self.assertIn(f"adopt     {tool}:memory", self.sync(tool, "--adopt"))
                self.assertEqual(json.loads(path.read_text())["mcpServers"]["memory"]["command"], "python3")

    def test_preexisting_plugin_is_left_alone(self):
        self.plugin.mkdir(parents=True)
        mine = self.plugin / "plugin.json"
        mine.write_text("{}")
        result = self.run_cli("sync", "--targets", "cursor", "--adopt")
        self.assertEqual(result.returncode, 1)
        self.assertIn("CONFLICT", result.stdout)
        self.assertEqual(list(self.plugin.iterdir()), [mine])
        self.assertEqual(mine.read_text(), "{}")

    def test_bad_json_does_not_lose_managed_servers(self):
        self.ok("select", "--only", "memory")
        self.sync()
        for tool, path, bad in (("cursor", self.cursor_mcp, "{"), ("antigravity", self.agy_mcp, '{"mcpServers":[]}')):
            path.write_text(bad)
            result = self.run_cli("sync", "--targets", tool)
            self.assertEqual(result.returncode, 1)
            self.assertIn(str(path), result.stdout)
            self.assertEqual(path.read_text(), bad)
            self.assertEqual(self.m.load_manifest()["mcp"][tool], ["memory"])

    def test_default_sync_upgrades_manifest_and_doctor_checks_native_files(self):
        self.ok("select", "--only", "eng-review")
        state = self.m.state_file()
        state.parent.mkdir(parents=True)
        state.write_text('{"mcp": {"claude": [], "codex": [], "opencode": []}}')
        self.ok("sync")
        self.assertTrue(self.rule.is_file())
        self.assertTrue(self.instructions.is_file())
        self.ok("select", "--add", "memory")
        self.sync()
        self.rule.write_text("outdated")
        self.agy_mcp.write_text("{}")
        tools = self.tmp / "tools"
        tools.mkdir()
        for cli in ("git", "cursor-agent", "agy"):
            (tools / cli).symlink_to(shutil.which("git"))
        check = self.run_cli("doctor", path=str(tools))
        self.assertEqual(check.returncode, 1)
        self.assertIn("ok   cursor-agent CLI", check.stdout)
        self.assertIn("ok   agy CLI", check.stdout)
        self.assertIn("Cursor plugin missing or out of date", check.stdout)
        self.assertIn("MCP server memory out of date for antigravity", check.stdout)

    def test_doctor_flags_enterprise_policy_before_suggesting_login(self):
        self.ok("select", "--only", "postgres,context7")
        self.sync()
        tools = self.tmp / "tools"
        tools.mkdir()
        (tools / "git").symlink_to(shutil.which("git"))
        for name, msg in (("agy", "Signed in as private (Google Cloud / Enterprise, project: example)"),
                          ("psql", "psql 16.0")):
            cli = tools / name
            cli.write_text(f"#!{sys.executable}\nprint({msg!r})\n")
            cli.chmod(0o755)
        log = self.home / ".gemini/antigravity-cli/cli.log"
        log.parent.mkdir(parents=True)
        prefix = "I1214 12:00:01.123456   100 businessaicode.go:1051] Fetched BAIC FetchConfigResponse: "
        log.write_text(prefix + "admin_controls:{agent_controls:{} mcp_controls:{}} private\n")
        blocked = self.run_cli("doctor", path=str(tools))
        self.assertIn("FIX  The last Gemini Enterprise policy", blocked.stdout)
        self.assertNotIn("antigravity:context7: open", blocked.stdout)
        self.assertNotIn("private", blocked.stdout.replace(str(self.tmp), ""))
        with log.open("a") as f:
            f.write(prefix + "admin_controls:{mcp_controls:{mcp_enabled:true}}\n")
        enabled = self.run_cli("doctor", path=str(tools))
        self.assertNotIn("FIX  The last Gemini Enterprise policy", enabled.stdout)
        self.assertIn("antigravity:context7: open", enabled.stdout)

    def test_missing_stale_or_unrelated_logs_do_not_flag_enterprise_policy(self):
        log = self.home / ".gemini/antigravity-cli/cli.log"
        log.parent.mkdir(parents=True)
        with patch("subprocess.run") as run:
            self.assertFalse(self.m.antigravity_mcp_blocked())
            log.write_text("User wrote admin_controls:{mcp_controls:{}}")
            self.assertFalse(self.m.antigravity_mcp_blocked())
            log.write_text("I1214 12:00:01.123456 100 businessaicode.go:10] "
                           "Fetched BAIC FetchConfigResponse: admin_controls:{mcp_controls:{}}")
            os.utime(log, (1, 1))
            self.assertFalse(self.m.antigravity_mcp_blocked())
            run.assert_not_called()
            os.utime(log)
            run.return_value.returncode = 0
            run.return_value.stdout = b"Signed in with a personal Google account"
            self.assertFalse(self.m.antigravity_mcp_blocked())

    def test_per_tool_overrides_and_environment_references(self):
        local = {"command": "example", "env_from": ["KEY"], "cwd": "/project",
                 "env": {"MODE": "dev"}, "antigravity": {"timeoutSeconds": 30}}
        remote = {"url": "https://example.org", "headers_from_env": {"X-Key": "KEY"},
                  "bearer_token_env": "TOKEN", "cursor": {"url": "https://example.org/cursor"}}
        with patch.dict(os.environ, KEY="secret", TOKEN="secret"):
            a = self.m.mcp_antigravity(local)
            self.assertEqual(a["env"], {"MODE": "dev"})
            self.assertEqual(a["timeoutSeconds"], 30)
            self.assertEqual(self.m.mcp_cursor(local)["env"]["KEY"], "${env:KEY}")
            c = self.m.mcp_cursor(remote)
            self.assertEqual(c["url"], remote["cursor"]["url"])
            self.assertEqual(c["headers"], {"X-Key": "${env:KEY}", "Authorization": "Bearer ${env:TOKEN}"})
            self.assertTrue(self.m.mcp_skip_reason("antigravity", remote))
            self.assertTrue(self.m.mcp_skip_reason("cursor", {**local, "enabled": False}))
            self.assertTrue(self.m.mcp_antigravity({**local, "enabled": False})["disabled"])
