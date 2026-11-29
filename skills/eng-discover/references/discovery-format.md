## Discovery file format

The coordinator writes this file; the subagents don't. Save it as
`.agents/work/<key>-discovery.md` (relative to the repo root), where `<key>` is the lowercase
ticket ID, else a kebab-case slug of the ticket title (eng-plan reuses it as the plan slug).
Read this file once, when you write; never re-read it. It is never committed: step 1 of the skill already
created `.agents/work/` and git-excluded it. Write it in one call with the file-writing tool.

(If `.git` is a file, a worktree: skip the exclude and tell the user to add that line to
the main checkout's `info/exclude`.) Then write the template below, filled in, with the
file-writing tool or a plain heredoc to that relative path, in ONE call, and don't read it
back or rewrite it.

Keep it short: later stages read it instead of the whole conversation.

```markdown
# Discovery: <KEY> <title>

**Ticket:** <ID + URL, or "pasted"> (<tracker>)   **State:** <state>
**Kind:** <bug | feature | chore>   **Date:** <YYYY-MM-DD>
**Repo:** <name> @ <branch> <short sha>

## Summary
<2-3 sentences: what is asked, what you found, what happens next>

## Requirements and acceptance criteria
- <from the ticket, verbatim where it matters>

## Ticket text (bugs)
<the verbatim description and every comment with author and date, so eng-verify can brief
the debugger from this file; or, if you can't keep it, the ID and URL to refetch it>

## Labels, versions, linked PRs
<one line each, as in the tracker>

## Evidence sources (bugs)
| Type | Source | Used? | What it found |
|---|---|---|---|

Missing: <each needed type with no source, and how to connect one>

## Findings
- Bug: the debugger's `**Verdict:**` line, root cause with `file:line`, the repro
  command and where the repro test is.
- Feature or chore: the scout's verdict, size, where it lands, unknowns and risks.

## Open questions
- <question>: <who can answer>

## Next
<the stage to run next: eng-plan for a feature, a fix and eng-verify for a reproduced bug, or "close as not a bug">
```

Copy the subagent's verdict line and stamp exactly. Don't paste its whole report;
name where the full one is (the repro folder) or offer it on request.
