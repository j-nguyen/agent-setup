#!/usr/bin/env python3
"""Start the official Filesystem MCP server, read-only, on the folders this person chose.

Each agent's config runs this launcher instead of a fixed folder list, so every machine
uses its own folders: `agent-setup folders --ask` saves them to
~/.config/agent-setup/config.json (honors XDG_CONFIG_HOME) and the next agent restart
picks them up. No re-sync needed. Standard library only.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

# Pinned so an upstream release can't change what runs without a commit here.
PACKAGE = "@modelcontextprotocol/server-filesystem@2.4.1"
SETTING = "filesystem_folders"


def config_file() -> Path:
    xdg = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(xdg) / "agent-setup" / "config.json"


def chosen_folders() -> list[str]:
    try:
        cfg = json.loads(config_file().read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return []
    folders = cfg.get("settings", {}).get(SETTING, [])
    return [f for f in folders if isinstance(f, str) and f] if isinstance(folders, list) else []


def work_dir() -> Path:
    """A folder no project controls, for npx to run in.

    npm reads `.npmrc` and `node_modules` from the folder it starts in and its parents, and
    agents start this launcher inside whatever repo they work in. Running npx there would let a
    cloned repo's `.npmrc` point the download at another registry, or plant its own package.
    """
    xdg = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(xdg) / "agent-setup" / "filesystem-mcp"


def command(npx: str, folders: list[str]) -> list[str]:
    # --read-only: the server registers only its read/list/search tools.
    # --confine-roots: folders an agent app sends (MCP roots) can only narrow the chosen
    # folders; without it they replace them.
    # `--` ends the options, so no folder name is read as a flag.
    return [npx, "-y", PACKAGE, "--read-only", "--confine-roots", "--", *folders]


def main() -> int:
    folders = chosen_folders()
    present = [f for f in folders if Path(f).is_dir()]
    for f in folders:
        if f not in present:
            print(f"filesystem MCP: skipping {f}: not a folder", file=sys.stderr)
    if not present:
        print("filesystem MCP: no folders chosen. Run `agent-setup folders --ask`, "
              "then restart the agent.", file=sys.stderr)
        return 1
    npx = shutil.which("npx")
    if not npx:
        print("filesystem MCP: npx not found; install Node.js 18 or newer.", file=sys.stderr)
        return 1
    wd = work_dir()
    wd.mkdir(parents=True, exist_ok=True)
    os.chdir(wd)
    os.execv(npx, command(npx, present))
    return 1  # not reached


if __name__ == "__main__":
    sys.exit(main())
