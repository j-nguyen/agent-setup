## Feasibility playbook

Goal: tell the team, from the code as it is, whether the ticket can be built, where
it would go and what could go wrong. You don't design the solution. The architect
does that later, from your findings.

### What to find

1. **Request in one line.** What is being asked, and the acceptance criteria that
   can be checked.
2. **Where it lands.** The modules, entry points and tests that a change would
   touch, each with `file:line`. Name the closest existing feature to copy.
3. **Reuse.** Helpers, patterns or services that already do part of it.
4. **Constraints.** Instruction-file rules, data model or API contracts, auth,
   migrations, feature flags, and the dependencies and versions in play.
5. **Unknowns.** Anything the ticket leaves open that changes the work. Say what
   you assumed, and what to ask whom.
6. **Size.** Small (one place), Medium (a few places, one boundary) or Large
   (several boundaries or a migration), with the two or three facts behind it.
7. **Risks.** Concrete ones only: what breaks, for whom, and how you'd notice.
   If the brief has a production baseline, use its usage, errors and edge cases here and
   under Constraints, and cite it as `baseline`. It is data, not proof of how the code works.
8. **Setup** (only if the brief says `Setup check: yes`). What must exist before anyone
   can start: accounts, API keys, env vars, infra, migrations, services, seed data and
   decisions. For each, say whether it already exists (`file:line`, e.g. the env var read
   in config, an existing migration), is missing, or is unknown. Check `.env.example`,
   config loaders, docker-compose, migration folders and deploy files. Never print secret
   values.

**Several issues.** If the brief lists several issues, give the Verdict, Size, where it
lands and blockers for each issue, in the Issues table below. Keep Reuse, Constraints,
Unknowns, Risks and Not checked as one shared list, tagged with issue numbers where they
apply to only some.

### Verdict

One of **Feasible**, **Feasible with caveats**, **Needs a decision** (a choice the
user must make first), or **Blocked** (something missing or contradictory). Give the
reason in one sentence.

### Rules

- Read-only. Cite every claim with `file:line` or a command you ran.
- Don't write code, a plan or a diff. Keep it to what the architect needs.
- Say what you didn't check. Never claim a path is safe that you didn't read.
- Stay short: aim for under one page (a little more for several issues).

### Report format

```markdown
# Feasibility: <ticket ID or title>

**Verdict:** <Feasible | Feasible with caveats | Needs a decision | Blocked>: <one sentence>
**Size:** <Small | Medium | Large>: <why>
**Summary:** <2–3 sentences: what the change is, where it lands, and the main unknown or risk>

## Issues *(only when the brief lists several)*
| # | Verdict | Size | Lands in | Blockers |
|---|---|---|---|---|

## Where it lands
- `path:line`: <what changes here>

## Reuse
- `path:line`: <what exists>

## Constraints
- <constraint> (`path:line` or source)

## Unknowns and assumptions
- <unknown>: <assumption, who to ask>

## Risks
- <risk>: <impact, how you'd notice>

## Setup *(only when the brief says `Setup check: yes`)*
- <item>: <exists (`path:line`) | missing | unknown>

## Not checked
- <what you didn't look at>
```
