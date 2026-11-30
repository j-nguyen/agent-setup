"""evals/run.py --prune: keeps the newest runs of each kind and never touches named entries."""
import importlib.util
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("eval_run_under_test", REPO / "evals" / "run.py")
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)


class PruneTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.results = Path(self._tmp.name) / "results"
        self.results.mkdir()
        self._saved = run.RESULTS, run.HERE
        run.RESULTS, run.HERE = self.results, Path(self._tmp.name)
        for name in ("20261114-235959", "20261115-000001", "20261129-120000",
                     "implement-20261117-100000", "implement-20261129-100000",
                     "browser-20261115-121513-173108", "ab-old-master"):
            (self.results / name).mkdir()
        (self.results / "arch.log").write_text("x")

    def tearDown(self):
        run.RESULTS, run.HERE = self._saved
        self._tmp.cleanup()

    def prune(self, keep, yes):
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(run.prune(keep, yes), 0)
        return out.getvalue()

    def left(self):
        return sorted(p.name for p in self.results.iterdir())

    def test_lists_without_deleting_by_default(self):
        out = self.prune(1, yes=False)
        self.assertIn("would remove results/20261114-235959", out)
        self.assertEqual(len(self.left()), 8)

    def test_keeps_newest_per_kind_by_date_then_time(self):
        self.prune(1, yes=True)
        self.assertEqual(self.left(), ["20261129-120000", "ab-old-master", "arch.log",
                                       "browser-20261115-121513-173108", "implement-20261129-100000"])

    def test_keep_zero_removes_every_run_but_not_named_entries(self):
        self.prune(0, yes=True)
        self.assertEqual(self.left(), ["ab-old-master", "arch.log"])

    def test_negative_keep_is_refused(self):
        with redirect_stdout(io.StringIO()):
            self.assertEqual(run.prune(-1, True), 2)


if __name__ == "__main__":
    unittest.main()
