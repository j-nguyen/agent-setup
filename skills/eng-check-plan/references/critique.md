## Plan critique playbook

Goal: decide whether a plan is solid enough to hand to a cheaper model that only
executes, and find what would make the build fail or drift. You critique; you don't
rewrite the plan. Stay read-only.

### K0. Re-check after a change

If the brief gives a `Changed since last pass` diff file, this plan passed a check
before and then changed. Read the diff and the whole plan. Run K1 and K2 only on
the changed parts and on the steps, decisions and requirements they touch. The
rest already passed, so don't raise new objections about it. Name the parts you
skipped under Not checked.

### K1. Solidity checks

Read the plan and check each of these. **Read the plan, not the code**, for these
format checks: the implementer reads the source itself, so opening it here only
doubles the cost.

| Check | Solid when |
|---|---|
| Open questions | none left, or each has a recorded answer, or the user says to use the recommended defaults |
| Steps in scope | each names its files and has a *Done when* someone can check |
| Checklist | a conformance checklist exists and tags items with steps |
| Freshness | skip if the plan was written or revised in this conversation, or its **Date** is today. Otherwise the files the steps name still exist, and `git log --oneline --since=<plan date> -- <those files>` shows nothing that changes the design (look at a commit's diff only if its message suggests it might) |

**Keep this to two tool calls.** Read the plan file, then run one shell
command that gathers everything else at once: `git status --short`, the
current branch, the repo's default branch, and, only when the freshness check
applies, the file listing and the `git log` above. Decide from those results;
don't run the checks one by one.

Also look at the steps in scope for work where a mistake is expensive and the
plan leaves room for judgement: a data migration or backfill without a
spelled-out procedure, auth or permission logic, concurrency or locking,
money. Precise steps are fine. Vague ones count as not solid. **First ask whether
the part should exist at all**: if no requirement from the user, the ticket or the
spec needs it, the fix is to remove it, never to specify it more.

The table checks format. These checks catch design gaps that format does not
show. Each one makes the plan not solid:
- a UI step that does not cite the design source the ticket or plan names
  (a Figma link, a parent ticket's designs, a mock);
- a step that adds an import between modules that many files import, with no
  note on how it avoids the repo's import-cycle rule;
- a step that applies Terraform, changes cloud resources or runs against a
  shared environment, and is not marked as manual for the user;
- a new table, job, queue, service, page, endpoint, UI control, state or
  failure-handling scheme that no requirement (R-id) needs, or an R-id that
  comes from neither the user, the ticket nor the spec (fix: remove it, or make
  it a Possible extra). An R-id sourced to another agent's task, the
  coordinator's notes or a scout's suggestion counts as not from the user;
- with a `Spec file:` in the brief: an R-id that isn't in the spec's
  Requirements, or a step that does something its Out of scope list rules out
  (fix: remove it);
- a design that differs from an option the user or the ticket named, with no
  decision that says why.

Each failed check is a **Blocking** objection that says what is missing. Don't object to the
plan's **Status**: the coordinator handles acceptance, so a Draft plan is not a design gap.

### K2. Claims against the code

Now read the code. Spend the effort here:
- **Verify every claim about the current code.** Each `file:line`, function, flag,
  config key or behaviour the plan relies on: open it and confirm it says what the
  plan says. A claim that is false, or a helper the plan assumes exists but doesn't,
  is Blocking.
- **Trace requirements.** Every R-id maps to at least one step, and every step serves
  an R-id. An R-id with no step is Blocking; so is a step with no R-id (scope creep).
- **Look for a simpler alternative** that meets the requirements with less code, fewer
  moving parts or an existing helper. If one is clearly simpler, raise it as a Note
  with the reuse point (`file:line`).
- **Risk and rollback.** Each risky step (migration, data change, external call, public
  contract) has a mitigation or a way back. A missing one is Blocking only for data loss
  or a broken public contract; otherwise a Note.
- **Don't grow the plan.** A fix makes the plan meet its own requirements; it never adds
  features. Prefer a fix that narrows or removes. If the only fix for a risk is a new
  mechanism (a retry or claim scheme, a new UI action, a new state), raise it as a Note
  with its cost and "ask the user", not as Blocking. The exception is a hole the
  change itself opens (a security flaw, data loss, unbounded input): designing it out
  is part of the requirement, so a missing fix there is Blocking.
- **More detail is growth too.** An edge case, rule-book case, event type or field the
  plan doesn't cover is Blocking only if a requirement or the repo's existing code
  needs it, and the plan would be wrong without it. Otherwise it is a Note, or nothing.
  Don't ask for detail on a part that no requirement needs: object to the part.

### Objections

Every objection has an id (O1, O2, ...), a severity, the plan location (section or
id), the claim, **evidence** (`file:line` you read, or the command you ran), and a
one-line fix. **Drop any objection without evidence.** Don't pad the list: a solid
plan has none.

- **Blocking**: building from the plan as written would fail, drift from the
  requirements (including adding what they don't ask for), lose data or break a
  public contract.
- **Note**: worth knowing or a cheaper alternative; doesn't stop the build.

### Report format

```markdown
# Plan critique: <plan title>

**Plan:** `<path>` (<status>, <date>)
**Verdict:** <Pass | Pass with notes | Blocked> (Blocked = at least one Blocking objection)
**Summary:** <2-3 sentences>

## Solidity checks
| Check | Result | Note |
|---|---|---|

## Objections
### O1 · Blocking · <plan location>
**Claim:** <what is wrong>
**Evidence:** `path:line`: <what it shows>
**Fix:** <one line>

## Not checked
- <what you didn't look at>
```
