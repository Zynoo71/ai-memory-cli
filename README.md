# ai-memory-cli

[English](README.md) | [简体中文](README.zh-CN.md)

A lightweight, Git-backed, cross-agent **personal AI memory mechanism** with strict separation between **tooling (this public repo)** and **data (your own private repo)**.

> **Important:** This repository open-sources the **mechanism, scripts, and blank templates only** — it contains **no personal memory data**. Each user stores their own memory in their own **private** Git repository (GitHub, GitLab, Gitee, CNB, self-hosted Git, etc.).

## Why?

If you use multiple coding agents (Claude Code, Codex, Gemini CLI, OpenCode, etc.) across multiple machines, you quickly hit three problems:
1. Repeating the same preferences, conventions, and past pitfalls to every agent.
2. Keeping rules in sync across machines without clobbering concurrent edits.
3. Letting agents save useful notes without letting them silently tamper with your core rules or leak secrets.

`ai-memory-cli` solves this with plain Markdown, Git, `bash`, and Python 3 standard library — **zero external runtime dependencies**.

## Architecture: Software vs. Data Separation

```text
┌────────────────────────────────────┐      ┌────────────────────────────────────┐
│  ai-memory-cli (Public Repo)       │      │  ~/ai-memory (Your PRIVATE Repo)   │
│  ────────────────────────────────  │      │  ────────────────────────────────  │
│  install.sh                        │      │  CORE.md          (L0, read-only)  │
│  bin/{ai-memory,memory-sync,       │      │  .gitattributes   (L0)             │
│       memory-approve}              │      │  .gitignore       (L0)             │
│  lib/{secret_scan,check_memory}.py │      │                                    │
│  templates/                        │      │  topics/*.md      (L1, long-term)  │
└─────────────────┬──────────────────┘      │  journal/*.md     (L2, candidates) │
                  │ copies (no symlinks)    │  proposals/       (L0 proposals)   │
                  ▼                         └─────────────────┬──────────────────┘
   ~/.local/bin/  &  ~/.local/share/ai-memory/                │
   ~/.config/ai-memory/{agents.list, config}                  │ inject managed block
   ~/.local/state/ai-memory/{sync.log, conflicts/}            ▼
                                               ~/.claude/CLAUDE.md
                                               ~/.codex/AGENTS.md
                                               ~/.gemini/GEMINI.md
                                               ~/.config/opencode/AGENTS.md ...
```

Because **no executable scripts live inside your data repository**, an AI agent modifying `~/ai-memory` can never alter the scripts running on your host.

## Key Features

### 1. Tiered Memory Model & Progressive Loading
* **L0 Protected (`CORE.md`, `.gitattributes`, `.gitignore`)**: Locked read-only (`chmod 444` on `CORE.md`). Agents must never edit them directly; instead, they write a proposed file to `proposals/CORE.md` for you to review and approve with `memory-approve`.
* **L1 Long-Term Topics (`topics/*.md`)**: Domain-specific preferences (backend, frontend, workflows, workspace map, lessons, notes) loaded on demand by agents.
* **L2 Candidate Journal (`journal/YYYY-MM.md`)**: Low-confidence/tentative patterns. Configured with `merge=union` in `.gitattributes` to minimize multi-machine conflicts.

### 2. Multi-Agent Injection (Non-Destructive)
`memory-sync` injects `CORE.md` between managed markers:
```markdown
<!-- AI-MEMORY:START (auto-synced from ~/ai-memory/CORE.md — DO NOT EDIT THIS BLOCK) -->
...
<!-- AI-MEMORY:END -->
```
Anything you write outside those markers is preserved. Only agents whose parent directory already exists on the machine are updated.

### 3. Safety Guardrails
* **Copy-only installation**: `install.sh` atomically copies scripts to `~/.local/bin/` (never symlinks) and shows a diff prompt on upgrades.
* **Fail-closed secret & binary scan**: Before every auto-commit, `memory-sync` blocks binary files, invalid UTF-8, device IP addresses, and common secret patterns (vendor tokens, private keys, JWTs, passwords in URLs, and values assigned to names such as `DB_PASSWORD=`, `OPENAI_API_KEY=` or `密码：`) on newly added lines. `memory-approve` runs the same scan before it changes `CORE.md`. Placeholders (`<your-password>`), references (`$DB_PASSWORD`, `~/path`, `https://...`), loopback, network ranges and documentation IPs are allowed.
* **No silent failures**: a run that does not complete exits non-zero and records why; `ai-memory status` shows the reason, the time of the last complete sync, and whether the background job is running. On macOS it also reports when "Allow in the Background" is off, which silently stops the job at the next login; `install.sh` checks this too. Blocking problems notify at once, fetch/push failures after 5 in a row. A damaged agent file is reported but does not stop the repository from syncing.
* **Isolated rebase**: Syncing with `origin/main` runs inside a throwaway `git worktree` and updates the live repo with `git reset --keep`, so conflict markers never leak into `~/ai-memory` and concurrent agent edits are never clobbered.

### 4. Smart Conflict Resolution (with Deterministic Guardrails)
When `topics/*.md` diverges across machines:
1. If a headless agent CLI is available on `PATH` (`omp`, `claude`, `agy`, `codex`, or a custom `AI_MEMORY_RESOLVER_CMD`), `memory-sync` attempts a strict 3-way semantic merge (with sandboxed/read-only execution and randomized delimiters).
2. A deterministic validator rejects the merge if it invents any new line not present in remote/local, silently drops shared or newly added lines, resurrects a one-sided deletion, leaves conflict markers, or triggers the secret scan.
3. Genuine semantic contradictions, delete/modify conflicts, L0 conflicts, or missing CLIs gracefully fall back to `~/.local/state/ai-memory/conflicts/` with a desktop notification. Run `memory-approve` to inspect the colored diff (uses `delta` if installed, or built-in CJK-aware ANSI diff) and pick `[r]emote`, `[l]ocal`, or `[e]dit`.

### 5. OS-Native Background Sync
* **macOS**: `launchd` LaunchAgent (`ai.memory.sync`) — watches `CORE.md`, `topics/`, `journal/`, `proposals/` and polls every 120s.
* **Linux**: `systemd --user` (`ai-memory-sync.service`, `.path`, `.timer`) — watches paths and polls every 2 minutes.

## Requirements

* macOS or Linux (Windows users can use WSL)
* `bash`, `git`, `python3` (standard library only)
* Optional: `delta` for side-by-side diffs; `claude` / `omp` / `agy` / `codex` (or any custom CLI) for automatic semantic conflict resolution

## Quick Start

### New User (First Machine)

1. **Install the CLI and background daemon:**
   ```bash
   git clone https://github.com/Zynoo71/ai-memory-cli.git ~/Code/ai-memory-cli
   cd ~/Code/ai-memory-cli
   ./install.sh
   ```
   *(Make sure `~/.local/bin` is in your `PATH`.)*

2. **Create a PRIVATE remote repository** (on GitHub/GitLab/Gitee/CNB — **never make it public!**), then initialize, link, and sync in one command:
   ```bash
   ai-memory init --remote git@github.com:<your-user>/<your-private-memory-repo>.git
   ```
   *(Or run `ai-memory init` first and link later with `ai-memory link <your-private-repo-url>`.)*

3. **Check status:**
   ```bash
   ai-memory status
   ```

### Adding a Second Machine

```bash
git clone https://github.com/Zynoo71/ai-memory-cli.git ~/Code/ai-memory-cli
cd ~/Code/ai-memory-cli
./install.sh
ai-memory init --remote git@github.com:<your-user>/<your-private-memory-repo>.git
```
`ai-memory init --remote` automatically clones your existing private repository, locks `CORE.md`, injects into installed agents on that machine, and syncs.

## Commands

| Command | Description |
| --- | --- |
| `ai-memory init [dir] [--remote <url>]` | Initialize a new memory repo (default `~/ai-memory`), or clone/attach to an existing remote and sync immediately |
| `ai-memory link <url> [--no-sync]` | Bind or update the `origin` remote of your memory repo and sync |
| `ai-memory sync` | Run sync manually (same as `memory-sync`) |
| `ai-memory approve` | Resolve pending `topics/*.md` conflicts or review `proposals/CORE.md` (same as `memory-approve`) |
| `ai-memory approve --edit` | Open `CORE.md` in `$EDITOR`, confirm diff, commit, lock, and sync |
| `ai-memory approve --conflicts` | Only handle pending sync conflicts |
| `ai-memory check` | Find rules without a date, duplicates, topic files `CORE.md` never routes to (and routes to missing files), machine- or project-specific names, and journal entries older than 30 days. `status` shows the count |
| `ai-memory status` | Show whether the background job is running, last sync time and failure reason, L0 protection state, pending conflicts, the state of each agent file (`mounted` / `stale` / `broken` / `pending` / `skip`), and `git status` |
| `ai-memory version` | Print installed version |

*(The direct binaries `memory-sync` and `memory-approve` remain available in `~/.local/bin/`.)*

## Configuration

### 1. Target Agent List (`~/.config/ai-memory/agents.list`)
Created once on first install and never overwritten on upgrades. Edit it per machine to add or remove agent entry files:
```text
~/.claude/CLAUDE.md
~/.codex/AGENTS.md
~/.omp/agent/AGENTS.md
~/.pi/agent/AGENTS.md
~/.gemini/GEMINI.md
~/.config/opencode/AGENTS.md
```

### 2. Custom Memory Directory or Resolver (`~/.config/ai-memory/config`)
```ini
AI_MEMORY_DIR="~/my-ai-memory"
AI_MEMORY_RESOLVER_CMD="your-cli --flags"
```
* You can also pass `--dir <path>` to `./install.sh` or set the `AI_MEMORY_DIR` environment variable.
* The config file is parsed as plain `KEY=VALUE` (never `source`d / executed).
* If you do not install any headless CLI resolver, conflicts simply fall back to `memory-approve` for manual selection.

## Upgrading & Uninstalling

**Upgrade:**
```bash
cd ~/Code/ai-memory-cli
git pull
./install.sh          # shows diff before replacing each script (use --yes to skip prompts)
```

**Install without background daemon:**
```bash
./install.sh --no-daemon
```

**Uninstall:**
```bash
cd ~/Code/ai-memory-cli
./install.sh --uninstall
```
This stops the daemon and removes `~/.local/bin/{ai-memory,memory-sync,memory-approve}` and `~/.local/share/ai-memory`. Your memory repository (`~/ai-memory`) and `~/.config/ai-memory/agents.list` are **kept intact**.

## Tests

```bash
python3 -m unittest discover tests
```
Each sync test installs the CLI into a throwaway `HOME` with a local bare remote. The tests never touch your real memory repository or daemon, and never call a model.

## FAQ

* **Should my team share one memory repository?**
  No. `workspace.md`, `notes.md`, and `journal/` contain personal paths and private memos. Keep each person's memory repo private, and put shared team conventions inside each project repository's own `AGENTS.md` / `CLAUDE.md`.
* **Can I sync over HTTPS instead of SSH?**
  `memory-sync` runs non-interactively (`GIT_TERMINAL_PROMPT=0` and `BatchMode=yes` for SSH). Use an SSH key (recommended) or a configured Git credential helper so background pushes/pulls never prompt for a password.
* **What happens on headless Linux servers when I log out?**
  Enable systemd lingering so user timers keep running:
  ```bash
  loginctl enable-linger "$USER"
  ```

## License

[MIT](LICENSE)
