import os
import sys
import unittest

sys.dont_write_bytecode = True
from sandbox import ROOT, SandboxCase


@unittest.skipUnless(sys.platform == "darwin", "launchd only")
class DaemonStatusTest(SandboxCase):
    def install_daemon(self):
        self.assertFalse(os.path.exists("/opt/homebrew/bin/launchctl") or os.path.exists("/usr/local/bin/launchctl"))
        r = self.run_cmd([str(ROOT / "install.sh"), "--yes"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue((self.home / "loaded").exists(), "launchctl stub was not used")
        return r.stderr

    def set_last_sync_age(self, seconds):
        f = self.state / "last-success"
        f.write_text(f"{int(f.read_text()) - seconds}\n")

    def test_without_daemon(self):
        self.assertEqual(self.sync(), 0)
        self.set_last_sync_age(86400)
        out = self.status()
        self.assertIn("Background:    not installed", out)
        self.assertIn("Sync state:    OK", out)

    def test_running(self):
        self.assertNotIn("WARN", self.install_daemon())
        self.assertEqual(self.sync(), 0)
        out = self.status()
        self.assertRegex(out, r"Background:    running\n")
        self.assertIn("Sync state:    OK", out)

    def test_never_and_outdated(self):
        self.install_daemon()
        self.assertEqual(self.sync(), 0)
        self.set_last_sync_age(3600)
        self.assertIn("Sync state:    OUTDATED", self.status())
        (self.state / "last-success").unlink()
        self.assertIn("Sync state:    NEVER SYNCED", self.status())

    def test_background_permission_off(self):
        (self.home / "permission").write_text("2\n")
        self.assertIn("Turn on memory-sync in System Settings", self.install_daemon())
        self.assertIn("will NOT start it after the next login", self.status())
        (self.home / "loaded").unlink()
        self.assertIn("NOT RUNNING, blocked by macOS", self.status())

    def test_not_loaded(self):
        self.install_daemon()
        (self.home / "loaded").unlink()
        self.assertIn("Background:    NOT RUNNING. Run install.sh again.", self.status())


if __name__ == "__main__":
    unittest.main()
