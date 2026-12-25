#!/usr/bin/env bash
set -euo pipefail

MODE="install"
SOURCE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
HOME_DIR="${HOME:-$(getent passwd "$(id -u)" | cut -d: -f6)}"
APP_DIR="${PERSONAL_AGENT_APP_DIR:-$HOME_DIR/.local/share/personal-agent-os}"
CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME_DIR/.config}/personal-agent-os"
STATE_DIR="${XDG_STATE_HOME:-$HOME_DIR/.local/state}/personal-agent-os"
DESKTOP_DIR="${XDG_DATA_HOME:-$HOME_DIR/.local/share}/applications"
BIN_DIR="$HOME_DIR/.local/bin"
PYTHON="/usr/bin/python3"

usage() {
    cat <<'EOF'
Usage: ./install_and_run.sh [--check|--dry-run]

  --check      Check platform and prerequisites without making changes
  --dry-run    Print all planned changes without making changes
  (default)    Install into the current user's directories, after consent
EOF
}

for arg in "$@"; do
    case "$arg" in
        --check)
            MODE="check"
            ;;
        --dry-run)
            MODE="dry-run"
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "Error: unknown argument: $arg" >&2
            usage >&2
            exit 2
            ;;
    esac
done

print_plan() {
    cat <<EOF
Planned Personal Agent OS install:
  Application source: $APP_DIR
  Command: $BIN_DIR/personal-agent-os
  Desktop launcher: $DESKTOP_DIR/personal-agent-os.desktop
  Config directory: $CONFIG_DIR
  State directory: $STATE_DIR
  Default ICM workspace: $HOME_DIR/WorkGraph

The installer will not delete or reorganize an existing WorkGraph workspace.
No API key, provider account, browser data, or model is configured.
EOF
}

check_platform() {
    if [[ "$(uname -s)" != "Linux" ]]; then
        echo "Error: this installer supports Linux only."
        return 1
    fi
    if [[ "$(uname -m)" != "x86_64" ]]; then
        echo "Error: this release currently targets x86_64."
        return 1
    fi
    if [[ ! -x "$PYTHON" ]]; then
        echo "Error: $PYTHON is not available."
        return 1
    fi
    if ! "$PYTHON" - <<'PY'
import sys
raise SystemExit(0 if sys.version_info >= (3, 11) else 1)
PY
    then
        echo "Error: Python 3.11 or newer is required."
        return 1
    fi
    if ! "$PYTHON" - <<'PY'
try:
    import gi
    gi.require_version("Gtk", "4.0")
    from gi.repository import Gtk
except (ImportError, ValueError) as exc:
    raise SystemExit(1)
PY
    then
        echo "Missing optional runtime for the GTK interface:"
        echo "  python3-gi python3-gi-cairo gir1.2-gtk-4.0"
        echo "Install these packages only after reviewing the package plan."
        return 1
    fi
}

print_plan

if [[ "$APP_DIR" == "/" || "$APP_DIR" == "$HOME_DIR" || "$APP_DIR" == "$HOME_DIR/WorkGraph" ]]; then
    echo "Error: refusing unsafe application directory: $APP_DIR" >&2
    exit 1
fi

if [[ "$MODE" == "dry-run" || "$MODE" == "check" ]]; then
    if [[ "$MODE" == "check" ]]; then
        check_platform
        echo "Check completed: platform and Python prerequisites are valid."
    else
        echo "Dry run complete: no files or packages were changed."
    fi
    exit 0
fi

if [[ "$(id -u)" -eq 0 ]]; then
    echo "Error: do not run the application installer as root."
    exit 1
fi

if [[ -e "$APP_DIR" && ! -d "$APP_DIR" ]]; then
    echo "Error: application directory is not a directory: $APP_DIR" >&2
    exit 1
fi

if ! check_platform; then
    if [[ -r /etc/os-release ]]; then
        echo "GTK packages are missing; package installation was not performed."
    fi
    echo "Do you want to install the required distro GTK/PyGObject packages?"
    read -r -p "Type yes to continue; anything else stops: " consent
    if [[ "$consent" != "yes" ]]; then
        echo "Stopped before package installation."
        exit 1
    fi
    if ! command -v apt-get >/dev/null 2>&1; then
        echo "Error: apt-get is unavailable; install the packages manually."
        exit 1
    fi
    echo "Installing only: python3-gi python3-gi-cairo gir1.2-gtk-4.0"
    sudo -A apt-get install -y --no-install-recommends \
        python3-gi python3-gi-cairo gir1.2-gtk-4.0
fi

mkdir -p "$APP_DIR" "$CONFIG_DIR" "$STATE_DIR" "$BIN_DIR" "$DESKTOP_DIR"
mkdir -p "$APP_DIR/src" "$APP_DIR/config" "$APP_DIR/scripts" "$APP_DIR/tests"
mkdir -p "$APP_DIR/extension" "$APP_DIR/native_host" "$APP_DIR/deploy"

cp -a "$SOURCE_DIR/src/." "$APP_DIR/src/"
cp -a "$SOURCE_DIR/config/." "$APP_DIR/config/"
cp -a "$SOURCE_DIR/scripts/." "$APP_DIR/scripts/"
cp -a "$SOURCE_DIR/extension/." "$APP_DIR/extension/"
cp -a "$SOURCE_DIR/native_host/." "$APP_DIR/native_host/"
cp -a "$SOURCE_DIR/deploy/." "$APP_DIR/deploy/"
cp -a "$SOURCE_DIR/pyproject.toml" "$APP_DIR/pyproject.toml"
cp -a "$SOURCE_DIR/README.md" "$APP_DIR/README.md"
cp -a "$SOURCE_DIR/LICENSE" "$APP_DIR/LICENSE"

cat > "$BIN_DIR/personal-agent-os" <<EOF
#!/usr/bin/env bash
set -e
export PYTHONPATH="$APP_DIR/src"
exec "$PYTHON" -m personal_agent "\$@"
EOF
chmod 0755 "$BIN_DIR/personal-agent-os"

cat > "$BIN_DIR/pda-agentd" <<EOF
#!/usr/bin/env bash
set -e
export PYTHONPATH="$APP_DIR/src"
exec "$PYTHON" -m personal_agent.ipc.server "\$@"
EOF
chmod 0755 "$BIN_DIR/pda-agentd"

cat > "$DESKTOP_DIR/personal-agent-os.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Personal Agent OS
Comment=Local-first personal knowledge workspace
Exec=$BIN_DIR/personal-agent-os ui
Terminal=false
Categories=Utility;
EOF

if [[ -d "$HOME_DIR/.config/autostart" ]]; then
    echo "No background service or autostart entry was enabled."
fi

echo "Installed into $APP_DIR"
echo "Launcher: $DESKTOP_DIR/personal-agent-os.desktop"
echo "Command: $BIN_DIR/personal-agent-os"

"$BIN_DIR/personal-agent-os" --doctor
exec "$BIN_DIR/personal-agent-os" ui
