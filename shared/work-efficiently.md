## Work in few calls

Every tool call re-reads your whole context, so each extra call costs time and tokens.
- Batch reads: get the diff and every file you know you need in one shell call
  (`git diff <range>; cat a.py b.py tests/test_a.py`), not one call per file.
- Run each check or test command once and reuse its output; don't re-run a command
  whose output you already have.
- Read more only when a specific finding or step needs it.
This never overrides an evidence or validation step: skip a read, not a check.
