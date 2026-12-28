# Briefs for a bug or an investigation

For the coordinator. Fill in each brief and send it to the subagent.

## Log triage: `log-investigator`

Don't check for log sources yourself:
the subagent checks its own tools and returns early with "no sources" when it has none.
Send:

```
Mode: <diagnose | baseline>
Log sources: <work dir>/log-sources.md if step 1 listed it, else "none"
Existing feature: <baseline only: its name, and the entry points or paths if known>
Repository: <absolute path>   Branch/commit: <current ref>
Ticket <ID> (<tracker>): <title>   URL: <url>
Description (verbatim):
<description>
Comments (verbatim, oldest first, with author and date):
<comments>
Ids: <error issue, event, trace, user, record, request ids from the ticket, or "none">
Environment: <production | staging | as stated>   Window: <from the ticket, else "last 7 days" (diagnose) or "last 30 days" (baseline)>
Return the report in the format from your instructions.
```

Run it in the foreground. If it fails, retry once. Then follow `references/observability.md`
yourself and note that it ran inline.

## Reproduce: `debugger`

```
Mode: reproduce
Repository: <absolute path>   Branch/commit: <current ref>
Ticket <ID> (<tracker>): <title>   URL: <url>   State/Priority/Labels: <...>
Description (verbatim):
<description>
Comments (verbatim, oldest first, with author and date):
<comments>
Attachments: <titles + urls>   Linked PRs/branches: <list>
Evidence (from log triage; leads, not proof):
<the triage report's Window, Cause, Ids, Timeline, Evidence, Against and Repro leads lines,
verbatim; or "none found (<types>)">
Constraints: dependency installs <allowed|not allowed>; local services <allowed|not allowed>; <other>
Uncommitted changes in working tree: <yes/no>
Scratch dir: <work dir>/debug/<key>
Return the report in the format from your instructions.
```
