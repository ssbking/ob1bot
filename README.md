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

## Local daemon and Chrome side panel

Start the per-user daemon in one terminal:

```bash
~/.local/bin/pda-agentd
```

It creates a private Unix socket at `$XDG_RUNTIME_DIR/pda-agent/agent.sock`,
or `/tmp/pda-agent-$UID/agent.sock` when the runtime directory is unavailable.
Daemon logs rotate under `~/.local/state/personal-agent-os/logs/`. Task queue
state is currently in memory and is lost when the daemon stops. The IPC profile
`tiaash` is isolated in the existing canonical `work-tiaash` workspace; a
client cannot submit a workspace path.

The v1 newline-delimited JSON protocol is restricted to
`profile.register`, `profile.status`, `capture.create`, `task.submit`,
`task.cancel`, `task.list`, `approval.respond`, `handoff.prepare`, and
`workflow.resume`. Unknown types and payloads over 256 KiB are rejected.

To try the Chrome extension, open `chrome://extensions`, enable Developer
mode, and load the installed `~/.local/share/personal-agent-os/extension`
directory as an unpacked extension. Copy its exact 32-character extension ID,
then register the native host:

```bash
python3 ~/.local/share/personal-agent-os/deploy/install_native_host.py \
  --extension-id YOUR_32_CHARACTER_EXTENSION_ID
```

The deploy command refuses to overwrite an existing host manifest. The panel
captures only text you type or paste. Handoff preparation shows a preview;
copying is a separate manual action and nothing is automatically submitted.

## Optional local llama.cpp SLM

The `SlmAdapter` is **disabled by default**. It does not start a model or
contact a service unless a caller explicitly enables it. With no local model
loaded or when the local server is unavailable, it returns a clearly labeled,
deterministic mock fallback. Non-public content requires explicit approval;
sensitive content is permitted only through this local-only adapter after that
approval. The adapter accepts only loopback `llama-server` URLs, disables
environment proxies and refuses redirects. `llama-cli` runs with `--offline`.
No remote API, API key, model download, or paid service is used.

The default context window is 2048 tokens with at most 128 generated tokens.
For a local server, start it with a matching small context and loopback-only
binding, for example:

```bash
llama-server -m /path/to/model.gguf --host 127.0.0.1 --port 8080 -c 2048
```

Then opt in for one CLI invocation. Non-public text requires explicit approval:

```bash
PYTHONPATH=src python3 -m personal_agent slm \
  "Text to summarize" --enable-local --server-url http://127.0.0.1:8080 --approved
```

Or use an already installed local `llama-cli` and an existing `.gguf` file:

```bash
PYTHONPATH=src python3 -m personal_agent slm \
  "Text to summarize" --enable-local --llama-cli llama-cli \
  --model /path/to/model.gguf --approved
```

An optional model candidate mentioned for evaluation is
`LFM2.5-1.2B-Instruct-GGUF` in Q4_0 or Q4_K_M. This repository does not select,
download, or verify that model; confirm its current source, license and memory
requirements before obtaining it.

### Intel i5-3427U CPU build notes

Check the target machine rather than inferring features from Codespaces:

```bash
lscpu | grep -i avx
```

The target i5-3427U is specified as AVX-only (no AVX2/FMA). Build llama.cpp
without native host detection, AVX2 or FMA; the explicit FMA switch matters
because upstream CMake defines it separately:

```bash
cmake -B build \
  -DGGML_NATIVE=OFF \
  -DGGML_AVX=ON \
  -DGGML_AVX2=OFF \
  -DGGML_FMA=OFF
cmake --build build --config Release
```

Do not use a prebuilt AVX2 binary on that CPU. Codespaces reports different
virtual CPU flags and does not verify this target build. No llama.cpp compile,
model download, or inference was run here.

The adapter follows the upstream
[llama.cpp server documentation](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md),
[CLI documentation](https://github.com/ggml-org/llama.cpp/blob/master/tools/cli/README.md),
and [GGML CMake options](https://github.com/ggml-org/llama.cpp/blob/master/ggml/CMakeLists.txt).

## Quick Chrome and AVX-only setup

In Chrome, open `chrome://extensions`, enable Developer mode, choose **Load
unpacked**, and select this repository's `extension/` directory. Copy the
extension's exact ID and register it with the native host:

```bash
python3 deploy/install_native_host.py \
  --extension-id EXACT_32_CHARACTER_ID \
  --host-path "$PWD/native_host/host.py"
```

Use `--replace` (or `--force`) only when intentionally replacing the existing
native host manifest.

For the AVX-only i5-3427U, build `llama.cpp` without AVX2/FMA:

```bash
cmake -B build \
  -DGGML_NATIVE=OFF -DGGML_AVX=ON -DGGML_AVX2=OFF -DGGML_FMA=OFF
cmake --build build --config Release
```

With a local server running on `127.0.0.1:8080` and an existing GGUF model,
make one explicitly approved local check:

```bash
PYTHONPATH=src python3 -m personal_agent slm \
  "local SLM smoke check" --enable-local \
  --server-url http://127.0.0.1:8080 --approved
```
