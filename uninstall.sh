#!/usr/bin/env bash
set -euo pipefail

HOME_DIR="${HOME:-$(getent passwd "$(id -u)" | cut -d: -f6)}"
APP_DIR="${PERSONAL_AGENT_APP_DIR:-$HOME_DIR/.local/share/personal-agent-os}"
CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME_DIR/.config}/personal-agent-os"
STATE_DIR="${XDG_STATE_HOME:-$HOME_DIR/.local/state}/personal-agent-os"
DESKTOP_DIR="${XDG_DATA_HOME:-$HOME_DIR/.local/share}/applications"
BIN_DIR="$HOME_DIR/.local/bin"

cat <<EOF
This will remove the application files:
  $APP_DIR
  $BIN_DIR/personal-agent-os
  $BIN_DIR/pda-agentd
  $DESKTOP_DIR/personal-agent-os.desktop

It will not remove $HOME_DIR/WorkGraph or any existing workspace.
EOF

read -r -p "Type yes to remove the application; anything else cancels: " consent
if [[ "$consent" != "yes" ]]; then
    echo "Uninstall cancelled."
    exit 0
fi

if [[ "$APP_DIR" == "/" || "$APP_DIR" == "$HOME_DIR" || "$APP_DIR" == "$HOME_DIR/WorkGraph" ]]; then
    echo "Error: refusing unsafe application directory: $APP_DIR" >&2
    exit 1
fi

if [[ -d "$APP_DIR" ]]; then
    find "$APP_DIR" -depth -delete
fi
if [[ -f "$BIN_DIR/personal-agent-os" ]]; then
    rm -f "$BIN_DIR/personal-agent-os"
fi
if [[ -f "$BIN_DIR/pda-agentd" ]]; then
    rm -f "$BIN_DIR/pda-agentd"
fi
if [[ -f "$DESKTOP_DIR/personal-agent-os.desktop" ]]; then
    rm -f "$DESKTOP_DIR/personal-agent-os.desktop"
fi

echo "Application files removed."
echo "Optional application config/state directories were not removed:"
echo "  $CONFIG_DIR"
echo "  $STATE_DIR"
