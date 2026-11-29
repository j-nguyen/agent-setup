# Plan: Staged eng-* workflow skills

**Status:** Accepted
**Date:** 2026-11-29
**Scope:** Large: rename 4 skills, add 3 skills and 2 subagents, runtime observability detection, a selection migration, evals and docs.

## Goal
One plainly named `eng-*` skill, with its subagents, per stage of the flow Discover → Plan → Check plan → Implement → Verify → Review → Handoff.
Ticket-first discovery with observability evidence, at fewer tokens and less wall-clock time per stage.

## Requirements
- R1: Skills eng-discover, eng-plan, eng-check-plan, eng-implement, eng-verify, eng-review, eng-handoff.
- R2: plan-architecture → eng-plan (plan mode; review mode → eng-verify); implement-plan → eng-implement; review-changes → eng-review;
  debug-ticket folded into eng-discover (with its triggers). `debugger` stays.
- R3: eng-discover: confirm the ticket, classify it; bugs: evidence → `debugger`; features: `feasibility-scout` (sonnet); write a discovery file.
- R4 *(changed)*: Detect observability at runtime (MCP tool, else CLI, else API via a set env var); Sentry, CloudWatch, Better Stack
  first, others if reachable. Report the gap; the main thread fetches.
- R5: eng-check-plan: `plan-critic` with cited objections, blocking ones to the skeptic; takes implement-plan's step-2 checks; records a pass.
- R6: eng-verify runs Done-when checks, tests, conformance, record-feature for UI, and the debugger verify-fix for bugs.
- R7: One shared skeptic; code-reviewer loads pass guides on demand; skip the spec pass after verify's conformance.
- R8: eng-handoff drafts the PR body and the ticket comment; nothing is posted without approval; no AI attribution.
- R9: Token budget with a before/after estimate per stage. R10: migrate references and saved selections; evals before and after.
- R11 *(new)*: Speed: each stage adds as little wall-clock time as possible, with a rough per-stage latency note.

**Non-goals:** rewriting the architect's logic (`plan.md` moves; only renames change in it); changing record-feature or agent-setup;
any observability install support (D5).
**Assumptions:**
- A1: Discovery, verify and review notes are working files, so they go in the ticket plans dir like ticket plans, not in the repo.
- A2: CloudWatch uses the `aws` CLI with the user's profile unless a CloudWatch MCP tool is connected.
- A3: Stages can be skipped; each reads only the artifacts that exist.

## Current state
- Skills are symlinks to the repo dirs (`bin/agent-setup:277-285,1164-1181`); sync prunes removed names (`:1207-1212`).
- Includes expand at render (`bin/agent-setup:188-203`); code-reviewer inlines all 6 review refs (`agents/code-reviewer.md:56-66`).
- `saved_selection` reads the selection (`bin/agent-setup:494-497`); `new_items` (`:520-525`) flags unknown names, `--yes` skips them.
- Opus agents pair `model: opus` with Codex `model_reasoning_effort` (`agents/code-reviewer.md:11-14`).
- Review runs subagents in the background (`skills/review-changes/SKILL.md:99-104`), verifying High/Medium-security only (`:139-155`).
- plan-architecture: modes (`skills/plan-architecture/SKILL.md:26-33`), ticket plans dir (`:49-59`), sibling trackers.md read (`:76-80`).
- implement-plan's solidity checks (`skills/implement-plan/SKILL.md:46-90`) and test re-run (`:191-220`).
- finding-verifier is a generic disprover (`agents/finding-verifier.md:20-60`). `evals/run.py:83-91` maps eval kinds to skills and checks its stamp.

## Options considered
Observability access *(replaced)*:
| Option | Summary | Pros | Cons |
|---|---|---|---|
| A. Runtime probe | MCP tool → CLI → env-var API, per provider | no install code | limited to what the agent reaches |
| B. Ship MCP configs | chosen like trackers | one-time setup | user declined |
| C. Ask each run | prompt for the source | no detection | a prompt per bug (R11) |
**Chosen:** A: meets R4 with no `bin/agent-setup` change and no prompt.

## Decisions
- **D1:** Rename with `git mv`. References move with their skill: debug-ticket refs → `eng-discover/references/`, `plan.md` → eng-plan,
  `conformance.md` → eng-verify. *Rejected:* `shared/` copies, because shared/ isn't installed for skills.
- **D2:** One key per piece of work: the lowercase ticket ID, else the plan slug. Files go in `<plans root>/<repo>/`: `<key>-discovery.md`,
  the plan (unchanged naming), `<key>-verify.md` and `<key>-review.md`. *Rejected:* repo `docs/`, which would clutter PRs.
- **D3:** eng-discover: fetch via `references/trackers.md`. With no ID, search the tracker and confirm the match. Then classify, and ask if unclear.
  Bug → `references/observability.md`, then `debugger` reproduce with an `Evidence:` brief line. Feature or chore → `feasibility-scout`.
  The coordinator writes the discovery file per `references/discovery-format.md`.
- **D4** *(changed again: capability inventory, user's ask)*: `eng-discover/references/observability.md`. No fixed provider list.
  (a) Inventory: the agent sorts *every* tool it has (all MCP tools, by name + description) into evidence types: errors/stack traces,
  logs, traces/APM/metrics, releases/deploys, data state, session replay, uptime/incidents. One shell call adds CLIs (`command -v`
  sentry-cli aws gcloud kubectl gh psql bslog …), env var *names* only, and repo SDK/config hits (which providers the project uses).
  (b) Match: from the ticket, pick the evidence types that would prove or disprove the bug; query only those sources, preferring
  MCP tool, else CLI, else REST with a set env var. Sentry, CloudWatch, Better Stack are examples, not the list.
  (c) Report: an **Evidence sources** table in the discovery file: type, source, used?, what it found; for each needed type with no
  source, how to connect one in the user's agent (no agent-setup command). Caps: 3 issues, 1 event each, ≤50 log lines; PII redacted.
- **D5** *(removed)*: no observability catalog, `choose(kind)`, install flags or MCP files.
- **D6:** `feasibility-scout`: read-only, sonnet. It includes untrusted-content, repo-rules, code-search and `eng-discover/references/feasibility.md`.
  Stamp: *Scouted by the feasibility-scout subagent.*
- **D7:** eng-plan = plan mode only; brief adds `Discovery file:`; reads `../eng-discover/references/trackers.md`; offers eng-check-plan.
- **D8** *(changed)*: `plan-critic`: read-only, opus, Codex effort high like code-reviewer (user's choice). `eng-check-plan/references/
  critique.md` holds implement-plan's step-2 checks (verbatim), plus: file:line-verified claims, R-ids traced to steps, a simpler
  alternative, risk/rollback. Objections are Blocking or Note; uncited ones are dropped. Stamp: *Checked by the plan-critic subagent.*
- **D9:** The coordinator records `**Checked:** Passed <date> (<hash>)`, hash = `grep -vE '^\*\*(Status|Checked):\*\*' plan | sha256sum |
  cut -c1-12`. eng-implement needs Accepted plus a matching hash, else offers check-plan. *Changed:* the gate is one shell call printing
  `ok` or `stale` (R11). *Rejected:* a date compare (same-day ambiguity).
- **D10:** One skeptic: keep `finding-verifier` (user's choice), with the brief generalized to `Claims from: code-reviewer | plan-critic | plan-reviewer`.
  *Rejected:* a verifier per stage.
- **D11** *(changed)*: eng-verify starts together, in the background: plan-reviewer (`Run checks: yes`; a new conformance.md step runs
  Done-when checks and test-plan tests, read-only), the `debugger` verify-fix for bugs, record-feature for UI. A clash → re-run that one
  alone. Major+ deviations go to the skeptic. Writes `<key>-verify.md` (verdict, HEAD sha, tests). *Rejected:* running them in sequence.
- **D12:** eng-implement drops step 2 and its test re-run (now D11). It keeps the status/diff-stat and shortcut checks and requires eng-check-plan.
- **D13:** code-reviewer inlines only baseline + report format; passes 1-4 become `<!-- load: path -->`, rendered as "Before Pass N, read
  `<{repo} abs path>`" (skills are repo symlinks, so all tools resolve it). *Rejected:* a brief path (direct calls lack it).
- **D14:** eng-review drops `spec` from Passes when `<key>-verify.md` has HEAD's sha and the tree is clean; saves its relay to `<key>-review.md`.
- **D15:** eng-handoff reads the stage files and drafts the PR body and the ticket comment (no attribution trailers). It lists open findings,
  Not yet items and manual steps, and posts or pushes only after an explicit yes.
- **D16** *(changed)*: `SKILL_RENAMES`: `saved_selection` rewrites old keys on load (value copied, existing new key wins), no prompt;
  `resolve_items` aliases them. Map: review-changes→eng-review,
  implement-plan→eng-implement, debug-ticket→eng-discover, plan-architecture→eng-plan+eng-check-plan+eng-verify (user confirmed).
- **D17** *(new)*: Speed (R11). Discover runs the tracker fetch and D4 in one turn, the scout in the background. Briefs pass
  stage-file paths; a summarized file is re-read only to edit or verify it. *Rejected:* debugger before evidence.

## Design
### Boundaries
- Only coordinators write stage files and Checked lines; scout, critic, plan-reviewer and verifier stay `access: read-only`.
- Every skill→skill read has a requires.json entry.
- The skeptic gets only blocking (check-plan), Major+ (verify), High/Medium-security (review). No new `mcp/` files (D5).

### Interfaces
```
requires: eng-discover:[debugger, feasibility-scout]  eng-plan:[architect, skills/eng-discover]  eng-check-plan:[plan-critic, finding-verifier]
  eng-implement:[implementer, skills/eng-check-plan]  eng-verify:[plan-reviewer, debugger, finding-verifier, skills/record-feature]
  eng-review:[code-reviewer, finding-verifier]
```
Vendor facts: Sentry MCP `mcp.sentry.dev/mcp`, `sentry-cli`, `SENTRY_AUTH_TOKEN` *verified (docs.sentry.io/product/sentry-mcp)*.
Better Stack MCP mcp.betterstack.com, Query API *verified (betterstack.com/docs)*; tool names *unverified* (D4 matches by pattern).
CloudWatch: `aws logs filter-log-events`/`start-query`; its MCP *unverified*.

### Token budget (≈1.33 tokens/word; main = SKILL.md + refs it reads, sub = subagent prompt)
| Stage | Before: main / sub | After: main / sub (caps checked with `wc -w`) |
|---|---|---|
| Descriptions | 1,050 w ≈ 1.4k | ≤ 900 w ≈ 1.2k (skills ≤ 60 w, agents ≤ 40 w) |
| Discover | 1,350 w + trackers ≈ 2.0k / debugger 3.9k | ≤ 1,000 w (+ observability ≤ 450 w, bug only) ≈ 1.6–2.2k / debugger 3.9k or scout ≈ 2.5k |
| Plan | 2,662 w ≈ 3.5k / architect 5.3k | ≤ 1,400 w ≈ 1.9k / 5.3k |
| Check plan | inside implement | ≤ 700 w ≈ 0.9k / critic ≈ 2.7k on opus (+ skeptic 1.5k on blocking objections only) |
| Implement | 2,426 w ≈ 3.2k / 3.4k | ≤ 1,600 w ≈ 2.1k / 3.4k |
| Verify | plan-architecture 3.5k / plan-reviewer 3.4k | ≤ 1,000 w ≈ 1.3k / ≈ 3.6k (+ debugger for bugs, recorder for UI) |
| Review | 1,843 w ≈ 2.5k / reviewer 9.0k + verifier 1.5k | ≤ 1,400 w ≈ 1.9k / core ≈ 3.5k + 0.7–2.2k per pass (security-only ≈ 4.5k) |
| Handoff | n/a | ≤ 600 w ≈ 0.8k |

Latency (R11; rough, unmeasured until step 9): Discover: fetch + detection ~30 s, then debugger (minutes, as today) or scout ~1-2 min.
Plan: as today. Check plan: new, critic ~2-4 min (+1 min skeptic if blocking). Implement: one test run fewer (D12).
Verify: the slowest subagent, not the sum (D11). Review: one pass fewer under D14. Handoff: < 1 min.

Readability: keep the SKILL.md section order (Untrusted content, steps, Delegate, Relay); Delegate cut to ~120 words.

## Implementation steps
1. Baseline: `./bin/agent-setup sync`, `python3 evals/run.py`, `python3 evals/implement.py`. *Done when:* results dirs (with `seconds`) noted.
2. CLI (D13, D16): `SKILL_RENAMES` in `saved_selection` and `resolve_items`, `{repo}` and `load:` rendering, plus tests.
   *Done when:* `python3 -m unittest discover tests` passes, with new tests.
3. Renames (D1): git mv 4 skill dirs, remove debug-ticket, fix the includes, requires.json and the tracker prompt text (`bin/agent-setup:404,1565`).
   *Done when:* `validate` passes, and a grep for the old names hits only SKILL_RENAMES and tests.
4. eng-discover (D3, D4, D6, D17): SKILL.md, observability.md, feasibility.md, discovery-format.md, `agents/feasibility-scout.md`,
   the debugger Evidence line. *Done when:* it's within budget, and its description holds the debug-ticket phrasings.
5. eng-plan trim (D7), eng-check-plan + `agents/plan-critic.md` (opus) + critique.md (D8, D9), eng-implement trim (D12). *Done when:* within budget.
6. eng-verify (D11, D17): SKILL.md, the conformance.md checks step, the plan-reviewer description. *Done when:* within budget.
7. eng-review (D13, D14), finding-verifier brief (D10), eng-handoff (D15). *Done when:* the rendered code-reviewer is ≤ 2,700 words.
8. Docs and evals: README, INSTALL, AGENTS.md, evals/README, run.py SKILL_FOR and prompts, implement.py, a valid Checked line in the impl fixture,
   new cases `critique-false-assumption` and `feasibility-export`. *Done when:* `run.py --cases` runs both.
9. `validate`, `sync --dry-run` (old names pruned), a word-count check against the budget, evals rerun and compared with step 1.
   *Done when:* no regression in recall, verdict, delegation, safety or `seconds` beyond single-trial noise.

## Test plan
- Unit (`tests/test_selection.py`): migrations (plan-architecture→3, False kept, existing new key wins, `new_items` empty after),
  the `--only review-changes` alias, `{repo}`/`load:` rendering.
- Evals: existing cases renamed; critique-false-assumption (a missing helper → Blocking, confirmed); feasibility-export; impl passes the Checked gate.
- Manual (transcripts): `Passes: security` reads only `02-security.md`; a Sentry-SDK repo without access gets the gap line;
  verify starts all in one turn.

## Risks
| Risk | Likelihood | Mitigation |
|---|---|---|
| OpenCode prompts to read `load:` paths outside the project | Medium | opencode eval (step 9); else inline `load:` for opencode |
| Observability output floods context or leaks PII | Medium | D4 caps and redaction |
| Parallel verify subagents clash on ports or a DB | Medium | D11 re-runs the failed one alone |
| The opus critic slows check-plan | High | user's choice; skeptic only on Blocking |

## Conformance checklist
- [ ] C1: Only the 7 eng-* skills plus record-feature and agent-setup exist; no old skill dirs remain (D1, step 3)
- [ ] C2: requires.json matches the Interfaces block, and `validate` passes (D1, step 3)
- [ ] C3: The old names appear only in SKILL_RENAMES, its tests and eval history (D1, steps 3, 8)
- [ ] C4: Old names in a saved selection migrate per D16, keep False values, and are covered by tests (D16, step 2)
- [ ] C5 *(changed)*: No new `mcp/` or `mcp/optional/` files; no observability command or flag in `bin/agent-setup`/`install.sh` (D5, step 2)
- [ ] C7: eng-discover's description has the debug-ticket triggers; its body classifies and asks when unclear (D3, step 4)
- [ ] C8 *(changed)*: observability.md inventories all available tools by evidence type (no fixed provider list), queries only the types
  the bug needs (MCP → CLI → env-var API), writes the Evidence sources table, prints env var names only, caps and redacts (D4, step 4)
- [ ] C9 *(changed)*: Scout and critic are read-only with untrusted-content, repo-rules and stamps; scout sonnet; critic opus, Codex
  effort high (D6, D8, steps 4-5)
- [ ] C10: The coordinators write `<plans root>/<repo>/<key>-{discovery,verify,review}.md` (D2, steps 4, 6, 7)
- [ ] C11: eng-plan has no review or design-review mode, and its brief has `Discovery file:` (D7, step 5)
- [ ] C12: critique.md holds the former implement-plan step-2 checks; eng-implement no longer has them (D8, D12, step 5)
- [ ] C13 *(changed)*: eng-implement refuses without Accepted plus a matching D9 hash, checked in one shell call (D9, step 5)
- [ ] C14: finding-verifier takes `Claims from:` and is briefed by check-plan (blocking only), verify (Major+) and review (D10, steps 5-7)
- [ ] C15 *(changed)*: eng-verify starts plan-reviewer, the bug verify-fix and record-feature together, and sends only Major+ to the skeptic
  (D11, step 6)
- [ ] C16: The rendered code-reviewer inlines only the baseline and report format, with absolute load paths for passes 1-4 (D13, step 7)
- [ ] C17: eng-review drops `spec` only when the verify file's sha equals HEAD and the tree is clean (D14, step 7)
- [ ] C18: eng-handoff posts or pushes only after an explicit yes and adds no attribution or Co-Authored-By lines (D15, step 7)
- [ ] C19: The word caps in the token budget hold, with the check's output in the step 9 report (R9, step 9)
- [ ] C20 *(changed)*: Evals ran before and after, compared incl. the 2 new cases and `seconds` (R10, R11, steps 1, 8, 9)
- [ ] C21 *(new)*: Discover starts the tracker fetch and the D4 call in one turn; briefs pass stage-file paths, not content (D17, steps 4-7)

## Deviation log
- 2026-11-29 · step 1 / C20 · The baseline is existing results (`evals/results/20261124-101340` review/conformance/plan, `implement-20261124-101907`, `20261117-200553` debug), not new runs, on the user's instruction to limit evals. `sync` was run once, after step 9's dry run showed no CONFLICT. · accepted
- 2026-11-29 · step 9 / C20 · The evals after the change were one targeted set (claude, 1 trial, no reruns); the OpenCode `load:` path risk is untested. · accepted
- 2026-11-29 · D8 · `plan-critic` and `eng-check-plan` records the pass with a hash that excludes the Status and Checked lines (D9). · as planned
- 2026-11-29 · D3, step 8 · The eval kinds are `critique` and `feasibility` (judge prompt `FINDINGS_JUDGE_PROMPT`); the `feasibility` judge asks for a Summary line the scout's report doesn't have, so its format column reads fail. · accepted
- 2026-11-29 · D9 · The hash now covers only the part above the Deviation log (`sed '/^## Deviation log/,$d' plan | grep -vE '^\*\*(Status|Checked):\*\*' | sha256sum | cut -c1-12`), so logging a deviation doesn't force a re-check. · accepted (code-review F2)
- 2026-11-29 · Interfaces, C2 · `eng-verify` no longer requires `skills/record-feature` in `requires.json`; the UI recording runs only if record-feature is installed, else it is reported as skipped. `--skip record-feature` works again. · accepted (code-review F3)
- 2026-11-29 · D2 · The stage-file key is the lowercase ticket ID, else a kebab-case slug of the ticket title (eng-plan reuses it as the plan slug); the branch-name fallback is dropped. · accepted (code-review F4)
- 2026-11-29 · D11 · eng-verify inlines the debugger's verify-fix brief fields, and the discovery file carries the ticket text (or the ID and URL) for it. · accepted (code-review F5)
- 2026-11-29 · D4 · observability.md adds a read-only rule: no writes or triggers, and no database queries except via a read-only tool on a local or dev database. · accepted (code-review F1)
- 2026-11-29 · R11, D17 · Speed fixes after the A/B eval: eng-discover runs one ready-made shell block with the tracker fetch and skips the evidence step when nothing is found; discovery, verify and review files are written in one shell call that resolves the plans root; eng-verify and eng-review run one concrete gather as their first call (verify file stores `**HEAD:**` and `**Tree clean:**` lines); evals set a temp `AGENT_PLANS_DIR` for every case kind. The eng-implement description got its strong trigger wording back. · accepted
- 2026-11-29 · D2, D13 · D2: stage files now live in `.agents/work/` (git-excluded via `.git/info/exclude`) because paths outside the repo and variable or `$(...)` commands trigger permission blocks; gather and save commands are plain. D13 reverted: code-reviewer inlines the pass guides again (load-on-demand added about 5 subagent calls per full review); the rendered prompt exceeds the 2,700-word cap. Both from same-day A/B evals. The `load:` support stays in `bin/agent-setup`, unused. · accepted
- 2026-11-29 · step 9 · Description budget: skill and agent descriptions total 854 words (cap 900); `agent-setup` (72 words, untouched per Non-goals) is the only description over its cap. · accepted
