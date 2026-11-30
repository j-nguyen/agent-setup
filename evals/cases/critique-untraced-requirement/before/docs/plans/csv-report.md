# Plan: CSV output for `tally report`

**Status:** Accepted
**Date:** 2026-11-29
**Scope:** Small: one flag on one command.

## Goal
`tally report --csv` prints the per-project report as CSV for spreadsheets.

## Requirements
- R1: `report --csv` prints a header row and one row per project (project, hours, entries, share).
- R2: Without `--csv` the text table is unchanged.
- R3: The CSV ends with a `TOTAL` row carrying the total hours, matching the text table, because finance
  imports the last row as the invoice total.

## Current state
- `report` builds a `Report` with `reports.by_project` and prints it with `render.report_table` (`tally/cli.py`).
- `reports.by_project` already sorts rows by hours, descending, then by project name (`tally/reports.py`).
- `tally/serialize.py` has only `to_data` and `to_json`; nothing writes CSV yet.

## Decisions
- **D1:** Add a `--csv` flag to the `report` subparser and branch in `cmd_report`.
- **D2:** Add `report_csv(report) -> str` to `tally/serialize.py`, next to `to_json`, using the stdlib `csv`
  module with an `io.StringIO`. No third-party dependency, no new module.

## Implementation steps
1. In `tally/serialize.py`, add `report_csv`: header `project,hours,entries,share`, then one row per `ReportRow`.
   *Done when:* a unit test in `tests/test_serialize.py` checks the header and one data row.
2. In `tally/cli.py`, add `--csv` to `report` and branch in `cmd_report` to print `serialize.report_csv(report)`.
   *Done when:* `python3 -m unittest tests.test_cli` passes with a new test that runs `report --csv`
   through `main(argv)` and checks the header row.

## Test plan
- Unit: header and one data row (step 1).
- CLI: `--csv` prints the header (R1); the existing `test_report_table` still passes (R2).

## Risks
| Risk | Likelihood | Mitigation |
|---|---|---|
| Project names with commas break rows | Low | `csv.writer` quotes them |

## Conformance checklist
- [ ] C1: `--csv` is a flag on `report` only (D1, step 2)
- [ ] C2: CSV is written by `serialize.report_csv` with the stdlib `csv` module (D2, step 1)
- [ ] C3: The text table is the default output (R2, step 2)

## Deviation log
