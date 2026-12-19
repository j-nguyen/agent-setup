"""Selection tests: which skills, subagents and MCP servers get installed.

Everything runs with HOME, CODEX_HOME and XDG_* in a temp dir. The real home is never touched.
"""
import json
import shutil
import stat
import sys
import unittest
from pathlib import Path
from unittest import mock

import test_instructions_block as base

FAKE_CLAUDE = """#!{python}
import json, os, sys
path = os.path.join(os.environ["CLAUDE_CONFIG_DIR"], ".claude.json")
try:
    data = json.load(open(path))
except FileNotFoundError:
    data = {{}}
servers = data.setdefault("mcpServers", {{}})
args = sys.argv[1:]
if args[:2] == ["mcp", "add-json"]:
    servers[args[4]] = json.loads(args[5])
elif args[:2] == ["mcp", "remove"]:
    servers.pop(args[4], None)
elif args[:2] == ["mcp", "get"]:
    print("Status: connected")
json.dump(data, open(path, "w"))
"""

TARGETS = ("--targets", "codex,opencode")


class SelectionCase(base.TempHomeCase):
    def agents_dir(self):
        return Path(self.env["CODEX_HOME"]) / "agents"

    def skills_dir(self):
        return Path(self.env["HOME"]) / ".agents" / "skills"

    def config_file(self):
        return Path(self.env["XDG_CONFIG_HOME"]) / "agent-setup" / "config.json"

    def config(self):
        return json.loads(self.config_file().read_text())

    def codex_config(self):
        return (Path(self.env["CODEX_HOME"]) / "config.toml").read_text()

    def instructions(self):
        return (Path(self.env["CODEX_HOME"]) / "AGENTS.md").read_text()

    def ok(self, *args):
        r = self.run_cli(*args)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r

    def installed_skills(self):
        return sorted(p.name for p in self.skills_dir().iterdir()) if self.skills_dir().exists() else []

    def installed_agents(self):
        return sorted(p.stem for p in self.agents_dir().iterdir()) if self.agents_dir().exists() else []


class CoreTests(SelectionCase):
    def load(self):
        skills, agents, servers = self.m.load_skills(), self.m.load_agents(), self.m.load_mcp()
        return skills, agents, servers, self.m.catalog(skills, agents, servers)

    def test_requires_file_lists_the_skill_links(self):
        requires = self.m.load_requires()
        self.assertEqual(len(requires), 7)
        self.assertEqual(requires["skills/eng-review"], ["agents/code-reviewer", "agents/finding-verifier"])
        self.m.validate_requires(requires, self.load()[3])

    def test_catalog_leaves_out_optional_servers(self):
        self.config_file().parent.mkdir(parents=True)
        self.config_file().write_text(json.dumps({"trackers": ["linear"]}))
        _, _, servers, cat = self.load()
        self.assertIn("linear", [s["name"] for s in servers])
        self.assertNotIn("linear", cat["mcp"])

    def test_no_selection_means_everything_and_nothing_new(self):
        cat = self.load()[3]
        eff, notes = self.m.effective_selection({}, cat)
        self.assertEqual(eff, {k: set(v) for k, v in cat.items()})
        self.assertEqual(notes, [])
        self.assertEqual(self.m.new_items({}, cat), {"skills": [], "agents": [], "mcp": []})

    def test_closure_adds_required_agents_with_notes(self):
        cat = self.load()[3]
        cfg = {"selection": self.m.selection_maps(cat, {"skills/eng-review"})}
        eff, notes = self.m.effective_selection(cfg, cat)
        self.assertEqual(eff["skills"], {"eng-review"})
        self.assertEqual(eff["agents"], {"code-reviewer", "finding-verifier"})
        self.assertEqual(eff["mcp"], set())
        self.assertIn("also installs agents/code-reviewer (needed by skills/eng-review)", notes)
        self.assertTrue(cfg["selection"]["agents"]["code-reviewer"] is False)

    def test_unknown_names_in_the_config_are_ignored(self):
        cat = self.load()[3]
        cfg = {"selection": {"skills": {"gone": True}, "agents": {}, "mcp": {}}}
        eff, _ = self.m.effective_selection(cfg, cat)
        self.assertEqual(eff, {"skills": set(), "agents": set(), "mcp": set()})

    def test_new_items_are_those_the_choice_does_not_mention(self):
        cat = self.load()[3]
        maps = self.m.selection_maps(cat, set())
        del maps["skills"]["eng-discover"]
        new = self.m.new_items({"selection": maps}, cat)
        self.assertEqual(new, {"skills": ["eng-discover"], "agents": [], "mcp": []})

    def test_old_skill_names_migrate_in_a_saved_selection(self):
        cat = self.load()[3]
        cfg = {"selection": {"skills": {"plan-architecture": True, "review-changes": False,
                                        "debug-ticket": True, "implement-plan": True,
                                        "eng-implement": False}, "agents": {}, "mcp": {}}}
        sel = self.m.saved_selection(cfg)
        self.assertEqual(sel["skills"], {"eng-plan": True, "eng-check-plan": True, "eng-verify": True,
                                         "eng-review": False, "eng-discover": True,
                                         "eng-implement": False})  # an existing new key wins
        # The rewrite is in place, so the next config save keeps it.
        self.assertIs(cfg["selection"]["skills"], sel["skills"])
        self.assertNotIn("plan-architecture", cfg["selection"]["skills"])
        self.assertEqual(self.m.new_items(cfg, cat)["skills"],
                         [n for n in cat["skills"] if n not in sel["skills"]])

    def test_eng_handoff_migrates_to_eng_pr_handoff(self):
        cfg = {"selection": {"skills": {"eng-handoff": True}, "agents": {}, "mcp": {}}}
        sel = self.m.saved_selection(cfg)
        self.assertEqual(sel["skills"], {"eng-pr-handoff": True})
        self.assertEqual(self.m.resolve_items(["eng-handoff"], {"skills": ["eng-pr-handoff"], "agents": [], "mcp": []}),
                         [("skills", "eng-pr-handoff")])

    def test_migrated_selection_leaves_no_old_name_new(self):
        cat = {"skills": ["eng-plan", "eng-check-plan", "eng-verify", "eng-review"],
               "agents": [], "mcp": []}
        cfg = {"selection": {"skills": {"plan-architecture": True, "review-changes": True},
                             "agents": {}, "mcp": {}}}
        self.assertEqual(self.m.new_items(cfg, cat), {"skills": [], "agents": [], "mcp": []})

    def test_old_skill_names_alias_on_the_command_line(self):
        cat = {"skills": ["eng-review", "eng-plan", "eng-check-plan", "eng-verify"],
               "agents": [], "mcp": []}
        self.assertEqual(self.m.resolve_items(["review-changes"], cat), [("skills", "eng-review")])
        self.assertEqual(self.m.resolve_items(["skills/plan-architecture"], cat),
                         [("skills", "eng-plan"), ("skills", "eng-check-plan"), ("skills", "eng-verify")])
        with self.assertRaisesRegex(ValueError, "unknown item"):
            self.m.resolve_items(["agents/review-changes"], cat)

    def test_load_comment_renders_an_absolute_read_instruction(self):
        src = self.m.REPO / "agents" / "x.md"
        spec = self.m.REPO / "skills" / "eng-review" / "references" / "01-spec.md"
        for path in ("skills/eng-review/references/01-spec.md", "{repo}/skills/eng-review/references/01-spec.md"):
            out = self.m.expand_includes(f"a\n<!-- load: {path} -->\nb", src)
            self.assertEqual(out, f"a\nBefore Pass 1, read `{spec}`.\nb")
        self.assertTrue(spec.is_file())
        with self.assertRaisesRegex(ValueError, "must be a file inside the repo"):
            self.m.expand_includes("<!-- load: skills/nope.md -->", src)

    def test_filter_keeps_optional_servers(self):
        self.config_file().parent.mkdir(parents=True)
        self.config_file().write_text(json.dumps({"trackers": ["linear"]}))
        skills, agents, servers, cat = self.load()
        eff = {"skills": set(), "agents": set(), "mcp": set()}
        _, _, kept = self.m.filter_sources(skills, agents, servers, eff)
        self.assertEqual([s["name"] for s in kept], ["linear"])

    def test_ambiguous_bare_name_errors(self):
        cat = {"skills": ["both", "only-skill"], "agents": ["both"], "mcp": []}
        with self.assertRaisesRegex(ValueError, "ambiguous name 'both'"):
            self.m.resolve_items(["both"], cat)
        self.assertEqual(self.m.resolve_items(["agents/both", "only-skill"], cat),
                         [("agents", "both"), ("skills", "only-skill")])
        with self.assertRaisesRegex(ValueError, "unknown item"):
            self.m.resolve_items(["nope"], cat)

    def test_validate_rejects_unknown_requires_names(self):
        bad = self.tmp / "requires.json"
        for content in ({"skills/eng-review": ["agents/nope"]}, {"skills/nope": ["agents/architect"]},
                        {"eng-review": ["agents/architect"]}):
            bad.write_text(json.dumps(content))
            self.m.REQUIRES_FILE = bad
            with self.assertRaisesRegex(ValueError, "requires.json: unknown item"):
                self.m.cmd_validate(None)

    def test_validate_cli_passes_on_the_repo(self):
        self.assertIn("ok:", self.ok("validate").stdout)


class SyncTests(SelectionCase):
    def test_no_selection_installs_everything_and_never_prompts(self):
        r = self.ok("sync", *TARGETS)
        self.assertNotIn("New items", r.stdout)
        self.assertNotIn("also installs", r.stdout)
        self.assertEqual(self.installed_skills(), sorted(n for n, _ in self.m.load_skills()))
        self.assertEqual(self.installed_agents(), sorted(a["name"] for a in self.m.load_agents()))
        self.assertIn("memory block", self.ok("sync", "--dry-run", *TARGETS).stdout)
        self.assertIn("agent-setup memory", self.instructions())
        self.assertIn("agent-setup devservers", self.instructions())
        self.assertFalse(self.config_file().exists())

    def test_only_installs_the_skill_and_its_agents(self):
        self.ok("select", "--only", "eng-review")
        r = self.ok("sync", *TARGETS)
        self.assertIn("also installs agents/code-reviewer (needed by skills/eng-review)", r.stdout)
        self.assertEqual(self.installed_skills(), ["eng-review"])
        self.assertEqual(self.installed_agents(), ["code-reviewer", "finding-verifier"])
        self.assertNotIn("memory", self.codex_config() if (Path(self.env["CODEX_HOME"]) / "config.toml").exists()
                         else "")
        # No MCP server is selected, so only the always-on git block is installed.
        self.assertEqual(self.instructions(), self.m.load_instruction_block("git") + "\n")
        self.assertFalse(self.config()["selection"]["agents"]["code-reviewer"])

    def test_deselecting_removes_only_what_was_installed_for_it(self):
        self.ok("sync", *TARGETS)
        foreign = self.skills_dir() / "someone-elses-skill"
        foreign.mkdir()
        self.ok("select", "--skip", "record-feature,browser-recorder,codegraph")
        r = self.ok("sync", *TARGETS)
        self.assertIn("remove", r.stdout)
        self.assertNotIn("record-feature", self.installed_skills())
        self.assertNotIn("browser-recorder", self.installed_agents())
        self.assertIn("eng-review", self.installed_skills())
        self.assertIn("someone-elses-skill", self.installed_skills())
        self.assertNotIn("codegraph", self.codex_config())
        self.assertIn("memory", self.codex_config())
        opencode = json.loads((Path(self.env["XDG_CONFIG_HOME"]) / "opencode" / "opencode.json").read_text())
        self.assertNotIn("codegraph", opencode["mcp"]["servers"])
        self.assertIn("memory", opencode["mcp"]["servers"])

    def test_deselecting_memory_removes_only_the_memory_block(self):
        self.ok("sync", *TARGETS)
        before = self.instructions()
        self.assertIn("agent-setup memory", before)
        self.ok("select", "--skip", "memory")
        r = self.ok("sync", *TARGETS)
        after = self.instructions()
        self.assertIn("remove", r.stdout)
        self.assertNotIn("agent-setup memory", after)
        self.assertIn("agent-setup devservers", after)
        self.assertEqual(after, self.m.without_block(before, Path("x"), "memory"))

    def test_deselecting_every_server_removes_both_blocks(self):
        self.ok("sync", *TARGETS)
        self.ok("select", "--skip", "memory,devservers")
        self.ok("sync", *TARGETS)
        after = self.instructions()
        self.assertNotIn("agent-setup memory", after)
        self.assertNotIn("agent-setup devservers", after)
        self.assertIn("agent-setup git", after)  # not tied to a server, so it stays

    def test_new_items_are_skipped_with_yes_and_without_a_tty(self):
        self.ok("select", "--only", "eng-review")
        cfg = self.config()
        del cfg["selection"]["skills"]["eng-discover"]
        self.config_file().write_text(json.dumps(cfg))
        for extra in (("--yes",), ()):  # run_cli has no TTY, so both skip
            r = self.ok("sync", *extra, *TARGETS)
            self.assertIn("skipped   skills/eng-discover", r.stdout)
            self.assertIn("select --add skills/eng-discover", r.stdout)
            self.assertEqual(self.config(), cfg)
            self.assertNotIn("eng-discover", self.installed_skills())

    def test_dry_run_lists_new_items_and_never_asks(self):
        self.ok("select", "--only", "eng-review")
        cfg = self.config()
        del cfg["selection"]["skills"]["eng-discover"]
        self.config_file().write_text(json.dumps(cfg))
        r = self.ok("sync", "--dry-run", *TARGETS)
        self.assertIn("new (not selected)  skills/eng-discover", r.stdout)
        self.assertEqual(self.config(), cfg)
        new = {"skills": ["eng-discover"], "agents": [], "mcp": []}
        with mock.patch.object(self.m, "is_interactive", return_value=True), \
                mock.patch("builtins.input", side_effect=AssertionError("must not ask")):
            self.assertEqual(self.m.resolve_new_items(cfg, new, {}, dry=True, yes=False), cfg)

    def test_interactive_answers_are_recorded(self):
        cat = {"skills": ["a", "b"], "agents": [], "mcp": []}
        new = {"skills": ["a", "b"], "agents": [], "mcp": []}
        for answer, expect in (("y", (True, True)), ("", (False, False)), ("n", (False, False)),
                               ("2", (False, True)), ("skills/a", (True, False))):
            cfg = {"selection": {"skills": {}, "agents": {}, "mcp": {}}}
            with mock.patch.object(self.m, "is_interactive", return_value=True), \
                    mock.patch("builtins.input", return_value=answer):
                out = self.m.resolve_new_items(cfg, new, cat, dry=False, yes=False)
            self.assertEqual((out["selection"]["skills"]["a"], out["selection"]["skills"]["b"]), expect, answer)
            self.assertEqual(self.config()["selection"]["skills"], out["selection"]["skills"])

    def test_interactive_eof_records_nothing(self):
        cfg = {"selection": {"skills": {}, "agents": {}, "mcp": {}}}
        new = {"skills": ["a"], "agents": [], "mcp": []}
        with mock.patch.object(self.m, "is_interactive", return_value=True), \
                mock.patch("builtins.input", side_effect=EOFError):
            self.assertEqual(self.m.resolve_new_items(cfg, new, {}, dry=False, yes=False), cfg)
        self.assertFalse(self.config_file().exists())


class SelectCommandTests(SelectionCase):
    def maps(self):
        return self.config()["selection"]

    def test_only_and_skip_and_all(self):
        self.ok("select", "--only", "memory,architect")
        maps = self.maps()
        self.assertEqual([n for n, v in maps["mcp"].items() if v], ["memory"])
        self.assertEqual([n for n, v in maps["agents"].items() if v], ["architect"])
        self.assertFalse(any(maps["skills"].values()))
        self.ok("select", "--skip", "skills/eng-discover")
        maps = self.maps()
        self.assertFalse(maps["skills"]["eng-discover"])
        self.assertTrue(maps["skills"]["eng-review"])
        self.ok("select", "--all")
        self.assertTrue(all(all(v.values()) for v in self.maps().values()))

    def test_add_and_remove_change_the_saved_choice(self):
        self.ok("select", "--only", "memory")
        self.ok("select", "--add", "eng-review,devservers")
        maps = self.maps()
        self.assertTrue(maps["skills"]["eng-review"])
        self.assertTrue(maps["mcp"]["devservers"])
        self.ok("select", "--remove", "memory")
        self.assertFalse(self.maps()["mcp"]["memory"])
        self.assertTrue(self.maps()["mcp"]["devservers"])

    def test_remove_without_a_saved_choice_starts_from_everything(self):
        self.ok("select", "--remove", "record-feature")
        maps = self.maps()
        self.assertFalse(maps["skills"]["record-feature"])
        self.assertTrue(maps["skills"]["eng-review"])

    def write_legacy_only(self, *names):
        """A saved choice from before the skill links were removed: no selection_version."""
        cat = self.m.catalog(self.m.load_skills(), self.m.load_agents(), self.m.load_mcp())
        maps = self.m.selection_maps(cat, {f"skills/{n}" for n in names})
        self.config_file().parent.mkdir(parents=True, exist_ok=True)
        self.config_file().write_text(json.dumps({"selection": maps}))

    def test_legacy_selection_keeps_former_skill_links_once(self):
        self.write_legacy_only("eng-plan", "eng-implement")
        r = self.ok("sync", *TARGETS)
        self.assertIn("Kept eng-check-plan, eng-discover", r.stdout)
        self.assertEqual(self.installed_skills(),
                         ["eng-check-plan", "eng-discover", "eng-implement", "eng-plan"])
        self.assertTrue({"architect", "implementer", "plan-critic", "debugger", "feasibility-scout"}
                        <= set(self.installed_agents()))
        self.assertEqual(self.config()["selection_version"], 1)
        # Runs once: a later explicit removal sticks and prints nothing more.
        r = self.ok("select", "--remove", "eng-check-plan")
        self.assertNotIn("Kept", r.stdout)
        self.ok("sync", *TARGETS)
        self.assertNotIn("eng-check-plan", self.installed_skills())
        self.assertIn("eng-discover", self.installed_skills())

    def test_read_only_commands_do_not_write_the_config(self):
        self.write_legacy_only("eng-plan", "eng-implement")
        before = self.config_file().read_text()
        r = self.ok("sync", "--dry-run", *TARGETS)
        self.assertIn("Would keep eng-check-plan, eng-discover", r.stdout)
        self.assertNotIn("Kept", r.stdout)
        self.assertIn("eng-check-plan", r.stdout)
        for cmd in (("select",), ("status",), ("validate",)):
            self.run_cli(*cmd)
        self.assertEqual(self.config_file().read_text(), before)

    def test_real_sync_and_select_persist_the_stamp(self):
        self.write_legacy_only("eng-plan", "eng-implement")
        self.ok("sync", *TARGETS)
        cfg = self.config()
        self.assertEqual(cfg["selection_version"], 1)
        self.assertTrue(cfg["selection"]["skills"]["eng-check-plan"])
        self.assertNotIn("_pending_migration", cfg)
        self.write_legacy_only("eng-plan")
        r = self.ok("select", "--remove", "eng-discover")
        self.assertIn("Kept eng-discover, eng-check-plan", r.stdout)
        cfg = self.config()
        self.assertEqual(cfg["selection_version"], 1)
        self.assertFalse(cfg["selection"]["skills"]["eng-discover"])
        self.assertNotIn("_pending_migration", cfg)

    def test_legacy_selection_follows_former_links_transitively(self):
        self.write_legacy_only("eng-verify")
        self.ok("sync", *TARGETS)
        self.assertEqual(self.installed_skills(), ["eng-check-plan", "eng-implement", "eng-verify"])

    def test_no_saved_selection_is_left_alone_by_the_migration(self):
        self.ok("sync", *TARGETS)
        self.assertFalse(self.config_file().exists() and "selection" in self.config())
        self.ok("select", "--only", "eng-plan")
        self.ok("sync", *TARGETS)
        self.assertEqual(self.installed_skills(), ["eng-plan"])

    def test_bad_names_and_exclusive_flags_fail(self):
        r = self.run_cli("select", "--only", "nope")
        self.assertEqual(r.returncode, 1)
        self.assertIn("unknown item: nope", r.stderr)
        self.assertFalse(self.config_file().exists())
        self.assertEqual(self.run_cli("select", "--only", "memory", "--all").returncode, 2)

    def test_trackers_set_keeps_the_selection_and_select_keeps_trackers(self):
        self.ok("trackers", "--set", "github")
        self.ok("select", "--only", "memory")
        self.assertEqual(self.config()["trackers"], ["github"])
        self.ok("trackers", "--set", "linear")
        cfg = self.config()
        self.assertEqual(cfg["trackers"], ["linear"])
        self.assertTrue(cfg["selection"]["mcp"]["memory"])

    def test_show_current_choice(self):
        self.assertIn("No saved choice", self.ok("select").stdout)
        self.ok("select", "--only", "eng-review")
        out = self.ok("select").stdout
        self.assertIn("[x] skills/eng-review", out)
        self.assertIn("[+] agents/code-reviewer", out)
        self.assertIn("[ ] skills/eng-discover", out)

    def test_ask_checklist_toggles_and_saves(self):
        cat = self.m.catalog(self.m.load_skills(), self.m.load_agents(), self.m.load_mcp())
        desc = {}
        answers = iter(["none", "skills/eng-review, memory", "bogus", ""])
        with mock.patch("builtins.input", side_effect=lambda _p: next(answers)):
            chosen = self.m.ask_selection({}, cat, desc, self.m.load_requires())
        self.assertEqual(chosen, {"skills/eng-review", "mcp/memory"})

    def test_ask_checklist_eof_keeps_the_saved_choice(self):
        cat = self.m.catalog(self.m.load_skills(), self.m.load_agents(), self.m.load_mcp())
        with mock.patch("builtins.input", side_effect=EOFError):
            self.assertIsNone(self.m.ask_selection({}, cat, {}, {}))
        r = self.run_cli("select", "--ask")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(self.config_file().exists())

    def test_checklist_numbers_follow_the_printed_order(self):
        cat = {"skills": ["s"], "agents": ["a"], "mcp": ["m"]}
        answers = iter(["none", "2", ""])
        with mock.patch("builtins.input", side_effect=lambda _p: next(answers)):
            chosen = self.m.ask_selection({}, cat, {}, {})
        self.assertEqual(chosen, {"agents/a"})


class DoctorStatusTests(SelectionCase):
    def setUp(self):
        super().setUp()
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        (self.bin / "git").symlink_to(shutil.which("git"))
        fake = self.bin / "claude"
        fake.write_text(FAKE_CLAUDE.format(python=sys.executable))
        fake.chmod(fake.stat().st_mode | stat.S_IEXEC)

    def test_doctor_is_clean_after_a_partial_sync(self):
        self.ok("select", "--only", "eng-review,memory")
        r = self.run_cli("sync", extra_env=None, path=str(self.bin))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        r = self.run_cli("doctor", path=str(self.bin))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("All good.", r.stdout)
        self.assertIn("info also installs agents/code-reviewer", r.stdout)
        self.assertNotIn("FIX", r.stdout)

    def test_doctor_flags_a_selected_item_that_is_not_installed(self):
        self.ok("select", "--only", "eng-review")
        self.run_cli("sync", path=str(self.bin))
        self.ok("select", "--add", "eng-discover")
        r = self.run_cli("doctor", path=str(self.bin))
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("skill eng-discover not linked", r.stdout)

    def fake_psql(self, version: str) -> None:
        f = self.bin / "psql"
        f.write_text(f"#!{sys.executable}\nprint('psql (PostgreSQL) {version}')\n")
        f.chmod(f.stat().st_mode | stat.S_IEXEC)

    def doctor_with(self, only: str):
        self.ok("select", "--only", only)
        self.run_cli("sync", path=str(self.bin))
        return self.run_cli("doctor", path=str(self.bin))

    def test_doctor_fails_when_postgres_is_chosen_without_psql(self):
        r = self.doctor_with("eng-review,postgres")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("FIX  psql not on PATH", r.stdout)

    def test_doctor_fails_on_psql_older_than_12(self):
        self.fake_psql("11.2")
        r = self.doctor_with("eng-review,postgres")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("version 12 or newer needed", r.stdout)

    def test_doctor_accepts_psql_12_or_newer(self):
        self.fake_psql("16.4")
        r = self.doctor_with("eng-review,postgres")
        self.assertIn("ok   psql:", r.stdout)
        self.assertNotIn("FIX", r.stdout)

    def test_doctor_skips_psql_without_postgres(self):
        r = self.doctor_with("eng-review")
        self.assertNotIn("psql", r.stdout)

    def test_sign_in_check_lists_only_remote_servers(self):
        r = self.doctor_with("memory,context7")
        self.assertIn("claude:context7", r.stdout)
        self.assertNotIn("claude:memory", r.stdout)

    def test_status_lists_unselected_items(self):
        self.ok("select", "--only", "eng-review")
        out = self.ok("status").stdout
        self.assertIn("not selected:", out)
        self.assertIn("skills/eng-discover", out)
        self.assertIn("also installs agents/code-reviewer", out)
        self.assertIn("skills:    eng-review", out)


if __name__ == "__main__":
    unittest.main()
