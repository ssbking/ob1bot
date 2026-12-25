# Personal Agent OS

This repository implements a local-first personal knowledge workspace. The
current version provides the Phase 1 project foundation and environment
diagnostics only.

## Requirements

- Ubuntu 24.04 or a compatible Debian/Ubuntu system
- Python 3.11 or newer
- GTK 4 and PyGObject for the later native desktop interface

The application uses the distribution Python interpreter. On Ubuntu/Debian,
GTK and PyGObject should be installed with:

```text
python3-gi python3-gi-cairo gir1.2-gtk-4.0
```

Do not install PyGObject with pip in a normal virtual environment. Package
installation requires the user's approval.

## Phase 1 checks

Check the interpreter and environment:

```bash
/usr/bin/python3 --version
bash scripts/check_environment.sh
PYTHONPATH=src /usr/bin/python3 -m personal_agent --version
PYTHONPATH=src /usr/bin/python3 -m personal_agent --doctor
```

Run the baseline tests:

```bash
/usr/bin/python3 -m compileall -q src tests
/usr/bin/python3 -m unittest discover -s tests -v
bash -n scripts/check_environment.sh
```

## Phase 2 CLI smoke test

Use an isolated temporary workspace while testing:

```bash
PYTHONPATH=src /usr/bin/python3 -m personal_agent \
  --workspace /tmp/personal-agent-test capture "Local-only note" --profile personal
PYTHONPATH=src /usr/bin/python3 -m personal_agent \
  --workspace /tmp/personal-agent-test search "Local-only" --profile personal
PYTHONPATH=src /usr/bin/python3 -m personal_agent profiles
```

## Phase 3 desktop interface

Launch the native interface after GTK 4 and PyGObject are installed:

```bash
PYTHONPATH=src /usr/bin/python3 -m personal_agent ui
```

## Phase 4 mock routing

No live provider is enabled. List the mock registry and exercise it only
through the approved mock boundary:

```bash
PYTHONPATH=src /usr/bin/python3 -m personal_agent providers
PYTHONPATH=src /usr/bin/python3 -m personal_agent route summarize "Ordinary text" --approve
```

## Phase 5 installation

Check or preview the installer without changing files or packages:

```bash
./install_and_run.sh --check
./install_and_run.sh --dry-run
```

Perform the user-consented install and launch:

```bash
./install_and_run.sh
```

The installer uses user-owned directories under `~/.local`, `~/.config`, and
`~/.local/state`. It asks before apt package installation and never deletes an
existing ICM workspace. Remove the application without deleting personal data:

```bash
./uninstall.sh
```
