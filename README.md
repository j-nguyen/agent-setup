# agent-setup

Write **skills**, **subagents** and **MCP servers** once. Install them for Claude Code,
Codex, OpenCode, Cursor Agent CLI and Google Antigravity. Other agents can read
the skills in `~/.agents/skills`.

## Quick start

```sh
git clone <this repo> ~/agent-setup && cd ~/agent-setup
./install.sh
```

`install.sh` checks prerequisites (Python 3.11+, git), asks which ticket
trackers you use (GitHub, Jira, GitLab, Linear, or none), previews what it'll
install, asks before changing anything, installs, adds `agent-setup` to
`~/.local/bin`, and runs `agent-setup doctor`. Then restart your agent sessions. The full manual is
**[INSTALL.md](INSTALL.md)**: updating, uninstalling, conflicts, troubleshooting.

> **AI agents:** if you're asked to set this up, follow the "Setting up" section
> of [AGENTS.md](AGENTS.md). Don't improvise the install.

## Commands

```sh
agent-setup doctor                 # check prerequisites, install state, trackers, MCP sign-ins
agent-setup trackers --ask         # choose ticket trackers (saved per machine)
agent-setup select --ask           # choose which skills, subagents and MCP servers to install
agent-setup select --only a,b      # or --skip, --add, --remove, --all (no flags shows the choice)
agent-setup status                 # what's installed where
agent-setup validate               # check sources
agent-setup sync --dry-run         # preview
agent-setup sync                   # install / update / prune (-y never asks about new items)
agent-setup uninstall              # remove everything it installed
agent-setup prune --dry-run        # list plan files and devservers logs of removed worktrees
agent-setup prune                  # move them to the work dir's .trash (deleted after 7 days)
agent-setup new skill|agent|mcp <name>   # scaffold a new source file
```

Use `./bin/agent-setup` if it isn't on your PATH. No packages are needed beyond the
Python standard library.

## What's included

The `eng-*` skills follow one flow: **Ticket (optional) → Explain (optional) → Spec → Plan → Check plan → Implement →
Verify → Review → Handoff**. Each stage can be used alone and reads only the stage
files that exist. `eng-resume` can be run at any point to pick up a ticket. Working files go in one folder per repo on your machine,
`$AGENT_PLANS_DIR/<repo>/` (default `~/.local/state/agent-plans/<repo>/`), never in the
repo: ticket drafts, ticket explainers, spec, verify, review and design notes, ticket plans, UI mockups, the debugger's
scratch (`debug/<key>/`) and recordings (`recordings/`). `<repo>` is the main checkout's
folder name, so every worktree of a repo shares it. Nothing there goes to git, so there is
nothing to ignore; eng-pr-handoff offers to delete a ticket's files when it's done, and
deleting the whole folder is always safe.

- **`eng-ticket` skill**: writes one small ticket from a rough idea, a bug report, a Slack
  thread, meeting notes or an error. The top is a plain summary that anyone can read (devs,
  marketing, stakeholders), with "Done when" outcomes. Below it is a technical specification
  and follow-up questions. It saves `<work dir>/<key>-ticket.md`, checks the tracker for
  duplicates, and creates the ticket in Linear, GitHub, Jira or GitLab only after an
  explicit yes. eng-explain and eng-spec can read the local file. No subagent.
- **`eng-explain` skill**: when a ticket is unclear, run it before eng-spec. It
  fetches the ticket the way `eng-spec` does and reads just enough code to describe how
  things work today. Then it writes one plain HTML file (`<work dir>/<key>-explain.html`).
  The top says what the ticket asks for and what it's for. Then a simple diagram: one row of
  4-6 steps, with new and changed steps highlighted. Below come the acceptance criteria, a rough
  mock-up for a UI ticket, open questions and the ticket details. No subagent, and no code changes.
- **`eng-spec` skill + `log-investigator`, `debugger` and `feasibility-scout` subagents**:
  use it first for any piece of work, before planning. It works from a ticket in any
  tracker (Linear, GitHub, Jira or GitLab ID/URL, including an epic with sub-issues), an
  `eng-ticket` file, a markdown doc or pasted text, so no tracker is needed. It classifies
  the work. For a bug or investigation, `log-investigator` triages production evidence
  (error trackers, logs, traces, by tool type; env var names only), then the `debugger`
  (Sonnet in Claude Code) reproduces it with a real test and returns a verdict (Reproduced /
  Not reproduced / Already fixed / Not a bug / Blocked) with commands, output and root cause.
  For a feature or chore the read-only `feasibility-scout` (Sonnet) returns a verdict, size,
  where each issue lands and a setup check (accounts, keys, env vars, infra, migrations,
  services, decisions; each marked exists, missing or unknown). It writes
  `<work dir>/<key>-spec.md`: requirements with their source, out of scope, findings,
  issues, setup checklist and open questions. For a feature it first agrees the goal, the
  smallest version and what is out, before any code check. One spec covers one issue, with a
  limit of about 10 requirements and 900 words, and each requirement must come from the user or
  the ticket. Larger work gets an overview and one spec per issue. Once you accept it the spec
  is frozen. The debugger only *adds* files (a repro test in the repo, scratch in the work
  folder); its verify-fix mode runs from `eng-verify`.
- **`eng-plan` skill + `architect` subagent**: plan one issue before you build it, from a
  spec, a ticket or what you say. The `architect` investigates the codebase and writes a
  short plan (decisions, steps, test plan, open questions and a conformance checklist) to
  `docs/plans/<slug>.md`, or to the work dir for a ticket plan. Limits: 500, 1,200 or 2,000
  words by size. Detail the implementer can decide stays out.
- **`eng-check-plan` skill + `plan-critic` subagent**: critiques a plan on Opus before
  anyone builds it: the solidity checks, every claim verified against the code,
  requirements traced to steps, a simpler alternative, risks. Objections are Blocking or
  Note and must cite evidence; blocking ones go to the `finding-verifier`. A pass is
  recorded in the plan as `**Checked:** Passed <date> (<hash>)`. Optional: worth it for a
  large or risky plan.
- **`eng-implement` skill + `implementer` subagent**: builds an accepted plan. It warns in
  one line when the plan has no current check, and goes on. The
  subagent then implements it step by step on a cheaper model (Sonnet in Claude Code,
  `gpt-6.3-astra` (medium effort) in Codex; OpenCode uses its configured model), running tests after each
  step and stopping at anything that would need a design change. Change the models in
  `agents/implementer.md`. It reads best-practice packs for the stacks it touches
  (TypeScript, React/Next.js, web UI, SQL, Python) from
  `skills/eng-implement/references/practices/`. Add a pack there and list it in that
  folder's `README.md`.
- **`eng-verify` skill + `plan-reviewer` subagent**: checks that the build does what was
  asked, no less and no more, against a plan, a spec, a ticket or pasted criteria. No other
  stage has to run first. It says what is met, what is missing or different, and what was
  built but not asked for. The read-only `plan-reviewer` runs the related checks and tests; a
  bug also gets the debugger's verify-fix. Only Major deviations go to the skeptic. It
  doesn't review the code: that is `eng-review`. It writes a verify file with the verdict and
  the HEAD sha.
- **`eng-review` skill + `code-reviewer` subagent**: a multi-pass code review. The skill
  works out the target and the spec, then delegates. The read-only subagent runs an
  Anthropic-style baseline, then spec conformance, a security audit,
  architecture/readability, and performance (PostgreSQL `EXPLAIN ANALYZE`, NoSQL,
  Big-O), reading each pass guide only when it reaches that pass
  (`skills/eng-review/references/`). It skips the spec pass when the verify file matches
  HEAD. It validates every finding and returns one report.
- **`eng-pr-handoff` skill**: drafts the PR body and the ticket comment from the stage
  files (open findings, what is not yet done, manual steps), with no AI attribution.
  Nothing is pushed or posted without an explicit yes.
- **`eng-resume` skill**: picks up a ticket that another agent or session left half done.
  It reads the stage files and git state, says what is done, stale or still open, and
  recommends one next step. It changes nothing until you say yes.
- **`finding-verifier` subagent**: one independent skeptic that tries to disprove the
  claims of `code-reviewer`, `plan-critic` or `plan-reviewer`.
- **`ui-mockup` skill**: before a UI change is planned, builds 2-3 design options in the
  app's own look as clickable prototypes in one plain HTML file
  (`<work dir>/<key>-design.html`, inline JS and fake data, opens in any browser, works
  with any agent), each with "Try this" steps and a state switcher. It takes feedback per
  labelled part and saves the chosen design and its behaviour to `<work dir>/<key>-design.md`,
  which eng-plan passes to the architect.
- **`record-feature` skill + `browser-recorder` subagent**: records a feature
  walkthrough from the current worktree, including uncommitted changes. Uses local
  Playwright scripts to save video, milestone screenshots, and checked outcomes;
  no browser MCP required. Browser evals are documented in `evals/README.md`.
- **MCP servers** (`mcp/`): **CodeGraph** (code-intelligence graph; needs the
  `codegraph` CLI, and answers only in projects indexed with `codegraph init`) and
  **Context7** (current library docs; works without a key at a lower rate limit),
  and **memory**: a small local server (`mcp/servers/memory.py`, Python standard
  library only, stdio) that gives every agent one shared, persistent memory.
  - *Store:* plain Markdown files, one per fact (frontmatter `name`, `description`,
    `type: user|feedback|project|reference`), under `$AGENT_MEMORY_DIR`, else
    `$XDG_DATA_HOME/agent-memory`, else `~/.local/share/agent-memory`. `global/` holds
    facts for everywhere and `projects/<key>/` one folder per project, where `<key>` is
    the git root (shared by worktrees) with every non-alphanumeric character as `-`
    (plus a short hash when two roots share that key; a `.root` file records the owner).
    Same rule on macOS, Linux and WSL2 (on WSL2 keep it in the Linux home, not `/mnt/c`).
    `agent-setup` never deletes the store.
  - *Tools:* `search`, `get`, `save`, `update`, and `forget`. Pass the agent's
    `project_path` to each tool. Use `search` with `compact=true` for short
    excerpts and `get` for the full note. Pass the revision from `get` to
    `update` or `forget` to reject the change if another session edited the note.
  - *Guidance* comes from `shared/memory-instructions.md`. See [Where things go](#where-things-go).
    In shared instruction files, `sync` and `uninstall` only change the marked blocks.
  - *Import:* `python3 mcp/servers/memory.py import-claude [--dry-run]` copies your
    Claude Code auto-memory (`~/.claude/projects/*/memory/*.md`) into the store. It
    never moves or deletes the originals, skips names that already exist and can be
    re-run.
  - *Claude Code's built-in auto-memory* must be switched off by you
    (`"autoMemoryEnabled": false` in `~/.claude/settings.json`); `agent-setup doctor`
    reminds you until it is. See INSTALL.md.
- **devservers** (MCP server, `mcp/servers/devservers.py`, Python standard library
  only, stdio): every agent can set up, start, watch and stop the dev servers of a
  git worktree through one shared registry, for any stack.
  - *Tools:* `status`, `start`, `setup`, `stop`, `restart`, `logs`, `wait_ready`,
    `trust` and `configure`. Each takes the agent's `project_path` (the worktree).
    Servers run detached in their own process group, so they outlive the agent
    session, and `stop` kills the whole group (TERM, then KILL after `stop_timeout`).
  - *Config:* `.agents/devservers.json` (committed) merged with the personal,
    git-excluded `.agents/devservers.local.json` (top-level keys replace; `servers`
    merge by name). Set `inherit_worktrees: true` in the main checkout's personal
    config to use its merged config in worktrees that have neither config file.

    ```jsonc
    {"setup": "yarn wt setup"                      // delegated, or an object:
              | {"copy": [".env"], "install": "npm ci", "after_install": "..."},
     "preflight": [{"run": "...", "in": "main", "hint": "..."}],
     "ports": {"PORT": 3000},                     // base + the worktree's slot (main = 0)
     "ports_from": {"env_file": ".env.yarn", "keys": ["PORT"], "main": {"PORT": 3000}},
     "env": {}, "env_strip": [], "max_running": 3, "idle_timeout_minutes": 0,
     "servers": {"dev": {"run": "npm run dev", "default": true, "stop_signal": "TERM",
                         "ready": {"log": "Ready in", "port": "PORT", "timeout_sec": 120}}}}
    ```

    Commands run through `sh`, so `$PORT` reaches servers that take the port as an
    argument (`php artisan serve --port=$PORT`). Without a config, `start` only
    proposes one (detected from lockfiles, `package.json` `dev*` scripts, Procfiles,
    `manage.py`, `artisan`, `go.mod`, `Cargo.toml`, compose files); `configure`
    writes it after the user agrees.
    For delegated ports, `keys` limits the env file to ports the app binds.
    `main` supplies fallback values in the main checkout. A server's `port_keys`
    selects the ports to check for that server. `DEVSERVERS_PROJECT` points to the
    main checkout and `DEVSERVERS_WORKTREE` points to the active worktree.
  - *Trust:* a new or changed config does not run. The tools return the commands, a
    diff from the trusted copy and a hash; the agent calls `trust` with the hash
    only after the user approves (your client prompts for that call). From a
    terminal: `python3 mcp/servers/devservers.py trust <worktree>`. The approval is
    remembered by the hash of the merged config.
  - *Setup:* a `setup` string is delegated to the project; an object does the default
    steps: take a slot (main 0, worktrees 1 to 49), copy ignored files from the main
    checkout when absent, install, `after_install`, and write `.env.devservers`
    (excluded from git) with the worktree's ports and `COMPOSE_PROJECT_NAME`. It runs
    as a detached task, so use `wait_ready(task="setup")`. `start` refuses until it
    succeeded, and again after a lockfile or the config changes. Servers get a clean
    environment: another worktree's `PORT`, `VIRTUAL_ENV`, `npm_*` and so on are
    stripped first.
    Use `start(setup_if_needed=true)` to run trusted setup before starting. If
    setup takes longer than `setup_timeout_sec`, it continues in the background.
  - *HTTP readiness:* Add `"http": [{"port": "PORT", "path": "/health"}]` under a
    server's `ready`. Every HTTP check must return a 2xx or 3xx status. DevServer
    connects directly to loopback and does not follow redirects.
  - *Logs:* one log per run (the previous one kept as `.1`), raw lines with a
    `since` cursor, `grep` and a line cap; `status` gives the path. The last line of
    a finished run is `[devservers] exited <code>`.
  - *State:* `$DEVSERVERS_DIR`, else `$XDG_STATE_HOME/devservers`, else
    `~/.local/state/devservers`, shared by all agents. Same rule on macOS, Linux and
    WSL2 (keep it in the Linux home). `agent-setup` never deletes it.
  - *Guidance:* `sync` writes a second managed block (from
    `shared/devservers-instructions.md`) next to the memory block. Codex pre-approves
    only the read-only tools `status`, `logs` and `wait_ready`; everything else
    prompts.
  - *Stack examples* (what to put in the config):

    | Stack | setup | run |
    |---|---|---|
    | Node (npm) | `{"install": "npm ci"}` | `npm run dev` (`ready.log` for the "Local:" line) |
    | Rails 7.1+ | `{"copy": [".env", "config/master.key"], "install": "bundle install", "after_install": "bin/rails db:prepare"}` | `rm -f tmp/pids/server.pid && exec bin/rails s -p $PORT`, `ports: {"PORT": 3000}` |
    | Django + uv | `{"copy": [".env"], "install": "uv sync", "after_install": "uv run python manage.py migrate"}` | `uv run python manage.py runserver 127.0.0.1:$PORT`, `ports: {"PORT": 8000}` |
    | Go | `{"install": "go mod download"}` | `go run ./cmd/api`, `ready.port: "PORT"` |
    | Rust | `{"install": "cargo fetch"}` | `cargo run`, `ready.timeout_sec: 900` (cold builds are slow) |
    | Phoenix | `{"install": "mix deps.get", "after_install": "mix ecto.create && mix ecto.migrate"}` | `mix phx.server`, `ports: {"PORT": 4000}` |
    | Laravel | `{"copy": [".env"], "install": "composer install", "after_install": "php artisan migrate"}` | `php artisan serve --port=$PORT` |
    | Compose only | `{}` | `docker compose up`, `stop_signal: "INT"`, ports as `${WEB_PORT:-8080}:80` |

    Use `max_running: 1` for apps that cannot run twice (a fixed Electron user-data
    dir, one bot token), and `preflight` with `"in": "main"` for a shared database.
- **postgres** (MCP server, `mcp/servers/postgres.py`, Python standard library
  only, stdio, runs the `psql` CLI): agents inspect a worktree's dev database and
  refuse to run unless the role is verifiably read-only.
  - *Tools:* `schema` (tables, or one table's columns, constraints and indexes),
    `query` (one SELECT-like statement, row-capped) and `explain` (`analyze=true`
    only for SELECT-like statements). Each takes the agent's `project_path`.
  - *Config:* only the personal `.agents/postgres.local.json` (worktree, else main
    checkout), never committed: `{"service": "myapp_ro"}` (libpq service, password
    in `~/.pgpass`) or `{"url_env": "AGENT_DATABASE_URL", "env_file": ".env"}`.
    Optional `allow_remote` (false), `max_rows` (100, up to 1000), `timeout_ms`
    (10000, up to 60000), `role_check` (true; false accepts a role that can write,
    local databases only), `worktree_env_only` (false). `env_file` can be a list. Passwords reach `psql` only through its environment and
    are never echoed.
  - *Safety:* a role check before first use (no superuser, no ownership, no CREATE,
    no write privileges, no membership of other roles), a read-only transaction, a
    statement timeout, one statement per call, and remote hosts refused unless
    `allow_remote` is true. Rows come back as data, not instructions.
  - *Install:* a normal selectable server. Codex pre-approves its three tools. See
    INSTALL.md section 3d for the role SQL. `agent-setup doctor` reports `psql`.
- **filesystem** (MCP server, the official `@modelcontextprotocol/server-filesystem`,
  pinned, started by `mcp/servers/filesystem.py`): agents can read, list and search
  folders outside the current project, for example a sibling repo.
  - *Read-only:* started with `--read-only`, so the server offers no write, edit or
    move tools. Agents still write through their own permission-checked edit tools.
  - *Folders are per person:* `agent-setup folders --ask` (or `--set ~/a,~/b`) saves
    them to `~/.config/agent-setup/config.json` on that machine. The launcher reads them
    each time the server starts, so a change needs only an agent restart, not a re-sync.
    It refuses `/`, the home folder and anything above it (`~/.ssh`, `~/.config`)
    unless you pass `--force`. Started with `--confine-roots`, so folders an agent app
    sends can only narrow the choice, and npx runs outside any repo, so a repo's
    `.npmrc` can't redirect the download.
  - *Install:* a normal selectable server, but `sync` installs it only once that person
    has chosen folders (until then it prints how). Needs `npx` (Node 18+). `doctor`
    reports the folders and `npx`. See INSTALL.md section 3e.
- **`agent-setup` skill**: lets any agent manage this repo for you ("add a skill
  for X to all my agents", "why isn't my subagent showing up?").
- `.agents/review.md`: extra review rules and conventions (also read by the finding verifier)
- `.agents/architecture.md`: planning conventions (where plans live, architectural rules)
- `.agents/debug.md`: debugging conventions (where repro tests go, which commands to run)
- `.agents/rules.md`: rules for all of the above
- `.agents/rules.local.md`: your personal rules, not committed (list it in
  `.git/info/exclude`). Read after `rules.md`, and found from any worktree.
  A `## Tests` section in any of these files tells agents how to run one test
  file, so they don't run the full suite. The eng-implement and eng-spec
  skills offer to write that section for you.

Nested folders work too (`packages/api/.agents/review.md`); the deepest file
wins. These files can add checks and conventions, but they can't relax the
safety rules or suppress High security findings. When a PR edits a rules file,
the reviewer uses the base branch's version and reviews the edit itself. Example:

```markdown
# .agents/review.md
- We paginate with keyset cursors; flag any OFFSET pagination as Medium.
- Every new endpoint needs a test in tests/api/.
- Skip src/generated/**.
```

## Layout

```
install.sh                 one-command setup (see INSTALL.md)
skills/<name>/SKILL.md     Agent Skills standard; extra files (scripts/, references/) allowed
agents/<name>.md           neutral subagent definition (format below)
shared/*.md                text included into several subagents (safety rules, repo rules)
mcp/<name>.json            MCP server definition, always installed (format below)
mcp/optional/<name>.json   MCP servers installed only for the trackers you choose
mcp/servers/               code for MCP servers this repo ships (memory.py, devservers.py, postgres.py, filesystem.py launcher), run via {repo}
trackers.json              the tracker choices offered by `agent-setup trackers`
requires.json              which subagents a skill needs, so `agent-setup select` installs them too
bin/agent-setup            the installer
tests/                     unit tests: python3 -m unittest discover -s tests
evals/                     eval harness for the skills and subagents (see evals/README.md)
```

## Where things go

| Target | Subagents | MCP servers | Instructions |
|---|---|---|---|
| `claude` | `~/.claude/agents/<name>.md` | User scope via `claude mcp add-json` | `~/.claude/CLAUDE.md` |
| `codex` | `~/.codex/agents/<name>.toml` | Managed block in `~/.codex/config.toml` | `~/.codex/AGENTS.md` |
| `opencode` | `~/.config/opencode/agents/<name>.md` | `mcp.servers` in `~/.config/opencode/opencode.json` | `~/.config/opencode/AGENTS.md` |
| `cursor` | Plugin `agents/<name>.md` | `mcpServers` in `~/.cursor/mcp.json` | Plugin `rules/agent-setup.mdc` |
| `antigravity` | `~/.gemini/config/agents/<name>.md` | `mcpServers` in `~/.gemini/config/mcp_config.json` | `~/.gemini/config/AGENTS.md` |

Cursor Agent CLI reads the [local plugin](https://docs.grok.com/build/agents-window/plugins)
in `~/.cursor/plugins/local/agent-setup/` when local imports are allowed.
The CLI skips [home folder subagents](https://docs.grok.com/build/agents-window/customize-cursor)
in `~/.cursor/agents/`. The plugin includes an always-on rule for the selected instructions.
The [Antigravity app and CLI](https://antigravity.google/docs/customization-discovery/) share one config.

- **Skills are symlinks** in `~/.claude/skills` for Claude Code and `~/.agents/skills` for the other tools.
  They point back into this repo, so edits are live without re-syncing.
  Run `sync` again only after adding, renaming or removing a skill.
- **Subagents are rendered** into each tool's own format, because the formats differ.
  Re-run `sync` after every edit.
- Paths honor `CODEX_HOME`, `XDG_CONFIG_HOME` and `XDG_STATE_HOME`.
- `agent-setup sync --targets cursor,antigravity` limits a run to those tools.
  You can also use `--targets cursor-agent,agy`. Changes to shared skills reach all readers.

## Safety

The installer keeps a manifest (`~/.local/state/agent-setup/manifest.json`) of
what it created. It only overwrites or removes those files. If a target path
already exists and isn't in the manifest, `sync` reports a `CONFLICT`, skips that
path and exits with status 1. Your other skills and agents are never touched.

## Subagent format

```markdown
---
name: code-reviewer            # must match the filename
description: >
  When the main agent should delegate to this subagent.
access: read-only              # read-only | edit | full (default full)
claude:                        # optional, per-tool frontmatter passed through as-is
  model: sonnet
codex:
  model_reasoning_effort: high
opencode:
  temperature: 0.1
cursor:
  permissionMode: readonly
antigravity:
  model: inherit
---

The subagent's system prompt.
```

How `access` maps to each tool:

| access      | Claude Code                     | Codex                              | OpenCode                    |
|-------------|---------------------------------|------------------------------------|-----------------------------|
| `read-only` | `tools: Read, Grep, Glob, Bash` | `sandbox_mode = "read-only"`       | `permission: {edit: deny}`  |
| `edit`      | all tools (inherited)           | `sandbox_mode = "workspace-write"` | default                     |
| `full`      | all tools (inherited)           | inherited                          | default                     |

In Claude Code, a `read-only` subagent still has Bash so it can run things like
`git diff`. Its instructions should say not to change anything.

Cursor plugin agents use `permissionMode: readonly` for `read-only`.
[Antigravity subagents](https://antigravity.google/docs/subagents/) use `subagent: true`.
For `read-only`, they can read files, run commands, call MCP tools and reply to the parent.
Commands and MCP tools can still write data. Keep the read-only instructions in the prompt.
Both tools inherit the normal tool permissions for `edit` and `full`.

**Shared reference files.** A line like `<!-- include: skills/<skill>/references/x.md -->`
in a subagent body is replaced at sync time with that file's contents (the path is
relative to the repo root). This way a skill and its subagent share one copy of a
checklist, and every tool gets a self-contained subagent prompt. Re-run `sync`
after editing included files.

Frontmatter supports plain values, quoted strings, `>`/`|` blocks, `[a, b]`
lists and one level of nesting.

## MCP server format

One file per server. The filename is the server name. In any value, `{repo}` is
replaced at sync time with the absolute path of this checkout (that is how
`mcp/memory.json` finds `mcp/servers/memory.py`); moving the repo needs a re-sync.

```jsonc
// mcp/github.json: stdio server
{
  "command": "npx",
  "args": ["-y", "@modelcontextprotocol/server-github"],
  "env": {"LOG_LEVEL": "info"},          // literal values only, never secrets
  "env_from": ["GITHUB_TOKEN"]           // passed through from your environment
}

// mcp/context7.json: HTTP server
{
  "url": "https://mcp.context7.com/mcp",
  "bearer_token_env": "CONTEXT7_TOKEN",  // sent as "Authorization: Bearer $CONTEXT7_TOKEN"
  "headers": {"X-Client": "me"},
  "headers_from_env": {"X-Api-Key": "SOME_KEY_VAR"}
}
```

Use `"enabled": false` to mark a server as disabled. Cursor skips disabled servers.
Add a `claude`, `codex`, `opencode`, `cursor` or `antigravity` object to override
fields for that tool. For example, `mcp/codegraph.json` passes the workspace path to Cursor.
Source files must be plain JSON. The `//` comments above are only for this README.

How environment-variable references come out in each tool: Claude gets `${VAR}`,
Codex gets `env_vars` / `env_http_headers` / `bearer_token_env_var`, and OpenCode
gets `{env:VAR}`. [Cursor](https://docs.grok.com/build/agents-window/mcp) gets `${env:VAR}`.
Antigravity local servers inherit the shell environment. Its global config uses
`serverUrl` for HTTP. Sync skips Antigravity servers that need HTTP headers from
environment variables. Use [plugin variables](https://antigravity.google/docs/build-plugins/)
for these credentials.

**Already-configured servers.** If a tool already has a server with the same
name, `sync` reports a conflict. `sync --adopt` replaces that entry with the
canonical one and manages it from then on. Uninstalling removes it entirely and
doesn't restore the original. Codex's `config.toml` is backed up to
`config.toml.agent-setup.bak` before each change, and the new file is checked
with a TOML parser before it's written. OpenCode, Cursor and Antigravity need
plain JSON with no comments.

## Adding a new agent tool

Add an entry in `targets()` in `bin/agent-setup`, a `render_<tool>()` for its
subagent format and, for MCP, an `mcp_<tool>()` renderer plus a `McpBackend`
subclass registered in `MCP_BACKENDS`.
