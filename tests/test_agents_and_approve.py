import subprocess
import sys
import unittest

sys.dont_write_bytecode = True
from sandbox import SandboxCase


class AgentsAndApproveTest(SandboxCase):
    def setUp(self):
        super().setUp()
        self.claude = self.home / ".claude/CLAUDE.md"
        self.codex = self.home / ".codex/AGENTS.md"

    def propose(self, line):
        text = (self.mem / "CORE.md").read_text() + line + "\n"
        (self.mem / "proposals/CORE.md").write_text(text)

    def test_damaged_agent_file_does_not_stop_sync(self):
        self.codex.write_text(self.codex.read_text().replace("<!-- AI-MEMORY:END -->", ""))
        self.append("- rule")
        self.assertEqual(self.sync(), 0)
        self.assertEqual(self.sync(), 0)
        self.assertTrue(self.remote_has("- rule"))
        out = self.status()
        self.assertRegex(out, r"\[broken\]\s+~/\.codex/AGENTS\.md")
        self.assertRegex(out, r"\[mounted\]\s+~/\.claude/CLAUDE\.md")
        self.assertRegex(out, r"FAILING .*~/\.codex/AGENTS\.md")
        self.assertEqual(len(self.notifications()), 1)

    def test_overlapping_problems_notify_once_each(self):
        self.codex.write_text(self.codex.read_text().replace("<!-- AI-MEMORY:END -->", ""))
        self.reject_pushes()
        self.append("- rule")
        for _ in range(7):
            self.sync()
        self.assertEqual(len(self.notifications()), 2)

    def test_status_shows_stale_block_and_changes_nothing(self):
        self.claude.write_text(self.claude.read_text().replace("## Core", "## Old"))
        (self.mem / "stray.txt").touch()  # makes the protected check fail
        before = sorted((p.name, p.stat().st_mtime_ns) for p in self.state.iterdir())
        out = self.status()
        self.assertRegex(out, r"\[stale\]\s+~/\.claude/CLAUDE\.md")
        self.assertIn("DIRTY / BLOCKED", out)
        self.assertEqual(before, sorted((p.name, p.stat().st_mtime_ns) for p in self.state.iterdir()))
        self.assertEqual(self.notifications(), [])

    def test_approve_applies_and_syncs(self):
        self.propose("- new core rule")
        code, out = self.approve("y")
        self.assertEqual(code, 0, out)
        self.assertIn("and synced", out)
        self.assertIn("- new core rule", self.claude.read_text())

    def test_approve_does_not_claim_sync_when_push_fails(self):
        self.reject_pushes()
        self.propose("- new core rule")
        code, out = self.approve("y")
        self.assertEqual(code, 0, out)
        self.assertIn("NOT synced yet", out)
        self.assertIn("- new core rule", (self.mem / "CORE.md").read_text())

    def test_long_diff_tells_how_to_leave_the_pager(self):
        self.propose("\n".join(f"- new core rule {n}" for n in range(60)))
        code, out = self.approve("y", term="xterm-256color", before=[("q = finish reading and answer", "q")])
        self.assertEqual(code, 0, out)
        self.assertIn("- new core rule 59", self.claude.read_text())

    def test_second_approve_points_at_the_open_one(self):
        self.propose("- new core rule")
        first = subprocess.Popen(["bash", "-c", "exec -a memory-approve sleep 60"])
        self.addCleanup(first.wait)
        self.addCleanup(first.kill)
        (self.state / "sync.lock").mkdir()
        (self.state / "sync.lock/pid").write_text(f"{first.pid}\n")
        r = self.run_cmd([str(self.bin / "ai-memory"), "approve"])
        self.assertEqual(r.returncode, 1)
        self.assertIn("already open in another window", r.stderr)
        self.assertIn(f"pid {first.pid}", r.stderr)

    def test_status_and_check_report_content_problems(self):
        self.assertIn("Content:       OK", self.status())
        self.append("- undated rule")
        self.assertIn("Content:       1 problem(s)", self.status())
        r = self.run_cmd([str(self.bin / "ai-memory"), "check"])
        self.assertEqual(r.returncode, 1)
        self.assertRegex(r.stdout, r"topics/notes\.md:\d+: no \[YYYY-MM-DD\]")

    def test_approve_refuses_secret(self):
        self.propose("- server 192.168.1.20")
        code, out = self.approve("y")
        self.assertEqual(code, 1, out)
        self.assertIn("blocked by secret scan", out)
        self.assertNotIn("192.168", (self.mem / "CORE.md").read_text())


if __name__ == "__main__":
    unittest.main()
