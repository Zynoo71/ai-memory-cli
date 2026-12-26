"""A throwaway HOME with the CLI installed, a memory repo and a bare remote. Never touches the real machine."""
import os
import pty
import select
import shutil
import signal
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# osascript also answers the background permission query: 1 is allowed, 2 is switched off.
STUB_NOTIFIER = '#!/bin/sh\n[ "$1" = "-l" ] && { cat "$HOME/permission" 2>/dev/null || echo 1; exit; }\necho "$@" | tr "\\n" " " >> "$HOME/notifications"; echo >> "$HOME/notifications"\n'
STUB_LAUNCHCTL = """#!/bin/sh
case "$1" in
  print) [ -f "$HOME/loaded" ] ;;
  bootstrap) touch "$HOME/loaded" ;;
  bootout) rm -f "$HOME/loaded" ;;
esac
"""


class SandboxCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="ai-memory-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.home = self.tmp / "home"
        self.mem = self.home / "ai-memory"
        self.remote = self.tmp / "remote.git"
        self.bin = self.home / ".local/bin"
        self.state = self.home / ".local/state/ai-memory"
        for d in (self.bin, self.home / ".claude", self.home / ".codex"):
            d.mkdir(parents=True)
        for name in ("osascript", "notify-send"):
            (self.bin / name).write_text(STUB_NOTIFIER)
            (self.bin / name).chmod(0o755)
        # The scripts put ~/.local/bin ahead of /bin, so the real launchd job is never touched.
        (self.bin / "launchctl").write_text(STUB_LAUNCHCTL)
        (self.bin / "launchctl").chmod(0o755)
        gitconfig = self.tmp / "gitconfig"
        gitconfig.write_text("[user]\nname=t\nemail=t@example.invalid\n[init]\ndefaultBranch=main\n")
        self.env = {
            "HOME": str(self.home),
            "PATH": os.environ["PATH"],
            "TMPDIR": str(self.tmp),
            "GIT_CONFIG_GLOBAL": str(gitconfig),
            "GIT_CONFIG_NOSYSTEM": "1",
            "AI_MEMORY_RESOLVER_CMD": "false",  # never call a model
            "LC_ALL": "en_US.UTF-8",
        }
        self.run_ok([str(ROOT / "install.sh"), "--no-daemon", "--yes"])
        self.run_ok(["git", "init", "-q", "--bare", str(self.remote)])
        self.run_ok([str(self.bin / "ai-memory"), "init", "--remote", str(self.remote)])
        self.topic = self.mem / "topics/notes.md"

    def run_cmd(self, cmd):
        return subprocess.run(cmd, env=self.env, text=True, capture_output=True, stdin=subprocess.DEVNULL, cwd=self.tmp)

    def run_ok(self, cmd):
        r = self.run_cmd(cmd)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def sync(self):
        return self.run_cmd([str(self.bin / "memory-sync")]).returncode

    def status(self):
        return self.run_ok([str(self.bin / "ai-memory"), "status"])

    def approve(self, answer, term="dumb", before=()):
        """Run `ai-memory approve` on a pseudo terminal, since it reads the answer from /dev/tty.

        `before` holds (text to wait for, keys to send) pairs that come ahead of the answer.
        """
        pid, fd = pty.fork()
        if pid == 0:
            os.chdir(self.tmp)
            os.execve(str(self.bin / "ai-memory"), ["ai-memory", "approve"], {**self.env, "TERM": term})
        steps = [*before, ("Approve and apply", answer + "\n")]
        out = b""
        searched = 0
        while True:
            if steps and steps[0][0].encode() in out[searched:]:
                searched = len(out)
                os.write(fd, steps.pop(0)[1].encode())
            if not select.select([fd], [], [], 30)[0]:
                os.kill(pid, signal.SIGKILL)
                break
            try:
                chunk = os.read(fd, 65536)
            except OSError:
                break
            if not chunk:
                break
            out += chunk
        _, wait_status = os.waitpid(pid, 0)
        os.close(fd)
        return os.waitstatus_to_exitcode(wait_status), out.decode("utf-8", "replace")

    def append(self, text, path=None):
        with open(path or self.topic, "a", encoding="utf-8") as fh:
            fh.write(text + "\n")

    def notifications(self):
        f = self.home / "notifications"
        return f.read_text().splitlines() if f.exists() else []

    def remote_has(self, text):
        return text in self.run_ok(["git", "-C", str(self.remote), "show", "main:topics/notes.md"])

    def reject_pushes(self):
        hook = self.remote / "hooks/pre-receive"
        hook.write_text("#!/bin/sh\nexit 1\n")
        hook.chmod(0o755)
        return hook
