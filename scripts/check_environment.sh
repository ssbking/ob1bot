#!/usr/bin/env bash
set -u

PYTHON="/usr/bin/python3"

echo "Personal Agent OS environment check"
echo "==================================="

if [[ ! -x "$PYTHON" ]]; then
    echo "FAIL: distro Python interpreter not found at $PYTHON"
    exit 1
fi

echo "Python:"
"$PYTHON" --version

"$PYTHON" - <<'PY'
import sys
if sys.version_info < (3, 11):
    print("FAIL: Python 3.11 or newer is required")
    raise SystemExit(1)

try:
    import gi
except ImportError as exc:
    print("FAIL: python3-gi is not available")
    print(f"Detail: {exc}")
    raise SystemExit(1)

try:
    gi.require_version("Gtk", "4.0")
    from gi.repository import Gtk
    major = Gtk.get_major_version()
except (ImportError, ValueError) as exc:
    print("FAIL: GTK 4 introspection is not available")
    print("Required apt packages: python3-gi python3-gi-cairo gir1.2-gtk-4.0")
    print(f"Detail: {exc}")
    raise SystemExit(1)

print(f"OK: PyGObject {getattr(gi, '__version__', 'unknown')}; GTK {major}.x")
PY

gtk_status=$?
if [[ "$gtk_status" -ne 0 ]]; then
    exit "$gtk_status"
fi

if command -v xvfb-run >/dev/null 2>&1; then
    echo "Xvfb: available"
else
    echo "Xvfb: not found (optional; needed for headless GTK tests)"
fi

if command -v shellcheck >/dev/null 2>&1; then
    echo "ShellCheck: available"
else
    echo "ShellCheck: not found (optional)"
fi

if command -v desktop-file-validate >/dev/null 2>&1; then
    echo "desktop-file-validate: available"
else
    echo "desktop-file-validate: not found (optional)"
fi

echo "Environment check complete"
