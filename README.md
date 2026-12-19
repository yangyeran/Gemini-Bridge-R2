# Gemini Bridge

> **R2** is based on [Sword-New-New/Gemini-Bridge](https://github.com/Sword-New-New/Gemini-Bridge) v0.2.4 (MIT). [R2 build and checks](docs/R2.md).

**English** | [简体中文](README.zh-CN.md)

Connect Gemini Web and the official Gemini Desktop client to your **Linux, macOS, or Windows** machine so Gemini can read projects, edit files, inspect Git repos, and run local commands—while you review diffs, approve one action at a time, or stop running commands right from the conversation.

Zero port-forwarding and zero VPS required: works out of the box with a free **Cloudflare Quick Tunnel** (with automatic `localhost.run` SSH fallback on 429/unavailability), or bring your own reverse proxy / Tailscale Funnel / Cloudflare Named Tunnel via `serve` or `tunnel`.

## Paste to Your Local Agent to Install

> Install R2 from the private repository https://github.com/yangyeran/Gemini-Bridge-R2. Check and back up any existing installation, including its extension ID and path. Use authenticated GitHub CLI to fetch main and record the commit. Stop if access fails; never substitute upstream. Build with `node extension/build.mjs` and install the local host from the same checkout using `scripts/install.ps1` (Windows) or `scripts/install.sh` (Linux/macOS). Do not use bootstrap or load duplicate extensions. Preserve existing projects, permissions and pairing. Let me choose a test folder with reads allowed and writes set to ask. Verify a new file is absent before approval and readable after approval. I will confirm public tunnels, login and authorization.

Supports **Linux, macOS, and Windows**. Optional headless web preview is available across platforms, the standalone Desktop Companion targets Windows, and Godot playtesting/recording is verified on Linux. Web screenshots are saved locally alongside console/network diagnostics; if Gemini Web occasionally fails to read an MCP image block directly, attach the saved screenshot file to the chat.

## Key Features

- **Native-Feeling Gemini Web UI**: Injects an isolated Shadow DOM control island and compact approval cards that match Gemini's light and dark themes without breaking page layout. Docks centered at the top on new chats and smoothly settles beneath the prompt box once a conversation starts.
- **Local-First Security Boundary**:
  - All permission changes and approval decisions run **strictly over browser Native Messaging**—no public control port is ever exposed.
  - Approval cards support **Allow once / Allow all / Deny** with collapsible file diffs. Optional `--approval-wait` (`0–45` seconds) lets quick local approvals return the tool result in the same MCP round-trip.
  - **Controlled Command Execution (`run_command` / `command_status` / `stop_command`)**: Prompts by default with highlighted command and working directory. A split approval button switches between **Allow similar (e.g., `npm`)** and **Allow all commands** (auto-disabled for compound or high-risk commands), with background handoff, log tailing, and full child-process tree termination.
  - High-risk actions (file deletion, Git push, Linux power control) are gated separately with live visual status indicators.
- **Background completion alerts** are off by default. Enable them in **Settings → More Settings** to show a desktop notification with the chat title when a reply finishes while you’re in another tab or app. The setting applies to all Gemini tabs. Clicking a browser notification returns to the original tab. Native macOS alerts only display the message. **Test notification** works with alerts off and omits the chat title.
- **Guardrailed Permission Controls**:
  - Opens to a clean summary (**Ask** / **Auto-allow** plus an independent *Auto-skip web consent* toggle synced across tabs), while granular per-action three-state toggles live inside a collapsed *More Settings* drawer (with one-click revocation of approved command prefixes).
  - Custom exceptions (e.g., auto-allow delete or a specific command prefix) are surfaced directly in the summary so you always know your current risk posture.
  - *Auto-skip web consent* is **off by default** and controlled independently (once enabled, it skips all confirmation cards on the Gemini page, including other cloud apps and run-command cards) and requires explicit confirmation before enabling.
- **Per-Chat Workspace Binding & Session Modes**: Independently bind each Gemini chat tab to a different registered workspace without changing the global default, and tighten per-chat safety modes (**Inherit** / **Read-only** / **Ask** / **Paused**) independently per conversation.
- **Nested projects and whole-disk access**: The most specific workspace controls each file. Parent searches skip unauthorized subprojects. To register a volume root, enable whole-disk access once under More Settings or in the sidebar or desktop Overview. This does not grant project permissions. Turning it off leaves registered subprojects usable. File tools still block protected paths; shell commands and tasks are not sandboxed.
- **Mid-Run Live Notes & Steer (`note` / `steer`)**: Queue live notes or steering instructions for the current chat—or broadcast across all chats—while Gemini is working, plus `gemini-bridge reply` receipts from local scripts.
- **Interactive File Cards (`GB_FILES_V1`)**: Successful file tools issue chat-scoped `fileRef` tokens rendered inline as one-click cards that highlight the file or folder in your OS file manager (strictly reveal, never execute).
- **Bilingual UI (English & 简体中文)**: Unified `auto` / `en` / `zh-CN` language preference synced across the browser extension, side panel, and Desktop Companion.
- **Single-Codebase MV3 Extension**: Zero-dependency build outputs packages for both **Firefox** (Mozilla AMO signed `.xpi` on Releases) and **Chrome / Edge / Brave** with minimal permissions (`https://gemini.google.com/*`, `nativeMessaging`, `notifications`, local `storage`, plus `sidePanel` on Chromium). **Zero telemetry, zero data collection.**
- **Modular Plugin Architecture**: The core stays lean with no browser-engine or game-engine dependencies. Install optional plugins like `plugins/web` (local headless Chromium screenshots & console/network diagnostics) or `plugins/godot` as needed—permission switches appear automatically in *More Settings*.
- **Standalone Desktop Companion (Windows)**: Run `gemini-bridge app` for a native window and system tray that shares the local control plane in-process (no extra HTTP control port). Start/stop `tunnel` or `serve`, configure a Cloudflare Named Tunnel, or enable 256-bit secret-URL mode for direct pairing with the official Windows Gemini desktop client without external browser OAuth redirects.

---

## Repository Layout

```text
.
├── extension/          # Cross-browser MV3 extension source & zero-dependency builder
│   ├── src/            # Extension source & standalone UI preview (preview.html)
│   ├── manifest.firefox.json
│   ├── manifest.chromium.json
│   └── build.mjs       # Builds dist/firefox/, dist/chromium/, and release ZIPs
├── backend/            # Local MCP server, approval engine, command runner, CLI & Native Host
├── plugins/
│   ├── web/            # Optional plugin: loopback web preview, interaction, screenshots & diagnostics
│   └── godot/          # Optional plugin: Godot playtesting, recording & runtime inspection
├── scripts/            # Linux / macOS / Windows install scripts & unified verification (check.py)
├── skills/
│   └── gemini-bridge-local-code/
│       └── SKILL.md    # Optional lightweight skill template for reliable local-code MCP routing
└── docs/
    ├── PROTOCOL.md                # Native Messaging v1 & plugin extension contract
    └── CLOUDFLARE_NAMED_TUNNEL.md # Step-by-step Cloudflare Named Tunnel fixed-domain guide
```

---

## Install private R2

Requires Python 3.11+, Node.js, Git and GitHub CLI. Check private access with `gh auth status`. The inherited bootstrap scripts and extension update links target upstream, not R2. Back up existing installations and verify their extension IDs before upgrading. Do not load duplicate extensions.

### 0. First checkout

```bash
gh repo clone yangyeran/Gemini-Bridge-R2 -- --branch main
cd Gemini-Bridge-R2
git rev-parse HEAD
```

### 1. Install the Browser Extension

Build the R2 extension from the repository root:

```bash
node extension/build.mjs
```

Build outputs are written to `dist/`:

- **Chrome / Edge / Brave**:
  1. Open `chrome://extensions` (or `edge://extensions`) and enable **Developer mode**.
  2. Click **Load unpacked** and select `dist/chromium/`.
  3. The Extension ID is fixed (`emacdnjklablpggjeffmmnmjpfdjieal`) via `manifest.chromium.json` and pre-registered automatically by the install scripts—**no manual ID copying required** (only pass `-ChromeId` / `--chrome-id` if you customized the manifest key).
- **Firefox**:
  - Upstream signed packages do not include R2 changes.
  - Development: Run `web-ext run --source-dir dist/firefox --start-url https://gemini.google.com/app`.

### 2. Install the Local Service & Register Native Messaging

On **Windows**, run in a regular (non-elevated) built-in `powershell` (or `pwsh`). Both Firefox and the fixed Chromium Extension ID are registered automatically; append `-Web` for local web screenshot support:

```powershell
# Recommended: install local service + desktop companion + desktop shortcut
powershell -ExecutionPolicy Bypass -File .\scripts\install.ps1 -Desktop -Shortcut

# Core CLI & browser Native Host only (without desktop companion)
powershell -ExecutionPolicy Bypass -File .\scripts\install.ps1
```

Open a new terminal after installation. On **Linux / macOS**:

```bash
# Base installation (auto-registers Firefox + fixed Chromium Extension ID)
bash scripts/install.sh

# Optional: install local headless web preview & screenshot plugin
bash scripts/install.sh --web

# Optional: install Godot engine plugin (combinable with --web)
bash scripts/install.sh --godot
```

### 3. Register a Project & Connect to Gemini

```bash
# Register a local project directory (optionally pass --tasks-file for preset tasks)
gemini-bridge add /path/to/your-project

# Start the local MCP service + free temporary HTTPS tunnel
# (tries Cloudflare Quick Tunnel first; auto-falls back to localhost.run over SSH if cloudflared is missing or hits HTTP 429)
gemini-bridge tunnel

# Or force a specific temporary tunnel provider: auto | cloudflare | localhost.run
gemini-bridge tunnel --tunnel-provider localhost.run
```

On Windows, register projects with e.g. `gemini-bridge add "D:\MyProject"` (or add/remove workspaces live in the extension or Desktop Companion UI). Temporary tunnel URLs change on restart and require updating the `/mcp` URL in Gemini, **while existing chats preserve continuity via automatic / one-click session ticket rebinding**: after reconnecting, opening or clicking *Insert token* / *Activate* in an existing chat automatically rebinds its session ticket, session mode, and bound workspace to the new connection.

Open Gemini Web's **Left sidebar → More / Settings → Connected Apps → Custom** (direct link: `https://gemini.google.com/apps`) and paste the printed `/mcp` HTTPS URL. On first pairing, run `gemini-bridge approve <PAIRING_CODE>` in your terminal to authorize locally, then refresh Gemini—the control island turns green when connected.

> **Bring your own gateway**: Prefer your own HTTPS reverse proxy, Tailscale Funnel, or loopback-only setup? Use `gemini-bridge serve --origin https://your-domain.example`. For a permanent custom Cloudflare domain that survives restarts without updating `/mcp` (or when Quick Tunnel hits HTTP 429 and you want a fixed domain instead of `localhost.run` fallback), pass `--tunnel-token <TOKEN> --origin https://your-domain.example` to `tunnel` or `app` (prefer setting `GEMINI_BRIDGE_TUNNEL_TOKEN` via environment variable; see the step-by-step [Cloudflare Named Tunnel Guide](docs/CLOUDFLARE_NAMED_TUNNEL.md)).
> For the official Windows desktop client, launch `gemini-bridge app` (or the desktop shortcut) to manage `tunnel`/`serve`, optionally enable *Secret-URL mode* (no browser OAuth redirect), and copy the MCP URL with one click. Never sync your local state directory to cloud drives. See [backend/README.md](backend/README.md) for full CLI and test documentation.

### 4. Activate & Verify in a New Chat

To save context, Gemini Web does not automatically attach custom MCP connectors to new chats:

1. **Click "Activate" on the control island** (or type `@` in the prompt box and select your local connection). The extension mounts the official MCP chip while preserving any text you already typed.
2. **Send a quick check**: Ask Gemini to inspect your default local project status, then test a write action to confirm the local approval card pops up as expected.

> **Tool Guidance & Optional Skill**: The MCP server includes built-in bilingual tool instructions that steer Gemini to inspect, patch, and verify local projects safely. For even more consistent workflows, see the optional skill template in [skills/gemini-bridge-local-code/SKILL.md](skills/gemini-bridge-local-code/SKILL.md).

---

## Standalone Frontend Preview (No Backend Required)

Preview all extension UI states (generic core, Godot plugin, first-run onboarding, high-risk approval cards, save conflicts) directly in any browser:

```bash
python3 -m http.server 18765 --bind 127.0.0.1 --directory extension/src
# Open http://127.0.0.1:18765/preview.html
```

---

## Windows Window Screenshots

On an interactive Windows desktop, `list_windows` enumerates visible, non-minimized top-level windows (title, process basename, dimensions, and `unique_title`) using the selected project's `read` permission, and `window_screenshot` captures a single unique window by exact title in an isolated subprocess (8s timeout with one retry). Captures also reuse the selected project's `read` permission, protect against window swaps via `window_identity`, and return a `screenshot_path` plus a 15-minute connection-scoped download ticket that can be passed directly to `read_image` without copying files into your project. Some protected or hardware-accelerated windows may not render.

## Optional Plugins (Web Preview / Godot)

The core ships without browser-engine or game-engine dependencies. Enable plugins on demand:

- **Web Preview & Screenshots (`plugins/web`)**: Install with `--web` on Linux/macOS (`-Web` on Windows `install.ps1`) to enable `web_screenshot`, `web_open`, `web_interact`, and `web_close`. Runs a sandboxed headless Chromium restricted strictly to same-origin local loopback URLs (blocking cross-port, external, and `file://` navigation), returning crisp WebP screenshots plus console, page, and network errors. See [plugins/web/README.md](plugins/web/README.md).
- **Godot Playtesting & Inspection (`plugins/godot`)**: Install with `--godot` to launch isolated Godot sessions, send bounded input sequences, capture screenshots/clips, and inspect runtime state. See [plugins/godot/README.md](plugins/godot/README.md).

After installing a plugin and restarting `gemini-bridge`, its three-state permission switch appears automatically under *More Settings*.

---

## Compliance & Disclaimer

- **Independent Open-Source Project**: Gemini Bridge is an independent community project not affiliated with, sponsored by, or endorsed by Google LLC. All product names and trademarks belong to their respective owners.
- **Standard Official Protocol**: Tool calls use Google's official Custom Connected Apps (remote MCP) protocol. Gemini Bridge **does not reverse-engineer private web APIs, bypass paywalls or authentication, or automate unattended bulk requests**. The in-page island is strictly a local control and approval UI; activation is user-initiated and never sends messages on your behalf.
- **Platform Policy Boundaries**:
  - Gemini Bridge does not bundle autonomous agent-to-agent dispatch adapters, aligning with Google's [Connected Apps Policy](https://developers.google.com/connected-apps/connected-apps-policy).
  - *Auto-skip web consent* is **off by default** and controlled independently (never auto-enabled by *Auto-allow*); once enabled, it skips all web confirmation prompts on the Gemini page (including renamed connectors, other cloud apps, and run-command cards), while all local writes, deletes, and commands remain governed by Bridge's local permission engine.
  - We recommend setting your connector to **Always allow** via Gemini's *More → Customize* menu first. Automatically skipping platform consent prompts may violate Google's [Connected Apps Policy](https://developers.google.com/connected-apps/connected-apps-policy) or [Gemini Guidelines](https://support.google.com/gemini/answer/18481641) and could result in service restrictions—enabling it is your informed choice and responsibility.
- **Local Security & Responsibility**:
  - `run_command` executes under your OS user account and, when permitted, can access local resources outside registered projects. Always work under Git version control and use per-session *Read-only* or *Ask* restrictions as needed.
  - Protect your local state directory, pairing credentials, secret URLs, and Named Tunnel tokens—never sync them to public cloud storage or commit them to Git.
  - Provided "AS IS" under the [MIT License](LICENSE). The authors are not liable for data loss, system changes, or third-party account restrictions resulting from use or misconfiguration.

## Protocol & License

- Native Messaging v1 and plugin contracts: [docs/PROTOCOL.md](docs/PROTOCOL.md).
- License: [MIT License](LICENSE).

## Contributing & Verification

From the repository root (with backend Python dependencies and Node.js installed), run:

```bash
python scripts/check.py
```

This runs all backend unit tests, frontend regression tests, dual extension builds, and ZIP verification in one pass.

Built with multi-model collaborative development and cross-verification:

- **Gemini 4 Neon**: Cross-browser extension, in-page control island & approval UX, documentation
- **GPT 6.2 Sol**: Local MCP backend, permission & approval engine, cross-browser Native Host, optional plugins
- **GPT 6.2 Astra**: Security boundary auditing, architecture review, and independent end-to-end regression testing
