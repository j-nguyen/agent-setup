## Discovery file format

The coordinator writes `<work dir>/<key>-discovery.md` (relative to the repo root). `<key>` is the lowercase
ticket ID, else a kebab-case slug of the ticket title (eng-plan reuses it as the plan
slug). Write it in ONE call with the plain command in the skill's step 6; don't read it back or rewrite it.

**Keep it to about 20 lines plus the ticket text.** It is an index for later stages, not a
second copy of your relay: one line per item, no paragraphs, nothing the subagent's report
already holds. Write the file first, then the chat relay; don't write the same
text twice.

```markdown
# Discovery: <KEY> <title>
**Ticket:** <ID + URL, or "pasted"> (<tracker>)   **Kind:** <bug | investigation | feature | chore>   **Repo:** <branch> <short sha>
**Verdict:** <the subagent's verdict line, copied exactly>
**Root cause / lands in:** <file:line, or the scout's "where it lands" in one line>
**Repro:** <the repro command and test path, bugs only>
**Size:** <the scout's size and why, features only>
**Triage:** <diagnose: the Cause line with its confidence; baseline: Usage, Errors and Risks for the change in one line each; or "skipped: <reason>">
**Suspect change:** <the triage Timeline line, or "none found">
**Evidence:** <"none found", or one line per source used: type, source, what it showed>
**Missing evidence:** <needed types with no source, and how to connect one, or "none">
**DB queries:** <"none", or the triage Queries, one per line, with what confirms or rules out>
**Triage vs repro:** <"agree", or one line on how they differ>
**Open questions:** <one line each, or "none">
**Next:** <eng-plan | fix then eng-verify | close as not a bug>

## Ticket text
<Always, for an ID or a pasted ticket: the description and acceptance criteria verbatim,
plus only the comments that add or change a requirement (author, date, verbatim). Later
stages read this instead of refetching. Leave out discussion that changes nothing.>
```

Copy the subagents' verdict lines and stamps exactly. Don't paste its report.
