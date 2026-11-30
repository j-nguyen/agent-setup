## Discovery file format

The coordinator writes `<work dir>/<key>-discovery.md` (relative to the repo root). `<key>` is the lowercase
ticket ID, else a kebab-case slug of the ticket title (eng-plan reuses it as the plan
slug). Write it in ONE call with the plain command in the skill's step 6; don't read it back or rewrite it.

**Keep it to about 15 lines plus the ticket text.** It is an index for later stages, not a
second copy of your relay: one line per item, no paragraphs, nothing the subagent's report
already holds. Write the file first, then the chat relay; don't write the same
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

## Ticket text
<Always, for an ID or a pasted ticket: the description and acceptance criteria verbatim,
plus only the comments that add or change a requirement (author, date, verbatim). Later
stages read this instead of refetching. Leave out discussion that changes nothing.>
```

Copy the subagent's verdict line and stamp exactly. Don't paste its report.
