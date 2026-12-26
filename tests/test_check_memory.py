import datetime
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))
from check_memory import find_problems

TODAY = datetime.date(2026, 3, 31)
CORE = "- Writing code → `~/ai-memory/topics/coding.md`\n- L1 (`topics/*.md`), receipt `topics/<file>`\n"
GOOD = "# Coding\n\n## Style [2026-01-01]\n- **Naming**: use full words in public names.\n\n## Other\n- Keep functions short and flat. [2026-01-02]\n"


class CheckMemoryTest(unittest.TestCase):
    def check(self, core=CORE, journal="", **topics):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / "topics").mkdir()
            (repo / "journal").mkdir()
            (repo / "CORE.md").write_text(core, encoding="utf-8")
            (repo / "journal/2026-03.md").write_text(journal, encoding="utf-8")
            for name, text in {"coding": GOOD, **topics}.items():
                (repo / f"topics/{name}.md").write_text(text, encoding="utf-8")
            return find_problems(repo, TODAY)

    def assert_one(self, problems, *parts):
        self.assertEqual(len(problems), 1, problems)
        for part in parts:
            self.assertIn(part, problems[0])

    def test_clean(self):
        self.assertEqual(self.check(journal="- [2026-03-01] Maybe prefers tabs.\n"), [])

    def test_undated_rule(self):
        self.assert_one(self.check(coding=GOOD + "- Prefer early returns.\n"), "topics/coding.md:8", "YYYY-MM-DD")

    def test_file_without_route(self):
        self.assert_one(self.check(notes="# Notes\n"), "topics/notes.md", "never says when to load")

    def test_route_without_file(self):
        self.assert_one(self.check(core=CORE + "- Servers → `topics/infra.md`\n"), "topics/infra.md", "does not exist")

    def test_duplicates(self):
        for rule in ("- Keep functions short and very flat. [2026-02-01]\n", "- **Naming**: something else entirely. [2026-02-01]\n"):
            with self.subTest(rule=rule):
                self.assert_one(self.check(coding=GOOD + rule), "topics/coding.md:8", "duplicate of topics/coding.md")

    def test_promoted_journal_entry_left_behind(self):
        self.assert_one(self.check(journal="- [2026-03-01] Keep functions short and flat.\n"), "journal/2026-03.md:1", "duplicate")

    def test_old_journal_entry(self):
        self.assertEqual(self.check(journal="- [2026-03-01] Maybe prefers tabs.\n"), [])
        self.assert_one(self.check(journal="- [2026-02-28] Maybe prefers tabs.\n"), "older than 30 days")

    def test_machine_or_project_specific(self):
        for text in ("Logs are in /Users/someone/logs", "The vault is `someone/vault`", "See github.com/someone/vault"):
            with self.subTest(text=text):
                self.assert_one(self.check(coding=GOOD + f"- {text}. [2026-02-01]\n"), "only makes sense")

    def test_general_code_spans_are_fine(self):
        rule = "- Use `flowchart TD`, `classDef` / `subgraph`, `origin/main` and `src/app.py`. [2026-02-01]\n"
        self.assertEqual(self.check(coding=GOOD + rule), [])


if __name__ == "__main__":
    unittest.main()
