## Discovery file format

The coordinator writes `.agents/work/<key>-discovery.md` (relative to the repo root). `<key>` is the lowercase
ticket ID, else a kebab-case slug of the ticket title (eng-plan reuses it as the plan
slug). Write it in ONE call with the plain command in the skill's step 6; don't read it back or rewrite it.

**Keep it to about 15 lines.** It is an index for later stages, not a second copy of
your relay: one line per item, no paragraphs, nothing the subagent's report or the
ticket already holds. Write the file first, then the chat relay; don't write the same
text twice.

```markdown
# Discovery: <KEY> <title>
**Ticket:** <ID + URL, or "pasted"> (<tracker>)   **Kind:** <bug | feature | chore>   **Repo:** <branch> <short sha>
**Verdict:** <the subagent's verdict line, copied exactly>
**Root cause / lands in:** <file:line, or the scout's "where it lands" in one line>
**Repro:** <the repro command and test path, bugs only>
**Size:** <the scout's size and why, features only>
**Evidence:** <"none found", or one line per source used: type, source, what it showed>
**Missing evidence:** <needed types with no source, and how to connect one, or "none">
**Open questions:** <one line each, or "none">
**Next:** <eng-plan | fix then eng-verify | close as not a bug>

<Pasted tickets only (no ID to refetch): the verbatim description and comments, so
eng-verify can brief the debugger. With an ID, leave this out; eng-verify refetches it.>
```

Copy the subagent's verdict line and stamp exactly. Don't paste its report.
