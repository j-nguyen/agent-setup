#!/usr/bin/env python3
"""Shared local memory MCP server: Markdown files, one per fact, over stdio.

Store layout (root = $AGENT_MEMORY_DIR, else $XDG_DATA_HOME/agent-memory,
else ~/.local/share/agent-memory):

  global/<name>.md             facts that apply everywhere
  projects/<key>/<name>.md     facts for one project; <key> is the project root
                               path with every non-alphanumeric char as "-"
                               (plus "-<hash>" when two roots share that slug)
  projects/<key>/.root         the real path of the root that owns the dir

Tools: search, get, save, update, forget. `python3 memory.py import-claude
[--dry-run]` copies existing Claude Code auto-memory files into the store.

Standard library only. Does not import anything from bin/agent-setup.
"""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
MAX_NAME = 64
MAX_BODY_BYTES = 16 * 1024
MAX_RESULTS = 10
PREVIEW_LENGTH = 180
TYPES = ("user", "feedback", "project", "reference")
SCOPES = ("global", "project")
PROTOCOL_VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")  # newest first
SERVER_INFO = {"name": "memory", "version": "1.1.0"}
MARKER = ".root"  # in each project dir: the real path of the project root that owns it
MAX_LISTING = 100

INSTRUCTIONS = (
    "Shared persistent memory. Call `search` (with your project_path) only when earlier context "
    "would help. Use compact=true and open relevant notes with `get`. Save durable facts. "
    "Before `update` or `forget`, use `get` and pass its revision. Never save "
    "secrets. Use only this server for memory, never built-in memory files."
)

PROJECT_PATH_PROP = {"type": "string",
                     "description": "Absolute path of your working directory; picks the project scope."}
NAME_PROP = {"type": "string", "description": "The note's name (lowercase-hyphenated), as shown by search."}
SCOPE_PROP = {"type": "string", "enum": list(SCOPES),
              "description": "global (applies everywhere) or project (this project only)."}
NOTE_KEY_PROPS = {"name": NAME_PROP, "scope": SCOPE_PROP, "project_path": PROJECT_PATH_PROP}
REVISION_PROP = {"type": "string", "description": "Revision from get. Reject the write if the note changed."}
TYPE_PROP = {"type": "string", "enum": list(TYPES),
             "description": "user (who the user is), feedback (corrections, confirmed approaches), "
                            "project (decisions, constraints) or reference (where to find things)."}
DESCRIPTION_PROP = {"type": "string", "description": "One line saying what this memory is."}
BODY_PROP = {"type": "string", "description": "The memory itself, max 16 KB."}


def _schema(properties: dict, required: tuple = ()) -> dict:
    schema = {"type": "object", "properties": properties, "additionalProperties": False}
    if required:
        schema["required"] = list(required)
    return schema


TOOLS = [
    {"name": "search",
     "description": "Without a query, list memories (name, scope, type, updated, description) from global and "
                    "this project. With a query, return up to 10 short previews (compact, the default); "
                    "then get a note.",
     "annotations": {"readOnlyHint": True},
     "inputSchema": _schema({
         "query": {"type": "string", "description": "Words to look for; omit to list the index."},
         "compact": {"type": "boolean",
                     "description": "Short excerpts (default true); false returns full note bodies."},
         "project_path": PROJECT_PATH_PROP})},
    {"name": "get", "description": "Read one note by name and scope. Returns its full body and revision.",
     "annotations": {"readOnlyHint": True},
     "inputSchema": _schema(NOTE_KEY_PROPS, ("name", "scope"))},
    {"name": "save",
     "description": "Create a new memory. Fails if the name already exists in that scope (use update).",
     "annotations": {"readOnlyHint": False, "destructiveHint": False},
     "inputSchema": _schema({
         "name": {"type": "string", "description": "lowercase-hyphenated, max 64 chars; becomes the filename"},
         "description": DESCRIPTION_PROP,
         "type": TYPE_PROP,
         "body": BODY_PROP,
         "scope": {**SCOPE_PROP, "description": "Defaults to global for type user, else project."},
         "project_path": PROJECT_PATH_PROP}, ("name", "description", "type", "body"))},
    {"name": "update",
     "description": "Change fields of an existing memory. Omitted fields keep their value. "
                    "Pass the revision from `get`.",
     "annotations": {"readOnlyHint": False, "destructiveHint": False},
     "inputSchema": _schema({
         **NOTE_KEY_PROPS,
         "description": {**DESCRIPTION_PROP, "description": "New one-line description; omit to keep it."},
         "type": {**TYPE_PROP, "description": "New type; omit to keep it. " + TYPE_PROP["description"]},
         "body": {**BODY_PROP, "description": "New body (replaces the old one), max 16 KB; omit to keep it."},
         "revision": REVISION_PROP}, ("name", "scope", "revision"))},
    {"name": "forget",
     "description": "Delete a memory. Pass the revision from `get`.",
     "annotations": {"readOnlyHint": False, "destructiveHint": True},
     "inputSchema": _schema({**NOTE_KEY_PROPS, "revision": REVISION_PROP}, ("name", "scope", "revision"))},
]


class ToolError(Exception):
    """A user-facing tool failure; the message becomes the isError text."""


def warn(msg: str) -> None:
    print(f"memory: {msg}", file=sys.stderr, flush=True)


# --------------------------------------------------------------------------- #
# Store location and project key
# --------------------------------------------------------------------------- #
def store_root() -> Path:
    explicit = os.environ.get("AGENT_MEMORY_DIR")
    if explicit:
        return Path(explicit).expanduser()
    xdg = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg).expanduser() if xdg else Path.home() / ".local" / "share"
    return base / "agent-memory"


def slugify_path(path: str) -> str:
    """Claude Code's project slug: every non-alphanumeric char becomes '-'."""
    return re.sub(r"[^A-Za-z0-9]", "-", path)


def _git(cwd: str, *args: str) -> str | None:
    try:
        r = subprocess.run(["git", "-C", cwd, "rev-parse", "--path-format=absolute", *args],
                           capture_output=True, text=True, timeout=10, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    out = r.stdout.strip()
    return out if r.returncode == 0 and out else None


def project_root(project_path: str | None) -> str:
    """The real path of the project root.

    A repo and its linked worktrees share one root: the parent of the common `.git` dir. A
    submodule (common dir like outer/.git/modules/a) uses its own work tree. A bare repo, or a
    git dir elsewhere, uses the common dir itself. Outside git: the path itself.
    """
    raw = os.path.abspath(os.path.expanduser(project_path)) if project_path else os.getcwd()
    real = os.path.realpath(raw)
    common = _git(real, "--git-common-dir")
    if common is None:
        return real
    common_path = Path(os.path.realpath(common))
    if common_path.name == ".git":
        return str(common_path.parent)
    if ".git" in common_path.parent.parts:  # submodule: <outer>/.git/modules/<name>
        top = _git(real, "--show-toplevel")
        if top:
            return os.path.realpath(top)
    return str(common_path)


def _read_marker(d: Path) -> str | None:
    try:
        text = (d / MARKER).read_text(encoding="utf-8", errors="surrogateescape")
    except FileNotFoundError:
        return None
    return text[:-1] if text.endswith("\n") else text


def _claim(d: Path, root: str) -> str:
    """Record root as d's owner unless d already has one. Returns the owner."""
    owner = _read_marker(d)
    if owner is not None:
        return owner
    ensure_dir(d)
    fd, tmp = tempfile.mkstemp(prefix=".tmp-", suffix=".part", dir=d)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", errors="surrogateescape") as f:
            f.write(root + "\n")
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, 0o600)
        try:
            os.link(tmp, d / MARKER)  # create-if-absent: the first claimant wins a race
        except FileExistsError:
            pass
        except OSError:  # file systems without hard links
            if _read_marker(d) is None:
                os.replace(tmp, d / MARKER)
    finally:
        try:
            os.unlink(tmp)
        except OSError:
            pass
    _fsync_dir(d)
    owner = _read_marker(d)
    return root if owner is None else owner


def project_dir(project_path, create: bool = False) -> tuple[Path, str]:
    """(dir, root) for a project's notes.

    The dir is projects/<slug> (Claude's slug, so imported notes line up). Each dir records its
    root in a `.root` marker; a dir with no marker is adopted. When the slug's dir belongs to a
    different root (slugs collide: /x/my-app, /x/my.app, /x/my/app), use <slug>-<hash of root>.
    Pure reads never create dirs.
    """
    if project_path is not None:
        _check_text(project_path, "project_path")
    root = project_root(project_path)
    base = store_root() / "projects"
    plain = base / slugify_path(root)
    owner = _read_marker(plain)
    if owner is None and (create or plain.is_dir()):
        owner = _claim(plain, root)
    if owner is None or owner == root:
        return plain, root
    hashed = base / f"{plain.name}-{hashlib.sha256(os.fsencode(root)).hexdigest()[:8]}"
    if create or hashed.is_dir():
        _claim(hashed, root)
    return hashed, root


def project_key(project_path: str | None) -> str:
    return project_dir(project_path)[0].name


def scope_dir(scope: str, project_path: str | None, create: bool = False) -> Path:
    if scope == "global":
        return store_root() / "global"
    return project_dir(project_path, create)[0]


def ensure_dir(d: Path) -> None:
    """Create d and any missing parents, each with mode 0700."""
    missing = []
    cur = d
    while not cur.exists():
        missing.append(cur)
        cur = cur.parent
    for p in reversed(missing):
        try:
            p.mkdir(mode=0o700)
        except FileExistsError:
            pass


# --------------------------------------------------------------------------- #
# Memory files
# --------------------------------------------------------------------------- #
@dataclass
class Memory:
    name: str
    description: str
    type: str
    body: str
    created: str
    updated: str
    scope: str = ""
    revision: str = ""


def now_iso() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _value(raw: str) -> str:
    raw = raw.strip()
    if len(raw) >= 2 and raw[0] == '"' and raw[-1] == '"':
        try:
            return str(json.loads(raw))
        except json.JSONDecodeError:
            return raw[1:-1]
    if len(raw) >= 2 and raw[0] == "'" and raw[-1] == "'":
        return raw[1:-1].replace("''", "'")
    return raw


def parse_frontmatter(text: str) -> tuple[dict, str]:
    """Return (fields, body). Top-level `key: value` lines; one nested level under a bare `key:`."""
    if not text.startswith("---\n"):
        raise ValueError("missing '---' frontmatter")
    end = text.find("\n---", 3)
    if end == -1:
        raise ValueError("unterminated frontmatter")
    meta: dict = {}
    nested: dict | None = None
    for line in text[4:end].splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = re.match(r"^(\s*)([A-Za-z0-9_.-]+):(.*)$", line)
        if not m:
            raise ValueError(f"cannot parse frontmatter line: {line!r}")
        indent, key, rest = m.groups()
        if indent and nested is not None:
            nested[key] = _value(rest)
        elif rest.strip() == "":
            nested = meta.setdefault(key, {})
        else:
            nested = None
            meta[key] = _value(rest)
    return meta, text[end + 4:].strip("\n")


def render_memory(m: Memory) -> str:
    def q(s: str) -> str:
        return json.dumps(s, ensure_ascii=False)
    return ("---\n"
            f"name: {q(m.name)}\n"
            f"description: {q(m.description)}\n"
            f"type: {q(m.type)}\n"
            f"created: {q(m.created)}\n"
            f"updated: {q(m.updated)}\n"
            "---\n\n"
            f"{m.body.rstrip(chr(10))}\n")


def read_memory(path: Path, scope: str) -> Memory:
    raw = path.read_bytes()
    meta, body = parse_frontmatter(raw.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n"))
    desc, typ = meta.get("description"), meta.get("type")
    if not isinstance(desc, str) or typ not in TYPES:
        raise ValueError("frontmatter needs description and a valid type")
    # The filename is the name `get` looks up, so report it even if the frontmatter disagrees.
    return Memory(name=path.stem, description=desc, type=typ, body=body,
                  created=str(meta.get("created", "")), updated=str(meta.get("updated", "")), scope=scope,
                  revision=hashlib.sha256(raw).hexdigest())


@contextmanager
def note_lock(path: Path):
    # Keep the lock file so concurrent writers always lock the same inode.
    locks = store_root() / ".locks"
    ensure_dir(locks)
    key = hashlib.sha256(os.fsencode(path.relative_to(store_root()))).hexdigest()
    with os.fdopen(os.open(locks / key, os.O_CREAT | os.O_WRONLY, 0o600), "wb") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def write_atomic(path: Path, content: str) -> None:
    """Write via a temp file in the same dir, then os.replace, so readers never see a half file."""
    ensure_dir(path.parent)
    fd, tmp = tempfile.mkstemp(prefix=".tmp-", suffix=".part", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    _fsync_dir(path.parent)


def _fsync_dir(d: Path) -> None:
    """Make a rename in d durable. Best effort: not every platform can open a dir."""
    try:
        fd = os.open(d, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass
    finally:
        os.close(fd)


def list_scope(scope: str, project_path: str | None) -> list[Memory]:
    d = scope_dir(scope, project_path)
    out: list[Memory] = []
    if not d.is_dir():
        return out
    for f in sorted(d.glob("*.md")):
        try:
            out.append(read_memory(f, scope))
        except (ValueError, OSError, UnicodeDecodeError) as e:
            warn(f"skipping malformed memory file {f}: {e}")
    return out


# --------------------------------------------------------------------------- #
# Tools
# --------------------------------------------------------------------------- #
def _json_type(value) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, (int, float)):
        return "number"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    return type(value).__name__


def _check_name(name) -> str:
    _check_text(name, "name")
    if len(name) > MAX_NAME or not NAME_RE.match(name):
        raise ToolError("name must be lowercase letters, digits and single hyphens, at most 64 chars")
    return name


def _check_type(typ) -> str:
    if not isinstance(typ, str) or typ not in TYPES:
        raise ToolError(f"type must be one of {', '.join(TYPES)}, got {typ!r}" if isinstance(typ, str)
                        else f"type must be a string (one of {', '.join(TYPES)}), got {_json_type(typ)}")
    return typ


def _check_scope(scope) -> str:
    if not isinstance(scope, str) or scope not in SCOPES:
        raise ToolError(f"scope must be one of {', '.join(SCOPES)}, got {scope!r}" if isinstance(scope, str)
                        else f"scope must be a string (one of {', '.join(SCOPES)}), got {_json_type(scope)}")
    return scope


def _check_text(value, field: str) -> str:
    if not isinstance(value, str):
        raise ToolError(f"{field} must be a string, got {_json_type(value)}")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError as e:
        raise ToolError(f"{field} is not valid UTF-8 text (unpaired surrogate at position {e.start})") from e
    return value


def _check_body(body) -> str:
    _check_text(body, "body")
    if len(body.encode("utf-8")) > MAX_BODY_BYTES:
        raise ToolError(f"body is over the {MAX_BODY_BYTES // 1024} KB limit")
    return body


def _check_description(desc) -> str:
    _check_text(desc, "description")
    desc = " ".join(desc.split())
    if not desc:
        raise ToolError("description must not be empty")
    return desc


def _path_for(name: str, scope: str, project_path, create: bool = False) -> Path:
    return scope_dir(scope, project_path, create) / f"{name}.md"


def _project_line(project_path) -> str:
    d, root = project_dir(project_path)
    return f"Project: {root} (key {d.name})"


def _tokens(text: str) -> list[str]:
    """Lowercase words; hyphens, underscores and punctuation separate them like spaces."""
    return re.findall(r"[^\W_]+", text.lower())


def _matches(term: str, tokens: list[str]) -> bool:
    return any(tok.startswith(term) for tok in tokens)


def _score(m: Memory, terms: list[str]) -> int:
    """Each term scores where it starts a word: 3 in the name, 2 in the description, 1 in the body."""
    name, desc, body = _tokens(m.name), _tokens(m.description), _tokens(m.body)
    return sum(3 * _matches(t, name) + 2 * _matches(t, desc) + _matches(t, body) for t in terms)


def _day(m: Memory) -> str:
    return m.updated[:10] or "?"


def _label(m: Memory) -> str:
    return f"{m.name} [{m.scope}, {m.type}, updated {_day(m)}]"


def preview(m: Memory, terms: list[str]) -> str:
    body = " ".join(m.body.split())
    match = re.search(r"(?<![^\W_])(?:" + "|".join(re.escape(t) for t in terms) + ")", body, re.IGNORECASE)
    start = max(0, match.start() - PREVIEW_LENGTH // 3) if match else 0
    excerpt = body[start:start + PREVIEW_LENGTH]
    if start:
        excerpt = "…" + excerpt
    if len(body) > start + PREVIEW_LENGTH:
        excerpt += "…"
    description = m.description[:PREVIEW_LENGTH]
    if len(m.description) > PREVIEW_LENGTH:
        description += "…"
    return f"- {_label(m)}: {description}\n  {excerpt}"


def tool_search(args: dict) -> str:
    project_path = args.get("project_path")
    query = args.get("query")
    if query is not None:
        _check_text(query, "query")
    compact = args.get("compact", True)
    if not isinstance(compact, bool):
        raise ToolError(f"compact must be a boolean, got {_json_type(compact)}")
    head = _project_line(project_path)
    items = list_scope("global", project_path) + list_scope("project", project_path)
    terms = _tokens(query or "")
    if not terms:
        if not items:
            return f"{head}\nNo memories yet."
        items.sort(key=lambda m: m.updated, reverse=True)
        lines = [f"- {_label(m)}: {m.description}" for m in items[:MAX_LISTING]]
        if len(items) > MAX_LISTING:
            lines.append(f"({len(items) - MAX_LISTING} more; pass a query to find them.)")
        return head + "\n" + "\n".join(lines)
    scored = sorted(((_score(m, terms), m.updated, m) for m in items), key=lambda p: (p[0], p[1]), reverse=True)
    hits = [m for s, _, m in scored if s > 0][:MAX_RESULTS]
    if not hits:
        return f"{head}\nNo matching memories."
    if compact:
        return head + "\n" + "\n".join(preview(m, terms) for m in hits)
    return head + "\n\n" + "\n\n".join(f"## {_label(m)}\n{m.description}\n\n{m.body}" for m in hits)


def existing_note(path: Path, scope: str) -> Memory:
    try:
        return read_memory(path, scope)
    except FileNotFoundError as e:
        raise ToolError(f"{path.stem} not found in {scope} scope") from e
    except (ValueError, UnicodeDecodeError) as e:
        raise ToolError(f"{path.stem} is malformed: {e}") from e


def check_revision(memory: Memory, revision) -> None:
    # Required, so an agent that skipped `get` can't overwrite another agent's newer edit.
    if revision is None:
        raise ToolError(f"pass the revision of {memory.name}: call get first and review the note.")
    if _check_text(revision, "revision") != memory.revision:
        raise ToolError(f"{memory.name} changed since it was read. Call get and review the note before retrying.")


def tool_get(args: dict) -> str:
    name = _check_name(args.get("name"))
    scope = _check_scope(args.get("scope"))
    m = existing_note(_path_for(name, scope, args.get("project_path")), scope)
    return f"## {m.name} [{m.scope}, {m.type}]\n{m.description}\nRevision: {m.revision}\n\n{m.body}"


def tool_save(args: dict) -> str:
    name = _check_name(args.get("name"))
    desc = _check_description(args.get("description"))
    typ = _check_type(args.get("type"))
    body = _check_body(args.get("body"))
    scope = args.get("scope") or ("global" if typ == "user" else "project")
    _check_scope(scope)
    path = _path_for(name, scope, args.get("project_path"), create=True)
    with note_lock(path):
        if path.exists():
            raise ToolError(f"{name} already exists in {scope} scope; use get and update")
        ts = now_iso()
        write_atomic(path, render_memory(Memory(name, desc, typ, body, ts, ts)))
    if scope == "global":
        return f"Saved {name} (global)."
    return f"Saved {name} (project).\n{_project_line(args.get('project_path'))}"


def tool_update(args: dict) -> str:
    name = _check_name(args.get("name"))
    scope = _check_scope(args.get("scope"))
    path = _path_for(name, scope, args.get("project_path"))
    with note_lock(path):
        m = existing_note(path, scope)
        check_revision(m, args.get("revision"))
        if args.get("description") is not None:
            m.description = _check_description(args["description"])
        if args.get("type") is not None:
            m.type = _check_type(args["type"])
        if args.get("body") is not None:
            m.body = _check_body(args["body"])
        m.updated = now_iso()
        write_atomic(path, render_memory(m))
    return f"Updated {name} ({scope})."


def tool_forget(args: dict) -> str:
    name = _check_name(args.get("name"))
    scope = _check_scope(args.get("scope"))
    path = _path_for(name, scope, args.get("project_path"))
    with note_lock(path):
        check_revision(existing_note(path, scope), args.get("revision"))
        try:
            path.unlink()
        except FileNotFoundError as e:
            raise ToolError(f"{name} not found in {scope} scope") from e
    return f"Forgot {name} ({scope})."


TOOL_FUNCS = {"search": tool_search, "get": tool_get, "save": tool_save, "update": tool_update, "forget": tool_forget}


# --------------------------------------------------------------------------- #
# JSON-RPC 2.0 over newline-delimited stdio
# --------------------------------------------------------------------------- #
def _error(rid, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": code, "message": message}}


def _result(rid, result: dict) -> dict:
    return {"jsonrpc": "2.0", "id": rid, "result": result}


def handle_message(msg) -> dict | None:
    """Return the response for one decoded message, or None when no reply is due."""
    if isinstance(msg, dict) and "method" not in msg and ("result" in msg or "error" in msg):
        return None  # a response to a request we never send: nothing to answer
    if not isinstance(msg, dict) or not isinstance(msg.get("method"), str):
        return _error(msg.get("id") if isinstance(msg, dict) else None, -32600, "invalid request")
    method, rid = msg["method"], msg.get("id")
    if "id" not in msg:  # notification: never answered
        return None
    params = msg.get("params")
    params = params if isinstance(params, dict) else {}
    if method == "initialize":
        asked = params.get("protocolVersion")
        version = asked if asked in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[0]
        return _result(rid, {"protocolVersion": version, "capabilities": {"tools": {}},
                             "serverInfo": SERVER_INFO, "instructions": INSTRUCTIONS})
    if method == "ping":
        return _result(rid, {})
    if method == "tools/list":
        return _result(rid, {"tools": TOOLS})
    if method == "tools/call":
        func = TOOL_FUNCS.get(params.get("name"))
        if func is None:
            return _error(rid, -32602, f"unknown tool: {params.get('name')!r}")
        arguments = params.get("arguments")
        try:
            if arguments is not None and not isinstance(arguments, dict):
                raise ToolError("arguments must be an object")
            text, is_error = func(arguments or {}), False
        except ToolError as e:
            text, is_error = str(e), True
        except UnicodeError as e:
            text, is_error = f"invalid text: {e}", True
        except OSError as e:
            text, is_error = f"storage error: {e}", True
        return _result(rid, {"content": [{"type": "text", "text": text}], "isError": is_error})
    return _error(rid, -32601, f"method not found: {method}")


def _respond(msg) -> dict | None:
    try:
        return handle_message(msg)
    except Exception as e:  # keep the loop alive; report on stderr
        warn(f"internal error: {e!r}")
        return _error(msg.get("id") if isinstance(msg, dict) else None, -32603, "internal error")


def serve(stdin=None, stdout=None) -> int:
    stdin, stdout = stdin or sys.stdin, stdout or sys.stdout
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            resp = _error(None, -32700, "parse error")
        else:
            if isinstance(msg, list):  # JSON-RPC batch (allowed by 2025-03-26)
                if msg:
                    resp = [r for r in map(_respond, msg) if r is not None] or None
                else:
                    resp = _error(None, -32600, "invalid request: empty batch")
            else:
                resp = _respond(msg)
        if resp is not None:
            stdout.write(json.dumps(resp) + "\n")
            stdout.flush()
    return 0


# --------------------------------------------------------------------------- #
# import-claude
# --------------------------------------------------------------------------- #
def _find_slug_path(slug: str, budget: int = 5000) -> str | None:
    """Find an existing folder whose Claude slug is `slug` (slugs are lossy, so search the disk)."""
    stack = [os.sep]
    while stack and budget > 0:
        cur = stack.pop()
        if slugify_path(cur) == slug:
            return cur
        try:
            entries = sorted(os.scandir(cur), key=lambda e: e.name, reverse=True)
        except OSError:
            continue
        for e in entries:
            budget -= 1
            cand = os.path.join(cur, e.name)
            sl = slugify_path(cand)
            if slug.startswith(sl) and (len(sl) == len(slug) or slug[len(sl)] == "-"):
                try:
                    if e.is_dir():
                        stack.append(cand)
                except OSError:
                    pass
    return None


def _slug_mismatch(slug: str) -> str | None:
    """Why notes imported under projects/<slug> won't be found, or None if they will."""
    path = _find_slug_path(slug)
    if path is None:
        return "no folder on disk matches this name; its project notes may never be shown"
    root = project_root(path)
    if slugify_path(root) != slug:
        return (f"{path} is inside project {root} (key {slugify_path(root)}); "
                f"notes under {slug} won't show there. Move them into that key's folder if wanted")
    return None


def import_claude(dry_run: bool, claude_dir: Path | None = None) -> tuple[int, int]:
    """Copy Claude auto-memory files into the store. Returns (imported, skipped). Never touches sources."""
    projects = (claude_dir or Path.home() / ".claude") / "projects"
    imported = skipped = 0
    if not projects.is_dir():
        print(f"nothing to import: {projects} not found")
        return 0, 0
    for mem_dir in sorted(projects.glob("*/memory")):
        slug = mem_dir.parent.name
        checked = False
        for f in sorted(mem_dir.glob("*.md")):
            if f.name == "MEMORY.md":
                continue
            try:
                meta, body = parse_frontmatter(f.read_text(encoding="utf-8"))
                nested = meta.get("metadata") if isinstance(meta.get("metadata"), dict) else {}
                typ = meta.get("type") if isinstance(meta.get("type"), str) else nested.get("type")
                name = meta.get("name") if isinstance(meta.get("name"), str) else f.stem
                desc = _check_description(meta.get("description"))
                _check_name(name)
                _check_type(typ)
                _check_body(body)
            except (ValueError, OSError, UnicodeDecodeError, ToolError) as e:
                print(f"  skip      {f}: {e}")
                skipped += 1
                continue
            dest = (store_root() / "global" if typ == "user" else store_root() / "projects" / slug) / f"{name}.md"
            if typ != "user" and not checked:
                checked = True
                why = _slug_mismatch(slug)
                if why:
                    print(f"  note      {slug}: {why}")
            with nullcontext() if dry_run else note_lock(dest):
                if dest.exists():
                    print(f"  exists    {dest}")
                    skipped += 1
                    continue
                if not dry_run:
                    ts = now_iso()
                    write_atomic(dest, render_memory(Memory(name, desc, typ, body, ts, ts)))
            print(f"  {'would import' if dry_run else 'import':<9} {f} -> {dest}")
            imported += 1
    print(f"{'would import' if dry_run else 'imported'} {imported}, skipped {skipped}")
    return imported, skipped


def main(argv: list[str]) -> int:
    if argv and argv[0] == "import-claude":
        rest = argv[1:]
        if any(a != "--dry-run" for a in rest):
            print("usage: memory.py import-claude [--dry-run]", file=sys.stderr)
            return 2
        import_claude("--dry-run" in rest)
        return 0
    if argv:
        print("usage: memory.py [import-claude [--dry-run]]", file=sys.stderr)
        return 2
    return serve()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
