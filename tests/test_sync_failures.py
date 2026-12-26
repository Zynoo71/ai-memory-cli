import sys
import unittest

sys.dont_write_bytecode = True
from sandbox import SandboxCase


class SyncFailureTest(SandboxCase):
    def assert_recovers(self):
        self.assertEqual(self.sync(), 0)
        self.assertIn("Sync state:    OK", self.status())

    def test_healthy(self):
        self.append("- rule")
        self.assertEqual(self.sync(), 0)
        self.assertTrue(self.remote_has("- rule"))
        out = self.status()
        self.assertIn("Sync state:    OK", out)
        self.assertRegex(out, r"Last sync:     \d+s ago")
        self.assertEqual(self.notifications(), [])

    def test_rejected_push_notifies_once_after_five_failures(self):
        hook = self.reject_pushes()
        self.append("- rule")
        for _ in range(4):
            self.assertEqual(self.sync(), 1)
        self.assertEqual(self.notifications(), [])
        self.assertIn("FAILING (4x", self.status())
        for _ in range(3):
            self.assertEqual(self.sync(), 1)
        self.assertEqual(len(self.notifications()), 1)
        self.assertRegex(self.status(), r"FAILING \(7x.*push to origin/main failed: .*rejected")
        hook.unlink()
        self.assert_recovers()
        self.assertTrue(self.remote_has("- rule"))

    def test_unreachable_remote_shows_git_error(self):
        moved = self.remote.rename(self.tmp / "gone.git")
        self.assertEqual(self.sync(), 1)
        self.assertRegex(self.status(), r"FAILING \(1x.*fetch from origin failed: fatal: ")
        moved.rename(self.remote)
        self.assert_recovers()

    def test_blocked_secret_is_shown(self):
        before = self.topic.read_text()
        self.append("DB_PASSWORD=" + "Zq8vT2" + "mLp9RwX4k")
        self.assertEqual(self.sync(), 1)
        self.assertRegex(self.status(), r"FAILING .*topics/notes\.md:\d+ \(assigned-secret\)")
        self.assertEqual(len(self.notifications()), 1)
        self.topic.write_text(before)
        self.assert_recovers()

    def test_unexpected_stop_is_recorded(self):
        lock = self.mem / ".git/index.lock"
        lock.touch()
        self.append("- rule")
        self.assertNotEqual(self.sync(), 0)
        self.assertIn("sync stopped unexpectedly", self.status())
        lock.unlink()
        self.assert_recovers()

    def test_pending_conflict_stays_visible(self):
        other = self.tmp / "other"
        self.run_ok(["git", "clone", "-q", str(self.remote), str(other)])
        self.append("- from machine 2", other / "topics/notes.md")
        self.run_ok(["git", "-C", str(other), "commit", "-qam", "m2"])
        self.run_ok(["git", "-C", str(other), "push", "-q"])
        self.append("- from machine 1")
        self.assertEqual(self.sync(), 1)
        self.assertEqual(self.sync(), 1)
        self.assertRegex(self.status(), r"FAILING \(2x.*pending conflict")
        self.assertEqual(len(self.notifications()), 1)


if __name__ == "__main__":
    unittest.main()
