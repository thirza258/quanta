# Quanta Desktop

A native C++20/Qt 6 desktop application for the Quanta quantitative learning and
research platform. It is a first-class client of the existing Quanta API, not a
browser wrapper.

## What it does

- **Curriculum and lessons** — the same catalog, progress, checkpoints, and
  exercises as the web platform, cached for offline reading.
- **Native code workspace** — Python execution in an isolated worker process,
  C/C++ project builds with compiler detection, diagnostics, and sandboxed runs.
- **Trading simulator** — a native terminal over the server-authoritative paper
  account. The server uses the existing C++17 engine; the desktop never implements
  a second order engine.
- **Strategy Lab** — deterministic backtests over the existing C++ market engine,
  with drawdown, benchmark, metrics, trade list, and Markdown/JSON/CSV export.
- **Research registry** — create hypotheses, queue parameter sweeps, follow run
  progress, export reports, and keep local experiments alongside server ones.
- **Datasets** — streamed CSV import, Parquet import (metadata and preview through
  optional pyarrow), validation, SHA-256 fingerprints, previews, and export.
- **Workspace and synchronization** — a local workspace with version-aware sync,
  explicit conflict review, offline queuing, crash recovery, backup/restore, and
  ZIP import/export with path-traversal protection.
- **AI assistant** — the existing course assistant with an explicit, previewable
  context model. Requests are never sent implicitly; credentials and files are
  never attached automatically.
- **Desktop conveniences** — command palette, global search, deep links
  (`quanta://...`), file associations, notifications, multi-window simulator and
  assistant, environment doctor, structured logs, secure credential storage, and
  update checks.

## Requirements

- CMake 3.21+
- C++20 compiler (GCC 11+, Clang 14+, MSVC 2022)
- Qt 6.5+ with Core, Gui, Widgets, Network, Concurrent, Sql; Test for tests;
  DBus on Linux
- Linux: OpenGL and XKB development packages
- Optional: Python 3.10+, GCC/Clang/MSVC for local execution, Git

The desktop links the existing engine sources in `../backend/engine` for
non-MSVC builds. MSVC builds use the server simulator because the engine's
exact-decimal core uses `__int128`.

## Build and test

```sh
cmake -S desktop -B desktop/build/dev -G Ninja \
  -DCMAKE_BUILD_TYPE=Debug -DBUILD_TESTING=ON
cmake --build desktop/build/dev
ctest --test-dir desktop/build/dev --output-on-failure
./desktop/build/dev/QuantaDesktop
```

If Qt is not on the default search path, add `-DCMAKE_PREFIX_PATH=/path/to/Qt/6.8.3/gcc_64`.
On a minimal Linux host, install `libgl1-mesa-dev`, `libxkbcommon-dev`,
`libxkbcommon-x11-dev`, and the xcb cursor package.

Tests cover API request/error handling, JSON utilities, log redaction, ZIP
traversal rejection and round-trips, workspace persistence/migration, version-aware
merge, SQLite offline queues, CSV parsing, deep links, file-schema validation,
path safety, version comparison, an engine-backed backtest, and the theme.

## Design tokens

The desktop does not choose its own colours. `frontend/src/styles/tokens.css`
is the product's single source of truth for colour, typography, spacing, radius
and motion; `tools/generate_design_tokens.py` translates it into
`src/ui/DesignTokens.h`, which `src/ui/Theme.cpp` turns into a `QPalette`, an
application font and a style sheet.

After changing a token, regenerate and commit the header:

```sh
python3 desktop/tools/generate_design_tokens.py
```

The header is committed so that building needs no Python. The
`quanta_desktop_token_drift` test re-runs the generator with `--check` and fails
if the header no longer matches `tokens.css` — in either direction, whether the
web tokens moved or the header was edited by hand. `quanta_desktop_theme_tests`
then checks that every colour the style sheet paints is one of that theme's
tokens, and that no text is set below the 12px floor.

Inter and IBM Plex Mono are *not* bundled with the desktop; the generated font
lists name them first and fall back to whatever the machine has.

## Packaging

The CI matrix builds and tests Linux x64, Windows x64, macOS arm64, and macOS
x64. Release artifacts are produced from tags matching `v*` by
`.github/workflows/release.yml`:

| Platform | Artifact |
| --- | --- |
| Windows x64 | `Quanta-Windows-x64.zip` (portable, windeployqt) |
| Linux x64 | `Quanta-Linux-x64.AppImage` (linuxdeploy + Qt plugin) |
| macOS arm64 | `Quanta-macOS-arm64.dmg` (macdeployqt) |
| macOS x64 | `Quanta-macOS-x64.dmg` (macdeployqt) |

Helpers live in `packaging/`. The desktop installs without requiring a separate
Qt installation. macOS builds are unsigned; distribute with your normal signing
and notarization process for production.

## Architecture

```text
src/
  app/          application composition, lifecycle, controller, paths
  api/          asynchronous Qt Network client, typed requests/responses, endpoint map
  auth/         authentication and OS secure credential storage
  workspace/    local workspace, SQLite offline store, sync/conflicts, ZIP archives
  courses/      catalog, lessons, progress, exercises and exams
  simulator/    server simulator client + the single C++ engine boundary
  research/     server registry, local backtest engine, run queue
  assistant/    AI provider abstraction and assistant service
  execution/    isolated QProcess execution, limits, monitoring, cancellation
  projects/     .qproject format, compiler detection, builds, diagnostics
  datasets/     streaming CSV parser and dataset library
  certificates/ certificate cache, verification, PDF export
  settings/     QSettings-backed configuration
  notifications/, system/, ui/
tests/unit/     Qt Test coverage
packaging/      desktop entry, icons, Info.plist, platform packagers
tools/          design-token generator (web tokens.css -> src/ui/DesignTokens.h)
```

The application layer owns services; pages only consume service signals and
never call the network directly. All network, compiler, research, and dataset
work is asynchronous. User code is never evaluated in the main process.

## Security and privacy

- HTTPS is required except loopback development servers; TLS validation is on.
- Session cookies use Windows Credential Manager, macOS Keychain, or Linux Secret
  Service through D-Bus. Without a keyring the session is memory-only.
- Passwords are never written to JSON, SQLite, configuration, or logs. Log fields
  redact passwords, tokens, cookies, API keys, and authorization headers.
- Executions run in separate processes with cleaned environments, timeouts,
  output caps, and OS resource limits/job objects.
- Archive import rejects absolute paths, `..`, drive paths, backslashes, symlinks,
  ZIP64 bombs, excessive entry counts, and oversized extraction.
- AI context is opt-in per request, previewable, and excludes credentials and
  workspace files by default. No telemetry is collected.
- Update checks request only the public GitHub release metadata; they never send
  account state or cookies.

## Backend compatibility

The client consumes the existing routes under `/api/v1`: `/auth`, `/courses`,
`/workspace`, `/exercises`, `/exams`, `/certificates`, `/simulator`, `/data`,
`/sandbox`, `/research`, `/assistant`, and `/analytics`. Workspace state keeps the
web schema (`completed`, `lastLesson`, `drafts`, `notes`, `experiments`,
`submissions`, `examDrafts`, `examAttempts`, `runs`) so progress can move between
platforms. API compatibility is checked against major version 1.

## Limitations in this release

- Live simulator orders require connectivity; offline mode provides an
  engine-generated chart and all local education/research tools.
- Online exercise and exam grading is queued when offline and submitted later;
  certificates are issued by the server.
- The assistant is a cloud request; offline AI is unavailable. The
  `AIProvider` boundary is ready for a future local model provider.
- macOS archives are unsigned.
