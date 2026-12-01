"""Tests for mcp/servers/memory.py (unit, stdio and import-claude). Standard library only."""
import contextlib
import importlib.machinery
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SERVER = Path(__file__).resolve().parent.parent / "mcp" / "servers" / "memory.py"
spec = importlib.util.spec_from_file_location("memory_server", SERVER)
mem = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mem)


def git(cwd, *args):
    subprocess.run(["git", "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false", *args], cwd=cwd, check=True, capture_output=True,
                   timeout=30, stdin=subprocess.DEVNULL,
                   env={**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                        "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"})


class StoreTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name).resolve()
        self.store = self.tmp / "store"
        self._old = os.environ.get("AGENT_MEMORY_DIR")
        os.environ["AGENT_MEMORY_DIR"] = str(self.store)
        self.proj = self.tmp / "proj"
        self.proj.mkdir()

    def tearDown(self):
        if self._old is None:
            os.environ.pop("AGENT_MEMORY_DIR", None)
        else:
            os.environ["AGENT_MEMORY_DIR"] = self._old
        self._tmp.cleanup()

    def save(self, name="a-fact", typ="feedback", **kw):
        args = {"name": name, "description": "desc " + name, "type": typ, "body": "body of " + name,
                "project_path": str(self.proj)}
        args.update(kw)
        return mem.tool_save(args)


class ToolTests(StoreTestCase):
    def revision(self, name: str) -> str:
        return mem.read_memory(mem.scope_dir("project", str(self.proj)) / f"{name}.md", "project").revision

    def test_update_and_forget_need_a_revision(self):
        self.save("alpha")
        args = {"name": "alpha", "scope": "project", "project_path": str(self.proj)}
        for write in (mem.tool_update, mem.tool_forget):
            with self.assertRaises(mem.ToolError) as cm:
                write({**args, "body": "x"})
            self.assertIn("revision", str(cm.exception))
        self.assertIn("alpha", mem.tool_search({"project_path": str(self.proj)}))

    def test_round_trip(self):
        self.save("alpha", "feedback", body="Prefer tabs")
        out = mem.tool_search({"query": "tabs", "project_path": str(self.proj)})
        self.assertIn("alpha", out)
        self.assertIn("Prefer tabs", out)
        mem.tool_update({"name": "alpha", "scope": "project", "body": "Prefer spaces",
                         "project_path": str(self.proj), "revision": self.revision("alpha")})
        out = mem.tool_search({"query": "spaces", "project_path": str(self.proj)})
        self.assertIn("Prefer spaces", out)
        mem.tool_forget({"name": "alpha", "scope": "project", "project_path": str(self.proj),
                         "revision": self.revision("alpha")})
        self.assertTrue(mem.tool_search({"project_path": str(self.proj)}).endswith("\nNo memories yet."))

    def test_update_keeps_created_and_other_fields(self):
        self.save("alpha")
        path = mem.scope_dir("project", str(self.proj)) / "alpha.md"
        before = mem.read_memory(path, "project")
        mem.tool_update({"name": "alpha", "scope": "project", "description": "new",
                         "project_path": str(self.proj), "revision": before.revision})
        after = mem.read_memory(path, "project")
        self.assertEqual(after.created, before.created)
        self.assertEqual(after.body, before.body)
        self.assertEqual(after.description, "new")

    def test_empty_query_lists_both_scopes(self):
        self.save("who-i-am", "user")
        self.save("repo-rule", "project")
        out = mem.tool_search({"project_path": str(self.proj)})
        self.assertIn("who-i-am [global, user, updated ", out)
        self.assertIn("repo-rule [project, project, updated ", out)

    def test_other_project_not_listed(self):
        self.save("repo-rule", "project")
        other = self.tmp / "other"
        other.mkdir()
        self.assertNotIn("repo-rule", mem.tool_search({"project_path": str(other)}))

    def test_ranking_name_over_description_over_body(self):
        self.save("zzz-one", description="nothing", body="widget")
        self.save("zzz-two", description="widget", body="nothing")
        self.save("widget", description="nothing", body="nothing")
        out = mem.tool_search({"query": "widget", "project_path": str(self.proj), "compact": False})
        order = [out.index("## widget"), out.index("## zzz-two"), out.index("## zzz-one")]
        self.assertEqual(order, sorted(order))

    def test_query_returns_at_most_ten(self):
        for i in range(12):
            self.save(f"fact-{i}", body="needle")
        out = mem.tool_search({"query": "needle", "project_path": str(self.proj), "compact": False})
        self.assertEqual(out.count("\n## "), 10)

    def test_compact_search_and_exact_lookup(self):
        body = "Beginning. " * 100 + "needle here " + "End. " * 100
        self.save("alpha", body=body)
        self.save("alpha", scope="global", body="A global needle")
        args = {"project_path": str(self.proj)}
        hits = mem.tool_search({**args, "query": "needle", "compact": True})
        self.assertIn("alpha [project, feedback, updated ", hits)
        self.assertIn("alpha [global, feedback, updated ", hits)
        self.assertIn("needle here", hits)
        self.assertLess(len(hits), 500)
        note = mem.tool_get({**args, "name": "alpha", "scope": "project"})
        self.assertIn(body.rstrip(), note)
        self.assertNotIn("A global needle", note)

    def test_stale_revision_cannot_update_or_forget_a_note(self):
        self.save("alpha", scope="global")
        args = {"name": "alpha", "scope": "global"}
        note = mem.tool_get(args)
        revision = note.split("Revision: ", 1)[1].splitlines()[0]
        mem.tool_update({**args, "revision": revision, "body": "new body"})
        for write in (mem.tool_update, mem.tool_forget):
            with self.assertRaisesRegex(mem.ToolError, "changed since it was read"):
                write({**args, "revision": revision})
        note = mem.tool_get(args)
        self.assertIn("new body", note)
        current = note.split("Revision: ", 1)[1].splitlines()[0]
        mem.tool_forget({**args, "revision": current})
        with self.assertRaisesRegex(mem.ToolError, "not found"):
            mem.tool_get(args)

    def test_scope_default(self):
        self.save("u", "user")
        self.save("f", "feedback")
        self.assertTrue((self.store / "global" / "u.md").is_file())
        self.assertTrue((mem.scope_dir("project", str(self.proj)) / "f.md").is_file())

    def test_explicit_scope_overrides_default(self):
        self.save("u", "user", scope="project")
        self.assertTrue((mem.scope_dir("project", str(self.proj)) / "u.md").is_file())

    def test_bad_names_rejected(self):
        for bad in ("../x", "A", "a" * 65, "a--b", "", "a/b"):
            with self.assertRaises(mem.ToolError, msg=bad):
                self.save(bad)

    def test_max_length_name_ok(self):
        self.save("a" * 64)

    def test_bad_type_and_scope_rejected(self):
        with self.assertRaises(mem.ToolError):
            self.save("x", "bogus")
        with self.assertRaises(mem.ToolError):
            self.save("x", scope="elsewhere")

    def test_body_cap(self):
        self.save("ok", body="x" * mem.MAX_BODY_BYTES)
        with self.assertRaises(mem.ToolError):
            self.save("big", body="x" * (mem.MAX_BODY_BYTES + 1))

    def test_duplicate_save_fails(self):
        self.save("dup")
        with self.assertRaises(mem.ToolError) as cm:
            self.save("dup")
        self.assertIn("update", str(cm.exception))

    def test_update_and_forget_missing_fail(self):
        with self.assertRaises(mem.ToolError):
            mem.tool_update({"name": "nope", "scope": "global"})
        with self.assertRaises(mem.ToolError):
            mem.tool_forget({"name": "nope", "scope": "global"})

    def test_file_format(self):
        self.save("fmt", "reference", body="line1\nline2")
        text = (mem.scope_dir("project", str(self.proj)) / "fmt.md").read_text()
        self.assertTrue(text.startswith('---\nname: "fmt"\ndescription: "desc fmt"\ntype: "reference"\ncreated: "'))
        self.assertIn('\nupdated: "', text)
        self.assertTrue(text.endswith("---\n\nline1\nline2\n"))

    def test_store_dirs_are_0700(self):
        self.save("perm")
        self.assertEqual(self.store.stat().st_mode & 0o777, 0o700)
        self.assertEqual(mem.scope_dir("project", str(self.proj)).stat().st_mode & 0o777, 0o700)

    def test_no_temp_files_left(self):
        self.save("clean")
        names = [p.name for p in mem.scope_dir("project", str(self.proj)).iterdir()]
        self.assertEqual(sorted(names), [".root", "clean.md"])

    def test_malformed_file_skipped(self):
        self.save("good")
        d = mem.scope_dir("project", str(self.proj))
        (d / "bad.md").write_text("no frontmatter here")
        out = mem.tool_search({"project_path": str(self.proj)})
        self.assertIn("good", out)
        self.assertNotIn("bad", out.replace("body", ""))

    def test_hand_edit_visible_immediately(self):
        self.save("hand")
        path = mem.scope_dir("project", str(self.proj)) / "hand.md"
        path.write_text(path.read_text().replace("body of hand", "edited by hand"))
        self.assertIn("edited by hand", mem.tool_search({"query": "edited", "project_path": str(self.proj)}))


class SlugTests(unittest.TestCase):
    def test_slug_samples_from_all_platforms(self):
        cases = {
            "/home/jnguyen/Documents/Projects/agent-setup": "-home-jnguyen-Documents-Projects-agent-setup",
            "/Users/jo/code/my.app": "-Users-jo-code-my-app",
            "/mnt/c/Users/jo/proj_x": "-mnt-c-Users-jo-proj-x",
        }
        for path, slug in cases.items():
            self.assertEqual(mem.slugify_path(path), slug)


class ProjectKeyTests(StoreTestCase):
    def test_worktree_and_main_share_key(self):
        repo = self.tmp / "repo"
        repo.mkdir()
        git(repo, "init", "-q")
        git(repo, "commit", "-q", "--allow-empty", "-m", "init")
        wt = self.tmp / "repo-wt"
        git(repo, "worktree", "add", "-q", str(wt), "-b", "other")
        sub = repo / "sub"
        sub.mkdir()
        keys = {mem.project_key(str(p)) for p in (repo, wt, sub)}
        self.assertEqual(keys, {mem.slugify_path(str(repo))})

    def test_non_git_falls_back_to_path(self):
        plain = self.tmp / "plain"
        plain.mkdir()
        self.assertEqual(mem.project_key(str(plain)), mem.slugify_path(str(plain)))

    def test_missing_path_falls_back(self):
        gone = self.tmp / "does-not-exist"
        self.assertEqual(mem.project_key(str(gone)), mem.slugify_path(str(gone)))

    def test_no_project_path_uses_cwd(self):
        old = os.getcwd()
        plain = self.tmp / "cwdplain"
        plain.mkdir()
        os.chdir(plain)
        try:
            self.assertEqual(mem.project_key(None), mem.slugify_path(str(plain)))
        finally:
            os.chdir(old)


class StoreRootTests(unittest.TestCase):
    def test_precedence(self):
        keep = {k: os.environ.get(k) for k in ("AGENT_MEMORY_DIR", "XDG_DATA_HOME")}
        try:
            os.environ.pop("AGENT_MEMORY_DIR", None)
            os.environ["XDG_DATA_HOME"] = "/x/data"
            self.assertEqual(mem.store_root(), Path("/x/data/agent-memory"))
            os.environ["AGENT_MEMORY_DIR"] = "/x/mem"
            self.assertEqual(mem.store_root(), Path("/x/mem"))
            os.environ.pop("AGENT_MEMORY_DIR")
            os.environ.pop("XDG_DATA_HOME")
            self.assertEqual(mem.store_root(), Path.home() / ".local" / "share" / "agent-memory")
        finally:
            for k, v in keep.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v


class StdioTests(StoreTestCase):
    def run_server(self, *lines):
        r = subprocess.run([sys.executable, str(SERVER)], input="\n".join(lines) + "\n", capture_output=True,
                           text=True, timeout=30, env={**os.environ, "AGENT_MEMORY_DIR": str(self.store)})
        out = [json.loads(l) for l in r.stdout.splitlines()]  # raises if stdout has non-JSON
        return out, r.stderr

    def test_initialize_and_tools_list(self):
        out, _ = self.run_server(
            json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                        "params": {"protocolVersion": "2024-11-05"}}),
            json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
            json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}))
        self.assertEqual(len(out), 2)  # the notification got no reply
        self.assertEqual(out[0]["result"]["protocolVersion"], "2024-11-05")
        self.assertIn("search", out[0]["result"]["instructions"])
        tools = out[1]["result"]["tools"]
        self.assertEqual([t["name"] for t in tools], ["search", "get", "save", "update", "forget"])
        for t in tools:
            self.assertIn("project_path", t["inputSchema"]["properties"])

    def test_unsupported_version_gets_newest(self):
        out, _ = self.run_server(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                                             "params": {"protocolVersion": "1999-01-01"}}))
        self.assertEqual(out[0]["result"]["protocolVersion"], mem.PROTOCOL_VERSIONS[0])

    def test_unknown_method_and_parse_error_then_continue(self):
        out, _ = self.run_server(
            json.dumps({"jsonrpc": "2.0", "id": 1, "method": "nope/nope"}),
            "{not json",
            json.dumps({"jsonrpc": "2.0", "id": 3, "method": "ping"}))
        self.assertEqual(out[0]["error"]["code"], -32601)
        self.assertEqual(out[1]["error"]["code"], -32700)
        self.assertIsNone(out[1]["id"])
        self.assertEqual(out[2]["result"], {})

    def test_tool_call_success_and_failure(self):
        call = lambda i, name, args: json.dumps({"jsonrpc": "2.0", "id": i, "method": "tools/call",
                                                 "params": {"name": name, "arguments": args}})
        base = {"description": "d", "type": "user", "body": "b", "project_path": str(self.proj)}
        out, _ = self.run_server(call(1, "save", {"name": "me", **base}),
                                 call(2, "save", {"name": "me", **base}),
                                 call(3, "save", {"name": "../x", **base}),
                                 call(4, "nope", {}))
        self.assertFalse(out[0]["result"]["isError"])
        self.assertTrue(out[1]["result"]["isError"])
        self.assertTrue(out[2]["result"]["isError"])
        self.assertEqual(out[3]["error"]["code"], -32602)

    def test_malformed_file_warns_on_stderr_only(self):
        d = self.store / "global"
        d.mkdir(parents=True)
        (d / "bad.md").write_text("junk")
        out, err = self.run_server(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                               "params": {"name": "search", "arguments": {}}}))
        self.assertFalse(out[0]["result"]["isError"])
        self.assertIn("bad.md", err)


class ImportTests(StoreTestCase):
    def setUp(self):
        super().setUp()
        self.claude = self.tmp / "home" / ".claude"
        self.mdir = self.claude / "projects" / "-home-x-proj" / "memory"
        self.mdir.mkdir(parents=True)
        (self.mdir / "MEMORY.md").write_text("- [index](a.md)\n")
        (self.mdir / "no-trailer.md").write_text(
            '---\nname: no-trailer\ndescription: never add trailers\nmetadata:\n  type: feedback\n---\n\nBody one\n')
        (self.mdir / "who.md").write_text(
            "---\nname: who\ndescription: \"I am a dev\"\ntype: user\n---\n\nBody two\n")
        (self.mdir / "broken.md").write_text("---\nname: broken\n---\nno type\n")

    def snapshot(self):
        return {str(p): p.read_bytes() for p in self.claude.rglob("*") if p.is_file()}

    def test_import_maps_scopes_and_is_idempotent(self):
        before = self.snapshot()
        with open(os.devnull, "w") as sink:
            old, sys.stdout = sys.stdout, sink
            try:
                self.assertEqual(mem.import_claude(False, self.claude), (2, 1))
                self.assertEqual(mem.import_claude(False, self.claude), (0, 3))
            finally:
                sys.stdout = old
        self.assertTrue((self.store / "global" / "who.md").is_file())
        self.assertTrue((self.store / "projects" / "-home-x-proj" / "no-trailer.md").is_file())
        self.assertFalse(list(self.store.rglob("MEMORY.md")))
        moved = mem.read_memory(self.store / "projects" / "-home-x-proj" / "no-trailer.md", "project")
        self.assertEqual((moved.type, moved.body), ("feedback", "Body one"))
        self.assertEqual(self.snapshot(), before)

    def test_dry_run_writes_nothing(self):
        before = self.snapshot()
        r = subprocess.run([sys.executable, str(SERVER), "import-claude", "--dry-run"], capture_output=True,
                           text=True, timeout=30,
                           env={**os.environ, "HOME": str(self.tmp / "home"), "AGENT_MEMORY_DIR": str(self.store)})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("would import 2", r.stdout)
        self.assertFalse(self.store.exists())
        self.assertEqual(self.snapshot(), before)


class CollisionTests(StoreTestCase):
    def test_colliding_slugs_get_separate_dirs(self):
        paths = [self.tmp / "x" / "my-app", self.tmp / "x" / "my.app", self.tmp / "x" / "my" / "app"]
        for i, p in enumerate(paths):
            p.mkdir(parents=True)
            self.save(f"note-{i}", project_path=str(p))
        self.assertEqual(len({mem.slugify_path(str(p)) for p in paths}), 1)
        dirs = [mem.scope_dir("project", str(p)) for p in paths]
        self.assertEqual(len(set(dirs)), 3)
        self.assertEqual(dirs[0].name, mem.slugify_path(str(paths[0])))
        for i, (p, d) in enumerate(zip(paths, dirs)):
            self.assertEqual((d / ".root").read_text(), os.path.realpath(p) + "\n")
            out = mem.tool_search({"project_path": str(p)})
            self.assertIn(f"note-{i} [project", out)
            self.assertEqual(out.count("[project"), 1, out)
            self.assertIn(f"(key {d.name})", out)
            self.assertNotIn(".root", out.split("\n", 1)[1])

    def test_legacy_dir_without_marker_is_adopted(self):
        d = self.store / "projects" / mem.slugify_path(str(self.proj))
        d.mkdir(parents=True)
        (d / "old.md").write_text('---\nname: "old"\ndescription: "legacy"\ntype: "project"\n---\n\nkept\n')
        self.assertIn("old [project", mem.tool_search({"project_path": str(self.proj)}))
        self.assertEqual((d / ".root").read_text(), str(self.proj) + "\n")
        self.assertIn("kept", mem.tool_get({"name": "old", "scope": "project", "project_path": str(self.proj)}))

    def test_reads_create_nothing(self):
        mem.tool_search({"project_path": str(self.proj)})
        with self.assertRaises(mem.ToolError):
            mem.tool_get({"name": "nope", "scope": "project", "project_path": str(self.proj)})
        self.assertFalse((self.store / "projects").exists())

    def test_marker_for_other_root_reads_hashed_dir_without_creating(self):
        d = self.store / "projects" / mem.slugify_path(str(self.proj))
        d.mkdir(parents=True)
        (d / ".root").write_text("/somewhere/else\n")
        hashed = mem.scope_dir("project", str(self.proj))
        self.assertNotEqual(hashed, d)
        self.assertTrue(hashed.name.startswith(d.name + "-"))
        self.assertFalse(hashed.exists())


class RootResolutionTests(StoreTestCase):
    def test_symlink_resolves_to_target(self):
        link = self.tmp / "link"
        link.symlink_to(self.proj)
        self.assertEqual(mem.project_root(str(link)), str(self.proj))
        self.assertEqual(mem.project_key(str(link)), mem.project_key(str(self.proj)))

    def test_submodule_uses_its_own_work_tree(self):
        inner = self.tmp / "inner"
        inner.mkdir()
        git(inner, "init", "-q")
        git(inner, "commit", "-q", "--allow-empty", "-m", "init")
        outer = self.tmp / "outer"
        outer.mkdir()
        git(outer, "init", "-q")
        git(outer, "commit", "-q", "--allow-empty", "-m", "init")
        git(outer, "-c", "protocol.file.allow=always", "submodule", "add", "-q", str(inner), "a")
        self.assertEqual(mem.project_root(str(outer / "a")), str(outer / "a"))
        self.assertEqual(mem.project_root(str(outer)), str(outer))

    def test_bare_repo_uses_the_repo_dir(self):
        bare = self.tmp / "x.git"
        bare.mkdir()
        git(bare, "init", "-q", "--bare")
        self.assertEqual(mem.project_root(str(bare)), str(bare))


class InputTests(StoreTestCase):
    def test_frontmatter_name_mismatch_uses_filename(self):
        d = self.store / "global"
        d.mkdir(parents=True)
        (d / "file-name.md").write_text('---\nname: "other"\ndescription: "d"\ntype: "user"\n---\n\nhi\n')
        self.assertIn("- file-name [global", mem.tool_search({"project_path": str(self.proj)}))
        self.assertIn("hi", mem.tool_get({"name": "file-name", "scope": "global"}))

    def test_type_errors_name_the_received_type(self):
        with self.assertRaisesRegex(mem.ToolError, "body must be a string, got number"):
            self.save("x", body=5)
        with self.assertRaisesRegex(mem.ToolError, "project_path must be a string, got array"):
            mem.tool_search({"project_path": ["a"]})
        with self.assertRaisesRegex(mem.ToolError, "scope must be a string .*got object"):
            mem.tool_get({"name": "x", "scope": {}})

    def test_lone_surrogates_rejected(self):
        for field in ("body", "description"):
            with self.assertRaisesRegex(mem.ToolError, "UTF-8", msg=field):
                self.save("x", **{field: "a\ud800"})
        with self.assertRaisesRegex(mem.ToolError, "UTF-8"):
            self.save("a\ud800")
        with self.assertRaisesRegex(mem.ToolError, "UTF-8"):
            mem.tool_search({"query": "\udc80", "project_path": str(self.proj)})

    def test_write_is_fsynced(self):
        calls = []
        real = mem.os.fsync
        mem.os.fsync = lambda fd: (calls.append(fd), real(fd))
        try:
            self.save("synced")
        finally:
            mem.os.fsync = real
        self.assertGreaterEqual(len(calls), 2)  # file and dir


class SearchTests(StoreTestCase):
    def test_compact_is_default_and_save_reports_project(self):
        out = self.save("alpha", body="word " * 200)
        self.assertIn(f"Project: {self.proj}", out)
        self.assertIn("(key ", out)
        hits = mem.tool_search({"query": "word", "project_path": str(self.proj)})
        self.assertLess(len(hits), 600)
        self.assertNotIn("## ", hits)

    def test_listing_is_capped(self):
        for i in range(mem.MAX_LISTING + 5):
            self.save(f"n-{i}")
        out = mem.tool_search({"project_path": str(self.proj)})
        self.assertEqual(out.count("\n- "), mem.MAX_LISTING)
        self.assertIn("5 more; pass a query", out)

    def test_word_prefix_matching_and_separators(self):
        self.save("servers", body="how to start the dev server")
        self.save("unhappy", body="the user was unhappy")
        args = {"project_path": str(self.proj)}
        self.assertIn("servers", mem.tool_search({**args, "query": "dev-server"}))
        self.assertIn("servers", mem.tool_search({**args, "query": "dev_serv"}))
        self.assertIn("No matching", mem.tool_search({**args, "query": "happy"}))

    def test_ties_break_by_most_recent(self):
        d = self.store / "global"
        d.mkdir(parents=True)
        for name, day in (("old-one", "2020-01-01"), ("new-one", "2025-01-01")):
            (d / f"{name}.md").write_text(f'---\nname: "{name}"\ndescription: "d"\ntype: "user"\n'
                                          f'updated: "{day}T00:00:00Z"\n---\n\nshared topic\n')
        out = mem.tool_search({"query": "topic", "project_path": str(self.proj)})
        self.assertLess(out.index("new-one"), out.index("old-one"))
        self.assertIn("updated 2025-01-01", out)


class ProtocolTests(StoreTestCase):
    run_server = StdioTests.run_server

    def test_responses_ignored_and_batches_answered(self):
        call = {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                "params": {"name": "save", "arguments": {"name": "x", "description": "d", "type": "user",
                                                         "body": "\ud800", "project_path": str(self.proj)}}}
        out, _ = self.run_server(
            json.dumps({"jsonrpc": "2.0", "id": 9, "result": {}}),
            json.dumps([{"jsonrpc": "2.0", "id": 1, "method": "ping"},
                        {"jsonrpc": "2.0", "method": "notifications/initialized"}, call]),
            json.dumps([{"jsonrpc": "2.0", "method": "notifications/initialized"}]),
            json.dumps({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                        "params": {"name": "search", "arguments": {"project_path": 7}}}),
            json.dumps([]))
        self.assertEqual(len(out), 3, out)
        batch = out[0]
        self.assertEqual([r["id"] for r in batch], [1, 2])
        self.assertTrue(batch[1]["result"]["isError"])
        self.assertIn("UTF-8", batch[1]["result"]["content"][0]["text"])
        self.assertTrue(out[1]["result"]["isError"])
        self.assertIn("got number", out[1]["result"]["content"][0]["text"])
        self.assertEqual(out[2]["error"]["code"], -32600)

    def test_schemas_are_described_and_closed(self):
        for t in mem.TOOLS:
            schema = t["inputSchema"]
            self.assertIs(schema["additionalProperties"], False, t["name"])
            for prop, spec in schema["properties"].items():
                self.assertTrue(spec.get("description"), f"{t['name']}.{prop}")
            self.assertIn("annotations", t)
        ann = {t["name"]: t["annotations"] for t in mem.TOOLS}
        self.assertTrue(ann["search"]["readOnlyHint"] and ann["get"]["readOnlyHint"])
        self.assertTrue(ann["forget"]["destructiveHint"])


class ImportMismatchTests(StoreTestCase):
    def test_subfolder_slug_is_reported(self):
        repo = self.tmp / "repo"
        (repo / "sub").mkdir(parents=True)
        git(repo, "init", "-q")
        claude = self.tmp / "home" / ".claude"
        mdir = claude / "projects" / mem.slugify_path(str(repo / "sub")) / "memory"
        mdir.mkdir(parents=True)
        (mdir / "fact.md").write_text("---\nname: fact\ndescription: d\ntype: project\n---\n\nx\n")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            mem.import_claude(True, claude)
        self.assertIn(f"is inside project {repo}", buf.getvalue())


class StoreRootAgreementTests(unittest.TestCase):
    def test_server_and_installer_agree(self):
        bin_path = SERVER.parent.parent.parent / "bin" / "agent-setup"
        loader = importlib.machinery.SourceFileLoader("agent_setup_store_root", str(bin_path))
        inst = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
        loader.exec_module(inst)
        keys = ("AGENT_MEMORY_DIR", "XDG_DATA_HOME")
        keep = {k: os.environ.get(k) for k in keys}
        try:
            for env in ({}, {"XDG_DATA_HOME": "/x/data"}, {"AGENT_MEMORY_DIR": "/x/mem", "XDG_DATA_HOME": "/x/d"}):
                for k in keys:
                    os.environ.pop(k, None)
                os.environ.update(env)
                self.assertEqual(mem.store_root(), inst.memory_store_root(), env)
        finally:
            for k, v in keep.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v


if __name__ == "__main__":
    unittest.main()
