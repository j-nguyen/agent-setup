# Plan: CSV output for `tally report`

**Status:** Accepted
**Date:** 2026-11-29
**Scope:** Small: one flag on one command.

## Goal
`tally report --csv` prints the per-project report as CSV for spreadsheets.

## Requirements
- R1: `report --csv` prints a header row and one row per project (project, hours, entries, share).
- R2: Without `--csv` the text table is unchanged.

## Current state
- `report` builds a `Report` with `reports.by_project` and prints it with `render.report_table` (`tally/cli.py`).
- CSV conversion already exists: `serialize.to_csv(rows)` in `tally/serialize.py` turns a list of dataclasses
  into CSV text, and `export` could use it later.

## Decisions
- **D1:** Add a `--csv` flag to the `report` subparser and branch in `cmd_report`.
- **D2:** Produce the CSV by calling the existing `serialize.to_csv(report.rows)`; add no new module.

## Implementation steps
1. In `tally/cli.py`, add `--csv` to `report` and branch in `cmd_report` to print `serialize.to_csv(report.rows)`.
   *Done when:* `python3 -m unittest tests.test_cli` passes with the new test.
2. In `tests/test_cli.py`, add a test that runs `report --csv` through `main(argv)` and checks the header row.
   *Done when:* the test passes.

## Test plan
- Unit: `report --csv` header and one data row; `report` without the flag is unchanged.

## Risks
| Risk | Likelihood | Mitigation |
|---|---|---|
| Notes with commas break CSV | Low | rows hold no free text |

## Conformance checklist
- [ ] C1: `--csv` is a flag on `report` only (D1, step 1)
- [ ] C2: CSV comes from `serialize.to_csv`; no new module (D2, step 1)
- [ ] C3: The text table is the default output (R2, step 1)

## Deviation log
