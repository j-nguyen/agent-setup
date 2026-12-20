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
                   f"Plans: `{ag.WORK_LS}`.\nHash: `{ag.PLAN_HASH}`.\nNo shell variables or `$(...)`; they get refused.\n")

    def test_drifted_stage_write_fails(self):
        cmd = ag.STAGE_WRITE.format(stage="review").replace("&& cat", "&&  cat")
        with self.assertRaisesRegex(ValueError, "stage-file command"):
            self.check(f"`{cmd}`\n")

    def test_drifted_plans_lookup_fails(self):
        with self.assertRaisesRegex(ValueError, "work-dir lookup"):
            self.check("`printenv AGENT_PLANS_DIR`\n")

    def test_drifted_plan_hash_fails(self):
        cmd = ag.PLAN_HASH.replace("cut -c1-12", "cut -c1-8")
        with self.assertRaisesRegex(ValueError, "plan hash command"):
            self.check(f"`{cmd}`\n")

    def test_shell_expansion_fails(self):
        for cmd in ("`d=$(mktemp -d)`", "`echo ${HOME}`"):
            with self.subTest(cmd=cmd), self.assertRaisesRegex(ValueError, "gets refused"):
                self.check(cmd + "\n")


class SkillCopyTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.skills = []
        for name in ("a", "b"):
            d = self.root / "skills" / name
            (d / "references").mkdir(parents=True)
            (d / "SKILL.md").write_text(f"---\nname: {name}\ndescription: d\n---\nbody\n")
            (d / "references" / "t.md").write_text("same\n")
            self.skills.append((name, d))
        self.copies = {"t.md": ["a", "b"]}

    def tearDown(self):
        self._tmp.cleanup()

    def check(self, requires=None):
        ag.validate_skill_copies(self.skills, requires or {}, [self.root], self.copies)

    def write_skill(self, body: str) -> None:
        (self.skills[1][1] / "SKILL.md").write_text("---\nname: b\ndescription: d\n---\n" + body)

    def test_repo_skills_pass(self):
        ag.validate_skill_copies(ag.load_skills())

    def test_clean_temp_skills_pass(self):
        self.check()

    def test_drifted_copy_fails(self):
        (self.skills[1][1] / "references" / "t.md").write_text("different\n")
        with self.assertRaisesRegex(ValueError, "identical copy"):
            self.check()

    def test_path_into_another_skill_fails(self):
        self.write_skill("Read `../a/references/x.md`.\n")
        with self.assertRaisesRegex(ValueError, "path into another skill"):
            self.check()

    def test_skill_placeholder_path_fails(self):
        self.write_skill("Follow `../<skill>/SKILL.md`.\n")
        with self.assertRaisesRegex(ValueError, "path into another skill"):
            self.check()

    def test_dotted_url_passes(self):
        self.write_skill("See github.com/.../issues/<n> for it.\n")
        self.check()

    def test_skill_in_requires_fails(self):
        with self.assertRaisesRegex(ValueError, "must not require other skills"):
            self.check({"skills/b": ["skills/a"]})

    def test_orchestrator_word_fails(self):
        for word in ("herdr", "Orca"):
            with self.subTest(word=word):
                self.write_skill(f"Start it in {word}.\n")
                with self.assertRaisesRegex(ValueError, "orchestrator"):
                    self.check()

    def test_orchestrator_word_inside_another_word_passes(self):
        self.write_skill("An orchestration layer and a corcas.\n")
        self.check()


if __name__ == "__main__":
    unittest.main()


class SkillMapTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.src = Path(self._tmp.name) / "skills-instructions.md"

    def tearDown(self):
        self._tmp.cleanup()

    def test_repo_map_matches_skills(self):
        ag.validate_skill_map(ag.load_skills())

    def test_missing_skill_fails(self):
        self.src.write_text("- Plan a change: `eng-plan`\n")
        with self.assertRaisesRegex(ValueError, "add a line for eng-review"):
            ag.validate_skill_map([("eng-plan", Path()), ("eng-review", Path())], self.src)

    def test_unknown_skill_fails(self):
        self.src.write_text("- Plan a change: `eng-plan`\n- Old: `eng-discover`\n")
        with self.assertRaisesRegex(ValueError, "eng-discover"):
            ag.validate_skill_map([("eng-plan", Path())], self.src)
