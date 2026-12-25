# SPEC.md — Personal Agent OS for Ubuntu/Debian

> **Status:** Architectural source of truth for the first implementation  
> **Audience:** Cline / Roo Code working in a GitHub Codespaces Ubuntu container  
> **Target machine:** MacBook Air 5,2, Intel i5-3427U-class CPU, 8 GB RAM, Ubuntu 24.04 or compatible Debian/Ubuntu  
> **Primary constraint:** The user is not a software developer and uses free-tier AI services only. Prefer small, auditable changes, distro-supported packages, deterministic local behaviour and automated terminal verification.

---

## 1. Core objective and target OS

Build a **local-first Personal Agent OS**: a lightweight Linux desktop application and background service that captures information the user deliberately provides, organises it into a folder-first knowledge workspace, retrieves it, tracks tasks/workflows, and can later delegate approved tasks to free external AI services.

It is not a generic chatbot, an always-on surveillance tool, a home-server platform, or a large autonomous agent framework. Its primary value is persistent personal context and reliable execution of small workflows.

### 1.1 Supported target

- Ubuntu 24.04 LTS first; Debian 12/13 and later Ubuntu LTS are compatibility targets only after package checks.
- Python 3.11+.
- x86_64 CPU, 8 GB RAM target. Do not assume AVX2, a GPU, or more than two physical CPU cores.
- GTK 4 + PyGObject for the native desktop interface. Use distro packages, not a pip-installed Qt stack.
- `systemd --user` for the optional background service.
- No Docker, Kubernetes, PostgreSQL, Redis, vector database, browser automation farm, or always-on local LLM in the initial product.

### 1.2 User-facing behaviour in the first useful release

The app must work without an AI key or internet connection for its core functions:

1. Capture a note or text the user deliberately enters or pastes.
2. Preserve the original capture unchanged, with timestamp, selected profile and source metadata.
3. Store organised Markdown files in an ICM-style folder workspace.
4. Search and retrieve notes by text, date and profile.
5. Maintain separate personal / work / project contexts, with explicit user-controlled sharing.
6. Display useful status, errors and next actions in plain English.

AI-assisted extraction, summarisation, web research, browser context and automation are later capabilities. The app must remain useful if every AI provider is unavailable.

### 1.3 Architecture decisions already made

- **One central coordinator; hybrid identity/workspace model.** A single local core coordinates work. Each identity/profile has its own workspace and permissions. Shared knowledge is referenced deliberately; private profile content is not silently mixed into another profile.
- **Hybrid external AI execution.** Prefer a documented free API when its current terms, quota and privacy rules are acceptable. Otherwise offer a user-mediated browser handoff. Never assume a free tier is unlimited or private.
- **ICM-style Markdown folders are canonical.** Markdown and original files are the source of truth. SQLite may hold rebuildable operational state, queues and indexes only.
- **Chrome remains a supported companion surface.** A future Chrome Side Panel extension may connect through Chrome Native Messaging. It is not required for the first offline-capable native desktop release. Do not read browser cookies, passwords, session databases or full browsing history.
- **Local model is optional.** Do not install or run a model during the MVP. Evaluate llama.cpp only in a later, explicit optimisation step. Never make the app dependent on local inference.

### 1.4 Recommended stack

| Area | Required choice | Reason |
|---|---|---|
| Language | Python 3.11+ | Available on Ubuntu/Debian; fast to develop and maintain |
| Native UI | GTK 4 + PyGObject; use libadwaita only where packaged | Native Linux integration and distro-provided bindings |
| Core logic | Python standard library first | Avoid dependency churn and token waste |
| Operational state | Python `sqlite3` | No database server; rebuildable state only |
| Canonical memory | Markdown + ordinary folders | Human-readable, portable and user-owned |
| Search | `rg` / ripgrep optional; Python fallback | Proven search utility, but app remains functional without it |
| Service | `systemd --user` + Unix domain socket, added after CLI/UI work | No TCP listener and clean per-user lifecycle |
| Configuration | TOML or JSON parsed by the standard library | No YAML dependency |
| Tests | `unittest`, `compileall`, shell syntax checks | No test framework dependency required |
| Packaging | `install_and_run.sh` + `.desktop` launcher | More reliable for GTK system libraries than a rushed AppImage |

**Important PyGObject packaging rule:** On Ubuntu/Debian, use `apt` packages such as `python3-gi`, `gir1.2-gtk-4.0` and optionally `gir1.2-adw-1`. Run the GTK application with the distribution Python interpreter (normally `/usr/bin/python3`) so it can see the distro-provided `gi` bindings. Do not try to force PyGObject into a normal pip virtual environment. Do not use `sudo pip`, `--break-system-packages`, or `pip install PyGObject` as a shortcut. If a future optional agent runtime needs pip dependencies, isolate it in its own virtual environment/process rather than mixing it with GTK. See the official [PyGObject Ubuntu/Debian setup](https://pygobject.gnome.org/getting_started.html).

---

## 2. Existing repositories and system tools to leverage

Use proven tools where their scope matches. Inspect official documentation and package availability before adding any dependency. **Listing a tool here is permission to evaluate it, not permission to install every tool.**

### 2.1 Required / near-zero-dependency foundations

1. **GTK 4 / PyGObject** — native UI toolkit and Python bindings. Use system packages. Official documentation: [GTK](https://www.gtk.org/) and [PyGObject](https://pygobject.gnome.org/).
2. **Python `sqlite3`** — standard-library interface to embedded SQLite. Use only for task state, settings indexes, job status and rebuildable search metadata. Do not create a competing knowledge database. [Python sqlite3 documentation](https://docs.python.org/3/library/sqlite3.html).
3. **Git** — version the app source and, optionally, the ICM workspace. Never commit secrets, API keys, private databases or raw personal records to a public remote.
4. **systemd user services** — manage the local coordinator under the logged-in user, without a system-wide root daemon. Service files must use absolute resolved paths generated by the installer, not developer-machine paths. [systemd documentation](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html).
5. **ripgrep (`rg`)** — fast text search across Markdown. It is optional; provide a Python fallback if unavailable. [BurntSushi/ripgrep](https://github.com/BurntSushi/ripgrep).
6. **rclone** — optional encrypted backup to Google Drive or another supported remote. Use the `crypt` remote for client-side encryption; do not sync a plaintext private workspace to cloud. [rclone](https://rclone.org/) · [rclone crypt](https://rclone.org/crypt/).

### 2.2 Future integration candidates — do not install in the MVP

1. **Chrome Extensions APIs** — if/when the companion browser surface is built, use Manifest V3, the Side Panel API and Native Messaging. The extension may send only information explicitly selected or requested by the user. It must never extract cookies or credentials. Official docs: [Side Panel API](https://developer.chrome.com/docs/extensions/reference/api/sidePanel) · [Native Messaging](https://developer.chrome.com/docs/extensions/develop/concepts/native-messaging).
2. **HKUDS/nanobot** — evaluate as a replaceable agent-runtime candidate only after the deterministic core works. Inspect the current README, Python SDK, Python compatibility, dependency tree, licensing and tool permissions at implementation time. Do not assume a README snippet or a version number remains current. Do not enable shell/file-write tools by default. Repository: [HKUDS/nanobot](https://github.com/HKUDS/nanobot).
3. **llama.cpp** — optional later local inference runtime. Benchmark a small quantised model on the actual i5/8GB machine before selecting a model. No model downloads or compilation in the MVP. [ggml-org/llama.cpp](https://github.com/ggml-org/llama.cpp).
4. **Google AI Studio / Gemini API and NVIDIA NIM** — optional provider adapters only. Verify official current documentation, free-tier availability, regional eligibility, model IDs, request limits and data handling terms at implementation time. Do not hardcode guessed model identifiers or claim that a service is free indefinitely.

### 2.3 Explicitly avoid for the first release

- Docker/Compose, Kubernetes, PostgreSQL, Redis, Elasticsearch, Neo4j, Qdrant, Chroma and other database/vector stacks.
- OpenClaw, Agent Zero or a second full agent framework alongside NanoBot.
- Ollama and llama.cpp together. Pick at most one local runtime after benchmarking; initial release needs none.
- Electron, Chromium embedding, a custom browser, or a bundled web server.
- Always-on microphone, call recording, WhatsApp scraping, social account scraping, keystroke logging or passive screen capture.
- `pip install` of packages without a written reason and a pinned, verified version.
- Multiple redundant launchers, clipboard managers, schedulers or monitoring services.

---

## 3. Architecture and data boundaries

### 3.1 Logical components

- **GTK desktop UI:** capture, search, profile selection, task status, settings and explicit consent dialogs. Keep UI logic thin.
- **Application services:** deterministic operations such as capture, search, profile resolution, file creation and workflow state changes.
- **Workspace repository:** safe reads/writes under the configured ICM root; preserve raw captures.
- **Operational store:** SQLite for jobs, status, local preferences and rebuildable indexes. Use transactions and database migrations only when needed.
- **Profile manager:** maps profile IDs to workspaces, sharing permissions and service permissions.
- **Capability router:** chooses an approved local tool / API / browser handoff based on capability, privacy, current availability, cost and limits. Initially implement only a minimal registry and a safe “not configured” result.
- **Provider adapters:** isolated integrations. A provider failure must not break capture, search or UI startup.
- **Optional coordinator service:** later runs as a user service and exposes a restricted Unix socket protocol to the GTK UI and, optionally, a Chrome Native Messaging host.

### 3.2 Profiles and sharing

Start with these sample profiles, editable by the user:

- `personal`
- `work-tiaash`
- `projects`

Each profile has its own workspace directory and profile configuration. Do not create or assume Google accounts, email addresses or passwords. Profile identifiers are local labels, not login credentials.

Default policy:

- Data is private to the active profile.
- Cross-profile search is disabled unless the user explicitly chooses a shared scope.
- Sharing is implemented through explicit references or copied summaries, not by merging raw private folders.
- Never share Chrome cookies, login tokens, password stores or session files.
- Browser profile selection is metadata only. Chrome handles authentication independently.

### 3.3 Privacy and external AI

Classify content before it leaves the machine:

- `public`: may be sent to an approved provider.
- `ordinary`: requires a visible preview/approval before sending.
- `sensitive`: local-only by default; includes identity documents, credentials, private diary content, financial records, private contact details and confidential business data.

The first release should default to **no network provider enabled**. API keys must not be stored in Markdown, SQLite, source code, logs or Git. Read keys from environment variables or a desktop secret store if one is deliberately added and verified. Never print keys in logs or error messages.

No automatic paid fallback, billing enablement, subscription login automation, quota evasion, account rotation or retries that can create repeated usage charges. If the free quota is exhausted or status is unknown, stop and explain.

Any external action that sends messages, changes an account, deletes remote data, makes purchases or publishes content requires a human confirmation step. Reading local data, searching and drafting may be automatic within the selected profile's permissions.

### 3.4 Local IPC security (only when the daemon is implemented)

- Use a Unix domain socket under `$XDG_RUNTIME_DIR` (fallback: a private directory under the user's XDG state directory).
- Socket and runtime directories must be user-owned and mode `0700` / `0600` as appropriate.
- No unauthenticated TCP listener; bind to `127.0.0.1` only if there is a documented reason and an explicit security review.
- Use a small versioned JSON request/response schema with a strict message-size limit, command allowlist and input validation.
- Do not expose arbitrary shell execution, arbitrary filesystem paths or unrestricted agent tools through IPC.
- Log errors without logging note contents, API keys, credentials or private payloads.

---

## 4. Workspace and source tree

Use two separate roots:

- **Application source:** the Git repository / install directory.
- **User data:** a configurable ICM workspace, defaulting to `~/WorkGraph` unless that path already exists or the user chooses another location.

Suggested source tree:

```text
personal-agent-os/
├── SPEC.md
├── CLINE_START_PROMPT.md
├── README.md
├── LICENSE
├── pyproject.toml              # metadata only; keep runtime deps minimal
├── requirements.txt            # empty or absent until a pip dependency is justified
├── install_and_run.sh
├── uninstall.sh                # optional, never delete user data
├── .gitignore
├── src/
│   └── personal_agent/
│       ├── __init__.py
│       ├── __main__.py
│       ├── cli.py
│       ├── app.py
│       ├── config.py
│       ├── logging_setup.py
│       ├── ui/
│       │   ├── __init__.py
│       │   ├── window.py
│       │   ├── widgets.py
│       │   └── dialogs.py
│       ├── core/
│       │   ├── __init__.py
│       │   ├── capture.py
│       │   ├── search.py
│       │   ├── profiles.py
│       │   ├── permissions.py
│       │   └── workflows.py
│       ├── storage/
│       │   ├── __init__.py
│       │   ├── workspace.py
│       │   ├── markdown_store.py
│       │   └── state_db.py
│       ├── routing/
│       │   ├── __init__.py
│       │   ├── registry.py
│       │   ├── policy.py
│       │   └── router.py
│       ├── providers/
│       │   ├── __init__.py
│       │   ├── base.py
│       │   └── mock_provider.py
│       └── ipc/
│           ├── __init__.py
│           ├── protocol.py
│           └── server.py
├── config/
│   ├── default-settings.toml
│   ├── profiles.example.toml
│   └── services.example.toml
├── data/
│   └── .gitkeep
├── scripts/
│   ├── check_environment.sh
│   └── run_headless_tests.sh
├── tests/
│   ├── test_config.py
│   ├── test_capture.py
│   ├── test_workspace.py
│   ├── test_search.py
│   ├── test_profiles.py
│   ├── test_permissions.py
│   ├── test_routing.py
│   └── test_cli.py
└── packaging/
    ├── personal-agent-os.desktop
    ├── personal-agent-os.svg
    └── systemd/
        └── personal-agent-os.service
```

Do not create empty modules for every proposed feature on day one. Create files only when their milestone needs them. Keep modules small and cohesive. Avoid circular imports.

Suggested user workspace:

```text
~/WorkGraph/
├── _core/
│   ├── USER.md
│   ├── RULES.md
│   ├── ROUTING.md
│   └── PROFILES.md
├── inbox/
│   ├── raw/YYYY/MM/
│   └── processed/
├── life/
│   ├── people/
│   ├── interactions/
│   ├── timeline/
│   └── decisions/
├── profiles/
│   ├── personal/
│   ├── work-tiaash/
│   └── projects/
├── workflows/
├── knowledge/
├── references/
└── archive/
```

The app must never overwrite an existing workspace, move existing files, or recursively “organise” the user's home directory. If `~/WorkGraph` already exists, inspect it non-destructively and ask before creating or modifying any conflicting file. Preserve the original raw capture exactly; generated summaries must be separate files with a link back to the source capture.

---

## 5. Milestone build phases

**Build exactly one phase at a time.** Each phase has a definition of done. Stop at the phase gate and report results in plain English. Do not silently start the next phase.

### Phase 1 — Environment and project foundation

**Goal:** establish a reproducible, minimal Python/GTK project with a verified environment probe.

Tasks:
- Inspect the Codespaces OS, Python version, current repository, existing files and available package manager before changing anything.
- Create the minimal source tree, README, `.gitignore`, default config example and `scripts/check_environment.sh`.
- Check for Python 3.11+, GTK 4 introspection, PyGObject and optional Xvfb availability.
- Document apt package names for target Ubuntu/Debian. Do not assume Codespaces' packages prove the user's MacBook has them.
- Add a minimal CLI `--version` / `--doctor` that reports missing prerequisites without crashing.

**Verification:** `python3 --version`; `python3 -m compileall -q src tests`; `python3 -m unittest discover -s tests -v`; `bash -n scripts/check_environment.sh`; run the environment probe. Any missing optional GUI dependency must be clearly reported. Do not claim Phase 1 is complete if tests were not run.

**Definition of done:** clean project structure, environment report, no unnecessary pip dependencies, all current tests pass.

### Phase 2 — Deterministic core and CLI proof of concept

**Goal:** prove capture, profile separation, persistence and search before adding the GUI or AI.

Tasks:
- Implement safe configuration and workspace path resolution using XDG conventions where suitable.
- Implement `capture`, `list`, `search`, `profiles` and `doctor` CLI commands.
- Preserve each raw capture as a unique Markdown file with timestamp, profile ID and source metadata. Never rewrite raw content.
- Implement profile access checks and explicit shared-scope handling.
- Add SQLite only for operational status / indexes. Make it safe to rebuild from workspace files.
- Use standard library first. `rg` may be an optimisation, never a mandatory runtime dependency.

**Verification:** automated tests for capture, duplicate names, Unicode, multiline content, empty input, invalid profile, directory permissions, path traversal attempts, file-not-found, read-only location, database corruption handling and profile isolation. Run `python3 -m unittest discover -s tests -v`, `python3 -m compileall -q src tests`, and a CLI smoke test using a temporary workspace. Confirm tests do not touch the real home directory.

**Definition of done:** core use cases work offline; raw captures are immutable; searches return correct profile-scoped results; errors are visible and actionable.

### Phase 3 — Native GTK desktop interface

**Goal:** provide a usable native Linux interface on top of the tested core.

Tasks:
- Build a small GTK4/libadwaita UI: profile selector, capture input, capture action, search field/results, activity/status area and clear error messages.
- Keep UI components separate from storage, routing and business logic.
- Avoid blocking the GTK main loop during file operations or network calls. The MVP has no network call; use a safe worker pattern only where genuinely needed.
- Add accessible labels, keyboard navigation, sensible window sizing and basic dark/light theme compatibility.
- Do not add chat theatrics, animation-heavy UI or dashboards that do not serve a core use case.

**Verification:** import tests; UI construction smoke test under `xvfb-run` when available; capture/search integration tests against a temporary workspace; verify app exits cleanly. In Codespaces, headless UI tests are required; a real visual review on the target MacBook remains a separate manual acceptance check.

**Definition of done:** the UI can capture, list and search data; all core tests still pass; UI errors are displayed rather than swallowed.

### Phase 4 — Profile-aware service routing, integrations and hardening

**Goal:** add controlled extensibility without making the core depend on any provider.

Tasks:
- Add a capability/service registry with fields such as capability, provider, integration method, free-tier status, current verification date, privacy class, region/availability notes, quota/limit notes, context limits, enabled flag and fallback.
- Implement a provider interface plus mock provider. Do not add live API adapters until official documentation, current model IDs, key handling, free-tier conditions and privacy terms have been verified.
- Keep AI routing disabled by default. Add a preview/approval gate for outbound content and block sensitive content by default.
- Add a user-scoped Unix socket service only if required for multiple clients/background workflows. Validate the JSON protocol, input size, path permissions and allowed commands.
- Evaluate a Chrome Manifest V3 companion only after the desktop core works. Use Side Panel + Native Messaging. It may pass current-tab URL/title or user-selected text only after explicit user action. Never access cookies, password stores or all browsing history.
- Evaluate NanoBot as a replaceable adapter only if it demonstrably reduces code. Do not install it merely because it is listed in this specification. Disable dangerous tools by default.
- Add resilience tests: no network, DNS failure, timeout, provider 429/quota exhausted, malformed response, unavailable key, denied permission and cancellation.

**Verification:** all integrations tested with mocks first; no real API key required for tests; test that sensitive payloads are blocked; test that disabled providers are never called; test that no provider failure prevents offline capture/search; inspect logs for secrets and private note contents.

**Definition of done:** capability routing is deterministic and inspectable; external actions require approval; local functions remain independent of provider health.

### Phase 5 — Ubuntu/Debian installer and release verification

**Goal:** make the app straightforward to install and launch on the target Linux machine.

Tasks:
- Create one idempotent `install_and_run.sh` that checks the OS, architecture, Python and apt availability; installs only required GTK/PyGObject runtime packages after clear consent; installs the app into a user-owned location; creates config/data/state directories without overwriting existing data; and creates a `.desktop` launcher.
- If a user service is required, install and enable it with `systemctl --user` only after showing what it does. Keep the GUI launchable without enabling a background service.
- Provide `--check` / `--dry-run` mode and clear failure messages. Never use `curl | sh`, `sudo pip`, `--break-system-packages`, broad `apt upgrade`, `rm -rf` or destructive cleanup.
- Create an optional safe uninstall script that removes application files only after confirmation and never removes the ICM workspace, database backups or user-created files.
- Prefer the installer over an AppImage for this GTK/PyGObject stack. Do not spend time building AppImage unless it can be tested on the target OS and does not bundle conflicting GTK libraries.

**Verification:** `bash -n install_and_run.sh`; installer dry-run; repeated dry-run for idempotence; unit tests; `compileall`; headless GUI smoke test; package checks; `.desktop` validation if `desktop-file-validate` exists; verify installed files are under user/system-approved locations; verify uninstall does not touch user data. Record any tests that cannot be performed in Codespaces.

**Definition of done:** one documented installer command, a working launcher, clear diagnostics, reproducible verification report, and no known failing tests. Never claim “bug-free”; report verified scope and remaining untested conditions honestly.

---

## 6. Strict engineering guardrails

1. **No invented dependencies.** Before adding a package/repository, inspect its official source, confirm it exists, check the license, Python/OS compatibility and maintenance status, and explain why standard library / apt cannot solve the requirement. Pin versions where applicable.
2. **No placeholders in delivered functionality.** No `TODO`, `pass`, fake success, mock data presented as real data, empty handlers or “coming soon” controls in a completed phase. Mocks are allowed only in tests and must be clearly named.
3. **No silent exception swallowing.** Catch expected exceptions at the boundary, log a useful non-sensitive diagnostic and show a plain-English message. Never use bare `except: pass`.
4. **No hardcoded home paths.** Resolve user directories using `Path.home()` and XDG variables. Resolve executable/service paths at install time. Do not hardcode `/home/codespace`, `/home/shubham` or a developer-specific path.
5. **No broad permissions.** Do not run the application as root. Use user-owned files and least-privilege permissions. Ask before system package installation or enabling services.
6. **No unsafe file operations.** Validate paths under the configured workspace; defend against `..`, symlink escapes and accidental overwrite. Never delete or move user data without explicit confirmation.
7. **No secret leakage.** Never put API keys in source, config examples, Markdown memory, logs, screenshots or commits. `.gitignore` secrets and local databases.
8. **No unapproved network activity.** Network and provider integrations are opt-in. Tests must use mocks and run without API keys. Never make a paid call or enable billing.
9. **No unbounded agent tools.** No arbitrary shell access, sudo, unrestricted file access, destructive tools, hidden background actions or self-modifying code. Every tool has an explicit schema and permission check.
10. **No unnecessary dependencies or abstraction.** Prefer a few small modules. Do not add frameworks, plugin systems, async infrastructure, vector search or an ORM before an actual tested need.
11. **No GUI-only testing.** Every core feature must be testable from the terminal. GUI tests are additional, not a replacement for unit tests.
12. **No claiming completion without evidence.** Report exact commands run, exit status, skipped tests and known issues at each phase gate.
13. **Small edits only.** Change the smallest number of files needed for the current phase. Avoid repository-wide rewrites or formatting unrelated files.
14. **Keep the app useful offline.** Capture, storage, profile separation and local search must never require an AI API.

---

## 7. Required verification commands

Use these as a baseline; adapt paths only when the repository layout requires it:

```bash
/usr/bin/python3 --version
/usr/bin/python3 -m compileall -q src tests
/usr/bin/python3 -m unittest discover -s tests -v
bash -n install_and_run.sh
bash -n scripts/check_environment.sh
```

When available:

```bash
xvfb-run -a /usr/bin/python3 -m unittest discover -s tests -v
desktop-file-validate packaging/personal-agent-os.desktop
shellcheck install_and_run.sh scripts/check_environment.sh
```

Never report a command as passed unless it was actually executed and returned success. If a command is unavailable, report it as skipped with the reason.

---

## 8. Acceptance criteria for the first complete release

- Installs and launches on Ubuntu 24.04 with 8 GB RAM without Docker or a local LLM.
- Core capture, profile separation and search work with networking disabled.
- Raw captures remain unchanged and have traceable metadata.
- The workspace is human-readable and can be used without the application.
- Sensitive information is not sent to external providers by default.
- API keys are not exposed in logs, Git or workspace Markdown.
- No cookie/session scraping or passive surveillance exists.
- GTK interface is responsive and does not block during slow operations.
- All automated tests pass in the environment in which they are claimed to pass.
- Installer is repeatable and does not overwrite or delete user data.
- Documentation clearly distinguishes what was tested in Codespaces from what must be checked on the MacBook.

## 9. Implementation priority

Build in this order and do not skip ahead:

1. Offline capture and search.
2. Profile separation and permissions.
3. GTK desktop UI.
4. Optional daemon / IPC and browser companion.
5. Approved AI provider adapters and workflows.
6. Encrypted backup and optional local inference.

**The success criterion is a dependable personal information system, not the number of AI features.**
