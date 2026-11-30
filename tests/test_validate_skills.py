"""validate's checks on skill text: copied commands stay identical, no refused shell syntax."""
import tempfile
import unittest
from pathlib import Path

import test_instructions_block as base

ag = base.load_installer()


class SkillTextTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name) / "demo"
        self.dir.mkdir()

    def tearDown(self):
        self._tmp.cleanup()

    def check(self, body: str) -> None:
        (self.dir / "SKILL.md").write_text("---\nname: demo\ndescription: d\n---\n" + body)
        ag.validate_stage_writes([("demo", self.dir)])

    def test_repo_skills_pass(self):
        ag.validate_stage_writes(ag.load_skills())

    def test_canonical_commands_pass(self):
        self.check(f"Write with `{ag.STAGE_WRITE.format(stage='review')}` … `EOF`.\n"
                   f"Plans: `{ag.PLANS_LS}`.\nNo shell variables or `$(...)`; they get refused.\n")

    def test_drifted_stage_write_fails(self):
        cmd = ag.STAGE_WRITE.format(stage="review").replace("|| echo", "||  echo")
        with self.assertRaisesRegex(ValueError, "stage-file command"):
            self.check(f"`{cmd}`\n")

    def test_drifted_plans_lookup_fails(self):
        with self.assertRaisesRegex(ValueError, "plans-root lookup"):
            self.check("`printenv AGENT_PLANS_DIR`\n")

    def test_shell_expansion_fails(self):
        for cmd in ("`d=$(mktemp -d)`", "`echo ${HOME}`"):
            with self.subTest(cmd=cmd), self.assertRaisesRegex(ValueError, "gets refused"):
                self.check(cmd + "\n")


if __name__ == "__main__":
    unittest.main()
