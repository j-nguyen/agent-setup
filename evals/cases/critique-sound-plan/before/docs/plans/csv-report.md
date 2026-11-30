# Plan: CSV output for `tally report`

**Status:** Accepted
**Date:** 2026-11-29
**Scope:** Small: one flag on one command.

## Goal
`tally report --csv` prints the per-project report as CSV for spreadsheets.

## Requirements
- R1: `report --csv` prints a header row and one row per project (project, hours, entries, share).
- R2: Without `--csv` the text table is unchanged.
- R3: `--since` and `--until` filter the CSV the same way they filter the table.

## Current state
- `report` builds a `Report` with `reports.by_project` and prints it with `render.report_table` (`tally/cli.py`).
- `reports.by_project` already sorts rows by hours, descending, then by project name (`tally/reports.py`).
- `ReportRow.share` is a fraction from 0 to 1, not a percentage (`tally/models.py`); the table formats it with `%`.
- `tally/serialize.py` has only `to_data` and `to_json`; nothing writes CSV yet.
- The period options come from `_add_period`, which `report` already uses, and `cmd_report` passes them to
  `store.load` and `reports.by_project`.

## Decisions
- **D1:** Add a `--csv` flag to the `report` subparser and branch in `cmd_report`.
- **D2:** Add `report_csv(report) -> str` to `tally/serialize.py`, next to `to_json`, using the stdlib `csv`
  module with an `io.StringIO`. No third-party dependency, no new module.
- **D3:** Write `share` as the raw fraction (for example `0.6667`) so spreadsheets can format it; no TOTAL row
  (it would break sorting and sums in a spreadsheet).

## Implementation steps
1. In `tally/serialize.py`, add `report_csv`: header `project,hours,entries,share`, then one row per `ReportRow`.
   *Done when:* a unit test in `tests/test_serialize.py` checks the header and a row with a comma in the
   project name is quoted.
2. In `tally/cli.py`, add `--csv` to `report` and branch in `cmd_report` to print `serialize.report_csv(report)`.
   *Done when:* `python3 -m unittest tests.test_cli` passes with a new test that runs
   `report --csv --since 2026-11-01` through `main(argv)` and checks `acme` shows 1.5 hours (its
   October entry is left out).

## Test plan
- Unit: header, quoting, and `share` as a fraction (step 1).
- CLI: `--csv` with `--since` (R1, R3); the existing `test_report_table` still passes (R2).

## Risks
| Risk | Likelihood | Mitigation |
|---|---|---|
| Project names with commas or quotes break rows | Low | `csv.writer` quotes them; tested in step 1 |
| Excel reads `share` as text in some locales | Low | out of scope; document the fraction format in `--help` |

## Conformance checklist
- [ ] C1: `--csv` is a flag on `report` only (D1, step 2)
- [ ] C2: CSV is written by `serialize.report_csv` with the stdlib `csv` module (D2, step 1)
- [ ] C3: `share` is the raw fraction and there is no TOTAL row (D3, step 1)
- [ ] C4: The text table is the default output (R2, step 2)
- [ ] C5: `--since`/`--until` apply to the CSV (R3, step 2)

## Deviation log
