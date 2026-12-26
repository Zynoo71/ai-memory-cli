#!/usr/bin/env bash
set -euo pipefail

export PATH="/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$PATH"

SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
BIN_DIR="$HOME/.local/bin"
CONFIG_DIR="$HOME/.config/ai-memory"
CONFIG_FILE="$CONFIG_DIR/config"
AGENTS_LIST="$CONFIG_DIR/agents.list"
SHARE_DIR="$HOME/.local/share/ai-memory"
STATE_DIR="$HOME/.local/state/ai-memory"
LAUNCHD_LABEL="ai.memory.sync"
OS_NAME="$(uname -s)"

ASSUME_YES=0
NO_DAEMON=0
UNINSTALL=0
CUSTOM_DIR=""

usage() {
  cat <<'EOF'
Usage:
  ./install.sh                  Install or upgrade CLI scripts, templates, and background daemon
  ./install.sh --dir <path>     Set custom memory repository path (default: ~/ai-memory)
  ./install.sh --yes            Skip interactive diff prompts when upgrading scripts
  ./install.sh --no-daemon      Install CLI and templates without registering launchd/systemd
  ./install.sh --uninstall      Stop daemon and remove installed CLI/templates
                                (keeps your memory data repo and ~/.config/ai-memory/agents.list)
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    -y|--yes) ASSUME_YES=1 ;;
    --no-daemon) NO_DAEMON=1 ;;
    --uninstall) UNINSTALL=1 ;;
    --dir)
      if [[ $# -lt 2 || -z "$2" ]]; then
        echo "ERROR: --dir requires a path argument." >&2
        exit 2
      fi
      CUSTOM_DIR="$2"
      shift
      ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
  shift
done

load_config() {
  [[ -f "$CONFIG_FILE" ]] || return 0
  local line key val
  while IFS= read -r line || [[ -n "$line" ]]; do
    [[ -z "$line" || "$line" =~ ^[[:space:]]*# ]] && continue
    key="${line%%=*}"
    val="${line#*=}"
    key="${key#"${key%%[![:space:]]*}"}"
    key="${key%"${key##*[![:space:]]*}"}"
    val="${val#"${val%%[![:space:]]*}"}"
    val="${val%"${val##*[![:space:]]*}"}"
    val="${val#\"}" ; val="${val%\"}"
    val="${val#\'}" ; val="${val%\'}"
    case "$key" in
      AI_MEMORY_DIR)
        if [[ -z "${AI_MEMORY_DIR:-}" ]]; then AI_MEMORY_DIR="$val"; fi
        ;;
    esac
  done < "$CONFIG_FILE"
}

expand_tilde() {
  local p="$1"
  if [[ "$p" == "~" ]]; then
    printf '%s\n' "$HOME"
  elif [[ "$p" == "~/"* ]]; then
    printf '%s\n' "$HOME/${p#\~/}"
  else
    printf '%s\n' "$p"
  fi
}

display_path() {
  local p="$1"
  if [[ "$p" == "$HOME" ]]; then
    printf '~\n'
  elif [[ "$p" == "$HOME/"* ]]; then
    printf '~/%s\n' "${p#"$HOME"/}"
  else
    printf '%s\n' "$p"
  fi
}

write_atomic() {
  local dst="$1"
  local mode="$2"
  local dst_dir tmp
  dst_dir="$(dirname "$dst")"
  mkdir -p "$dst_dir"
  tmp="$(mktemp "$dst_dir/.tmp.$(basename "$dst").XXXXXX")"
  if ! cat > "$tmp" || ! chmod "$mode" "$tmp" || ! mv -f "$tmp" "$dst"; then
    rm -f "$tmp"
    return 1
  fi
}

install_atomic() {
  local src="$1"
  local dst="$2"
  local mode="$3"
  local dst_dir tmp
  dst_dir="$(dirname "$dst")"
  mkdir -p "$dst_dir"

  if [[ ! -L "$dst" && -f "$dst" ]] && cmp -s "$src" "$dst"; then
    chmod "$mode" "$dst"
    return 0
  fi

  if [[ ! -L "$dst" && -f "$dst" && ( "$mode" == "755" || "$dst" == *.py ) && $ASSUME_YES -eq 0 ]]; then
    echo "=== Upgrade diff for $dst ==="
    diff -u "$dst" "$src" || true
    echo ""
    if ( : < /dev/tty ) 2>/dev/null; then
      local ans=""
      read -r -p "Install updated $(basename "$dst")? [y/N] " ans < /dev/tty
      if [[ ! "$ans" =~ ^[Yy]$ ]]; then
        echo "Skipped $(basename "$dst")."
        return 0
      fi
    else
      echo "ERROR: non-interactive upgrade of $dst requires --yes." >&2
      exit 1
    fi
  fi

  tmp="$(mktemp "$dst_dir/.tmp.$(basename "$dst").XXXXXX")"
  if ! cat "$src" > "$tmp" || ! chmod "$mode" "$tmp" || ! mv -f "$tmp" "$dst"; then
    rm -f "$tmp"
    return 1
  fi
  echo "Installed $dst (mode $mode)"
}

xml_escape() {
  printf '%s' "$1" | sed -e 's/&/\&amp;/g' -e 's/</\&lt;/g' -e 's/>/\&gt;/g'
}

uninstall_all() {
  load_config
  local mem_dir
  mem_dir="$(expand_tilde "${CUSTOM_DIR:-${AI_MEMORY_DIR:-$HOME/ai-memory}}")"

  echo "Uninstalling ai-memory-cli daemon, binaries, and templates..."
  if [[ "$OS_NAME" == "Darwin" ]]; then
    local uid_num plist
    uid_num="$(id -u)"
    plist="$HOME/Library/LaunchAgents/${LAUNCHD_LABEL}.plist"
    launchctl bootout "gui/${uid_num}/${LAUNCHD_LABEL}" 2>/dev/null || true
    rm -f "$plist"
  elif [[ "$OS_NAME" == "Linux" ]]; then
    local unit_dir="$HOME/.config/systemd/user"
    if command -v systemctl >/dev/null 2>&1; then
      systemctl --user disable --now ai-memory-sync.path ai-memory-sync.timer 2>/dev/null || true
      systemctl --user stop ai-memory-sync.service 2>/dev/null || true
      systemctl --user daemon-reload 2>/dev/null || true
    fi
    rm -f "$unit_dir/ai-memory-sync.service" "$unit_dir/ai-memory-sync.path" "$unit_dir/ai-memory-sync.timer"
  fi
  rm -f "$BIN_DIR/ai-memory" "$BIN_DIR/memory-sync" "$BIN_DIR/memory-approve"
  rm -rf "$SHARE_DIR"
  [[ -f "$mem_dir/CORE.md" ]] && chmod 644 "$mem_dir/CORE.md" 2>/dev/null || true
  echo "Done. Kept memory repo ($mem_dir) and $AGENTS_LIST (managed blocks in agent files left untouched)."
  exit 0
}

if (( UNINSTALL == 1 )); then
  uninstall_all
fi

# 1. Verify prerequisites and source files
for cmd in git python3; do
  if ! command -v "$cmd" >/dev/null 2>&1; then
    echo "ERROR: required command '$cmd' not found in PATH." >&2
    exit 1
  fi
done

for req in bin/ai-memory bin/memory-sync bin/memory-approve lib/secret_scan.py lib/check_memory.py templates/CORE.md templates/agents.list templates/gitattributes templates/gitignore templates/proposals-README.md VERSION; do
  if [[ ! -f "$SRC_DIR/$req" ]]; then
    echo "ERROR: missing required file '$SRC_DIR/$req'." >&2
    exit 1
  fi
done

bash -n "$SRC_DIR/bin/ai-memory"
bash -n "$SRC_DIR/bin/memory-sync"
bash -n "$SRC_DIR/bin/memory-approve"
for lib in "$SRC_DIR"/lib/*.py; do
  python3 -c 'import sys; compile(open(sys.argv[1], encoding="utf-8").read(), sys.argv[1], "exec")' "$lib"
done

# 2. Resolve & optionally persist MEM_DIR
mkdir -p "$BIN_DIR" "$CONFIG_DIR" "$SHARE_DIR/templates/topics" "$STATE_DIR"
chmod 700 "$STATE_DIR"

load_config
if [[ -n "$CUSTOM_DIR" ]]; then
  AI_MEMORY_DIR="$CUSTOM_DIR"
  disp_custom="$(display_path "$(expand_tilde "$CUSTOM_DIR")")"
  tmp_cfg="$(mktemp "$CONFIG_DIR/.tmp.config.XXXXXX")"
  if [[ -f "$CONFIG_FILE" ]]; then
    grep -v '^[[:space:]]*AI_MEMORY_DIR=' "$CONFIG_FILE" > "$tmp_cfg" || true
  fi
  printf 'AI_MEMORY_DIR="%s"\n' "$disp_custom" >> "$tmp_cfg"
  chmod 644 "$tmp_cfg"
  mv -f "$tmp_cfg" "$CONFIG_FILE"
fi
MEM_DIR="$(expand_tilde "${AI_MEMORY_DIR:-$HOME/ai-memory}")"

# 3. Install standalone local copies of CLI scripts (never symlinks); lib/ goes first because they need it
for lib in "$SRC_DIR"/lib/*.py; do
  install_atomic "$lib" "$SHARE_DIR/lib/$(basename "$lib")" 644
done
install_atomic "$SRC_DIR/bin/ai-memory" "$BIN_DIR/ai-memory" 755
install_atomic "$SRC_DIR/bin/memory-sync" "$BIN_DIR/memory-sync" 755
install_atomic "$SRC_DIR/bin/memory-approve" "$BIN_DIR/memory-approve" 755

# 4. Install templates and VERSION metadata
install_atomic "$SRC_DIR/VERSION" "$SHARE_DIR/VERSION" 644
for f in CORE.md agents.list gitattributes gitignore proposals-README.md; do
  install_atomic "$SRC_DIR/templates/$f" "$SHARE_DIR/templates/$f" 644
done
for tpl in "$SRC_DIR"/templates/topics/*.md; do
  [[ -f "$tpl" ]] || continue
  install_atomic "$tpl" "$SHARE_DIR/templates/topics/$(basename "$tpl")" 644
done

# 5. Initialize per-machine agents.list ONLY if absent
if [[ ! -f "$AGENTS_LIST" ]]; then
  install_atomic "$SRC_DIR/templates/agents.list" "$AGENTS_LIST" 644
else
  echo "Keeping existing $AGENTS_LIST"
fi

# 6. If a memory repository already exists here, lock CORE.md and inject now
if [[ -d "$MEM_DIR/.git" && -f "$MEM_DIR/CORE.md" ]]; then
  mkdir -p "$MEM_DIR/topics" "$MEM_DIR/journal" "$MEM_DIR/proposals"
  chmod 444 "$MEM_DIR/CORE.md"
  "$BIN_DIR/memory-sync" --inject-only
fi

# 7. Install and activate OS-native background watcher + timer
if (( NO_DAEMON == 0 )); then
  if [[ "$OS_NAME" == "Darwin" ]]; then
    PLIST="$HOME/Library/LaunchAgents/${LAUNCHD_LABEL}.plist"
    X_BIN="$(xml_escape "$BIN_DIR")"
    X_HOME="$(xml_escape "$HOME")"
    X_REPO="$(xml_escape "$MEM_DIR")"
    X_STATE="$(xml_escape "$STATE_DIR")"
    write_atomic "$PLIST" 644 <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>${LAUNCHD_LABEL}</string>

  <key>ProgramArguments</key>
  <array>
    <string>${X_BIN}/memory-sync</string>
  </array>

  <key>EnvironmentVariables</key>
  <dict>
    <key>PATH</key>
    <string>/opt/homebrew/bin:/usr/local/bin:${X_BIN}:/usr/bin:/bin</string>
    <key>HOME</key>
    <string>${X_HOME}</string>
  </dict>

  <key>WatchPaths</key>
  <array>
    <string>${X_REPO}/CORE.md</string>
    <string>${X_REPO}/topics</string>
    <string>${X_REPO}/journal</string>
    <string>${X_REPO}/proposals</string>
  </array>

  <key>StartInterval</key>
  <integer>120</integer>

  <key>ThrottleInterval</key>
  <integer>5</integer>

  <key>StandardOutPath</key>
  <string>${X_STATE}/launchd.out.log</string>
  <key>StandardErrorPath</key>
  <string>${X_STATE}/launchd.err.log</string>
</dict>
</plist>
EOF
    UID_NUM="$(id -u)"
    launchctl bootout "gui/${UID_NUM}/${LAUNCHD_LABEL}" 2>/dev/null || true
    for _ in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20; do
      if ! launchctl print "gui/${UID_NUM}/${LAUNCHD_LABEL}" >/dev/null 2>&1; then
        break
      fi
      sleep 0.2
    done
    launchctl bootstrap "gui/${UID_NUM}" "$PLIST"
    echo "Loaded launchd agent: ${LAUNCHD_LABEL}"

  elif [[ "$OS_NAME" == "Linux" ]]; then
    UNIT_DIR="$HOME/.config/systemd/user"
    write_atomic "$UNIT_DIR/ai-memory-sync.service" 644 <<EOF
[Unit]
Description=Sync personal AI memory repository

[Service]
Type=oneshot
ExecStart=$BIN_DIR/memory-sync
EOF

    write_atomic "$UNIT_DIR/ai-memory-sync.path" 644 <<EOF
[Unit]
Description=Watch AI memory repository for changes

[Path]
PathChanged=$MEM_DIR/CORE.md
PathChanged=$MEM_DIR/topics
PathChanged=$MEM_DIR/journal
PathChanged=$MEM_DIR/proposals

[Install]
WantedBy=default.target
EOF

    write_atomic "$UNIT_DIR/ai-memory-sync.timer" 644 <<EOF
[Unit]
Description=Periodic pull for personal AI memory

[Timer]
OnStartupSec=1min
OnUnitActiveSec=2min
Unit=ai-memory-sync.service

[Install]
WantedBy=timers.target
EOF

    if command -v systemctl >/dev/null 2>&1 && systemctl --user status >/dev/null 2>&1; then
      systemctl --user daemon-reload
      systemctl --user enable --now ai-memory-sync.path ai-memory-sync.timer
      echo "Enabled systemd user units: ai-memory-sync.path, ai-memory-sync.timer"
      if command -v loginctl >/dev/null 2>&1; then
        linger="$(loginctl show-user "$USER" -p Linger --value 2>/dev/null || true)"
        if [[ "$linger" != "yes" ]]; then
          echo "NOTE: headless Linux servers stop user timers on logout. Run: loginctl enable-linger $USER"
        fi
      fi
    else
      echo "WARN: systemd --user bus not available; units written to $UNIT_DIR." >&2
      echo "      Run manually when ready: systemctl --user daemon-reload && systemctl --user enable --now ai-memory-sync.path ai-memory-sync.timer" >&2
    fi
  else
    echo "WARN: unsupported OS '$OS_NAME' for daemon registration; run '$BIN_DIR/memory-sync' manually or via cron." >&2
  fi
fi

# 8. PATH and next-step reminders
case ":$PATH:" in
  *":$BIN_DIR:"*) ;;
  *) echo "NOTE: add '$BIN_DIR' to your shell PATH to call ai-memory / memory-sync / memory-approve directly." ;;
esac

if [[ ! -d "$MEM_DIR/.git" ]]; then
  echo ""
  echo "Next step: initialize your PRIVATE memory repository:"
  echo "  ai-memory init"
  echo "(or clone an existing private memory repo into '$MEM_DIR' and run 'ai-memory sync')."
fi

echo "Install complete."
if (( NO_DAEMON == 0 )); then
  "$BIN_DIR/memory-sync" --check-daemon || true
fi
