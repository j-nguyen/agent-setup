---
name: agent-setup
description: >
  Manage the user's shared skills, subagents and MCP servers that are installed into
  Claude Code, Codex, OpenCode, Cursor Agent CLI and Google Antigravity. Other agents
  can read the shared skills in ~/.agents/skills.
  Use when the user asks to install, add, create, update, remove or list a skill,
  subagent or MCP server "for all my agents" / "globally" / "in agent-setup", asks to
  sync or check their agent setup, or asks why a shared skill or subagent isn't showing up.
---

# Manage agent-setup

The user keeps one source repo for the skills, subagents and MCP servers that all
of their coding agents share. A `sync` command installs everything into each
tool's global config. **Never hand-edit the installed copies** in `~/.claude`,
`~/.codex`, `~/.config/opencode`, `~/.agents`, `~/.cursor` or `~/.gemini/config`.
Change the source repo, then sync.

## Find the repo

This skill lives inside that repo, so its directory is a symlink into it. Resolve the real path:

```sh
realpath <path to this SKILL.md>
<that path without /skills/agent-setup/SKILL.md>/bin/agent-setup status
```

If `agent-setup` is on PATH, `agent-setup status` prints the source path too.
Read the repo's `AGENTS.md` before changing anything. It has the conventions and
the file formats.

## Common tasks

| User wants | Do |
|---|---|
| A new skill | `agent-setup new skill <name>`, write `skills/<name>/SKILL.md`, then validate + sync. If it starts a subagent, add that link to `requires.json` (e.g. `"skills/<name>": ["agents/<agent>"]`), and likewise if it reads another skill's files |
| A new subagent | `agent-setup new agent <name>`, write `agents/<name>.md` (set `access:`), then validate + sync |
| A new MCP server | `agent-setup new mcp <name>`, edit `mcp/<name>.json` (env var *names* only, never secret values), then validate + sync |
| Change an existing one | edit its source file in the repo, then validate + sync. For an existing skill or subagent, run its evals (`python3 evals/run.py --cases …`, see `evals/README.md`) and compare with the previous results |
| Remove one | confirm with the user first, naming what will be deleted. Then delete its source, remove its `requires.json` lines, and run `agent-setup sync` (sync prunes what it installed) |
| Update from upstream | `git pull` in the repo, then validate, `sync --dry-run`, and sync. Tracker and item choices are kept; tell the user about any new items `sync` skipped |
| Choose ticket trackers | ask the user which ones they use, then `agent-setup trackers --set github,jira` (or `none`), then sync |
| Install only some items | ask which ones, then `agent-setup select --only a,b` (or `--skip a,b`), then sync. A skill also installs the subagents it needs (`requires.json`) |
| Stop installing one item | `agent-setup select --remove <name>`, then sync. Sync removes only what it installed for that item |
| Start installing one item | `agent-setup select --add <name>`, then sync |
| Sync without questions | `agent-setup sync --yes`. It skips new items and prints the `select --add` command. Tell the user about them |
| Check the setup | `agent-setup doctor` |
| Sync Cursor Agent and Antigravity only | `agent-setup sync --targets cursor,antigravity`. Use the same targets in the preview. |
| See what's installed | `agent-setup status` |

Always run these in order: `agent-setup validate`, then `agent-setup sync
--dry-run`, then show the user the preview. Run `agent-setup sync` once it
looks right.

## Rules

- **Conflicts**: if the dry run shows `CONFLICT`, something with that name
  already exists and isn't managed by agent-setup. Stop and ask the user. Only
  use `sync --adopt` (MCP servers only) when they say to take it over.
- **Sign-ins** open a browser. Ask the user to run `/mcp` in Claude Code or Antigravity,
  `codex mcp login <name>`, `opencode mcp auth <name>` or `cursor-agent mcp login <name>`.
- **Secrets** never go in the repo. Reference environment variables (`env_from`,
  `bearer_token_env`, `headers_from_env`).
- **Commits**: never commit, amend or push for the user (they sign their own commits); leave changes uncommitted unless they ask for that commit in this session.
- After a sync, remind the user to restart open agent sessions to pick up new skills or subagents.
