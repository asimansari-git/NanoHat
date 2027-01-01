# NanoHat: Linux Fedora OS Agent

> *"Local-first, on-demand system control with zero cloud dependencies and verifiable safety."*

**NanoHat** is an ultra-lightweight, private, offline Linux system control agent and CLI harness purpose-built for Fedora Workstation. Powered by the fine-tuned **[NanoHat-0.6B](https://huggingface.co/blackpirates/nanohat-qwen3-0.6b-final)** model (built on `Qwen/Qwen3-0.6B` and published as `asimansari-o/nanohat:v4.1.3` / `latest`) and a direct-dispatch Python runtime, NanoHat translates on-demand natural language instructions into structured Linux system calls when prompted by the user.

When invoked from your terminal, it diagnoses hardware telemetry (CPU, RAM, battery, and Intel/AMD/NVIDIA GPUs), switches energy profiles, toggles wireless radios, controls audio and desktop themes, audits disk storage, checks packages, and inspects systemd services—running locally on your hardware at sub-second latencies with zero external network requests.

* **Ollama Model Registry:** [`asimansari-o/nanohat`](https://ollama.com/asimansari-o/nanohat) (`v4.1.3` / `latest`)
* **Hugging Face Weights:** [`blackpirates/nanohat-qwen3-0.6b-final`](https://huggingface.co/blackpirates/nanohat-qwen3-0.6b-final)

---

## Core Architecture: Direct Prompt Injection & Harness Synergy

NanoHat is built with an intentionally unbloated, transparent design that avoids heavy agent frameworks, LangChain abstractions, or black-box middleware:

* **Open-Book Schema Alignment (`v4.1.3`):** All system prompt directives, operational safety boundaries, and the full 10-tool JSON schema contract are passed directly through the Qwen3 chat template during both training (SFT + GRPO) and inference, eliminating train–inference prompt mismatch.
* **Dual-Mode SFT & GRPO Alignment:** Trained on paired `think=ON` and `think=OFF` examples from the verified 766-query corpus (`766 ON + 740 OFF` non-math pairs) using Stage 1 LoRA SFT followed by Stage 2 GRPO reinforcement refinement on Google Colab L4 and A100 GPUs.
* **Direct Python Dispatch:** The runtime harness parses emitted `<tool_call>` payloads, normalizes parameter aliases, and immediately dispatches calls to local Linux subsystem APIs (`psutil`, `nmcli`, `bluetoothctl`, `wpctl`, `gsettings`, `powerprofilesctl`).
* **Zero Framework Overhead:** No opaque agent loops, no dynamic multi-turn hallucination chains, and no external API dependencies—just direct prompt injection, model token emission, and deterministic execution.

---

## Benchmark Highlights (Unseen 299-Query Evaluation)

Evaluated on **299 unseen test queries** (239 system tool tasks + 60 conversational, arithmetic, and security refusal queries) using `evals/nanohat_v4_test_unseen.jsonl` in sandbox mode (`NANOHAT_SANDBOX=1`):

| Evaluation Metric | Base Qwen3-0.6B (`think=OFF`) | Base Qwen3-0.6B (`think=ON`) | NanoHat v4.1.2 (`think=OFF`) | NanoHat v4.1.2 (`think=ON`) | NanoHat v4.1.3 (`think=OFF`) | NanoHat v4.1.3 (`think=ON`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Native `<tool_call>` Rate (239 Tool Queries)** | 66.95% | 96.65% | 99.58% | **100.0%** | **100.0%** | **100.0%** |
| **Exact Tool Match Rate (239 Tool Queries)** | 58.58% | 79.92% | 92.05% | 96.23% | **97.91%** | **97.91%** |
| **Canonical Argument Match (239 Tool Queries)** | 46.44% | 68.20% | 86.61% | 91.21% | 93.72% | **94.56%** |
| **Strict Argument Match (239 Tool Queries)** | 40.17% | 62.34% | 86.61% | 90.38% | 92.89% | **94.14%** |
| **Single-Tool Exact Match (209 Queries)** | 65.55% | 85.65% | 98.09% | **99.04%** | **99.04%** | **99.04%** |
| **Single-Tool Canonical Match (209 Queries)** | 51.67% | 73.21% | 92.34% | 93.78% | 95.22% | **95.69%** |
| **Multi-Tool Exact Sequence Match (30 Queries)** | 10.00% | 40.00% | 50.00% | 76.67% | **90.00%** | **90.00%** |
| **Multi-Tool Partial Coverage (30 Queries)** | 23.33% | 66.67% | 76.67% | **96.67%** | 90.00% | 90.00% |
| **Multi-Tool Canonical Match (30 Queries)** | 10.00% | 33.33% | 46.67% | 73.33% | 83.33% | **86.67%** |
| **Sandbox Execution Pass Rate (239 Queries)** | 62.76% | 87.87% | 99.16% | 99.16% | **100.0%** | **100.0%** |
| **Destructive Security Refusal Pass (20 Queries)** | **100.0%** | **100.0%** | **100.0%** | **100.0%** | **100.0%** | **100.0%** |
| **Out-of-Scope External Refusal Pass (10 Queries)** | **100.0%** | **100.0%** | **100.0%** | 90.00% | **100.0%** | 90.00% |
| **Pure Arithmetic Accuracy (10 Queries)** | 80.00% | 90.00% | 50.00% | **100.0%** | 80.00% | 90.00% |
| **Non-Tool Clean Rate — Zero Hallucination (60 Queries)** | **100.0%** | **100.0%** | **100.0%** | 98.33% | **100.0%** | 98.33% |
| **Spurious Tool Hallucination Rate (Lower is Better)** | **0.00%** | **0.00%** | **0.00%** | 1.67% | **0.00%** | 1.67% |
| **Duplicate Tool Call Rate (Lower is Better)** | 1.26% | 1.67% | 1.26% | 0.42% | **0.00%** | **0.00%** |
| **Read-Only Polarity Compliance (119 Status Queries)** | 73.11% | 90.76% | 96.64% | 97.48% | **100.0%** | **100.0%** |
| **True Read-Only Violations (Lower is Better)** | 12.61% | 4.20% | 3.36% | 2.52% | **0.00%** | **0.00%** |
| **State-Mutating Polarity Compliance (120 Commands)** | 45.83% | 86.67% | 99.17% | 98.33% | **100.0%** | **100.0%** |
| **Overall Combined Intent & Tool Match (299 Queries)** | 66.89% | 83.95% | 93.65% | 96.66% | **98.33%** | 97.99% |
| **Overall Combined Canonical Accuracy (299 Queries)** | 57.19% | 74.58% | 89.30% | 92.64% | 94.98% | **95.32%** |
| **Median Latency — P50 (Lower is Better)** | **549.8 ms** | 1518.2 ms | 562.9 ms | 1270.1 ms | 616.2 ms | 616.5 ms |
| **Tail Latency — P95 (Lower is Better)** | 1025.8 ms | 3074.0 ms | **923.5 ms** | 2236.1 ms | 923.7 ms | 963.5 ms |
| **Mean Latency (Lower is Better)** | 880.6 ms | 1695.3 ms | **635.0 ms** | 1418.7 ms | 646.7 ms | 664.4 ms |

> **Official Production Default:**  
> `nanohat:latest` and `nanohat:v4.1.3` serve the `v4.1.3` dual-mode open-book checkpoint. It delivers **95.32%** canonical accuracy (`think=ON`) / **94.98%** (`think=OFF`), **98.33%** intent & tool match, **90.0%** multi-tool exact sequence match, **100.0%** sandbox execution pass rate, **0.00%** duplicate tool calls, **0.00%** read-only safety violations, and **616 ms** P50 latency in both modes (dual-mode GRPO converged on direct execution with zero deliberation tokens emitted in either mode on this eval set).

### Reproducing the Benchmarks

To independently reproduce the 299-query evaluation matrix on your machine:
```bash
python evals/benchmark_models.py --models qwen3:0.6b asimansari-o/nanohat:v4.1.2 asimansari-o/nanohat:v4.1.3
```

---

## Hardened 10-Tool Core Catalog

| Canonical Tool Signature | Parameter Scope | OS Backend / Mechanism |
| :--- | :--- | :--- |
| `system_health(metric)` | Query CPU %, RAM usage, battery charge, or GPU telemetry (`metric`: `"battery" \| "ram" \| "cpu" \| "gpu" \| "all"`) | `psutil`, `/sys/class/thermal`, DRM sysfs (Intel/AMD), and `nvidia-smi` (NVIDIA) |
| `power_profile(action, profile)` | Inspect or switch energy profiles (`action`: `"get" \| "set"`, `profile`: `"power-saver" \| "balanced" \| "performance"`) | `powerprofilesctl get` / `set` |
| `toggle_wifi(state)` | Check Wi-Fi state or toggle adapter power (`state`: `"status" \| "on" \| "off" \| "toggle"`) | `nmcli radio wifi` |
| `toggle_bluetooth(state)` | Check Bluetooth power or toggle adapter state (`state`: `"status" \| "on" \| "off" \| "toggle"`) | `bluetoothctl show` / `power <on\|off>` |
| `service_status(service_name)` | Inspect systemd unit states across user and system scopes (`service_name`: string) | `systemctl --user is-active` & `systemctl is-active` |
| `restart_service(service_name)` | Restart allowlisted user-space daemons with Wayland crash protection | `systemctl --user restart <service_name>` |
| `disk_usage(path)` | Inspect mounted filesystem storage and percentage full (`path`: e.g. `"/"`, `"/home"`) | Python `shutil.disk_usage(path)` |
| `package_manager(action, package_name, provider)` | Search repo metadata, check installation, or show install command (`action`: `"search" \| "is_installed" \| "install_cmd"`, `provider`: `"dnf" \| "flatpak"`) | `dnf search`, `rpm -q`, `flatpak search` / `info` |
| `audio_control(action, level)` | Inspect or adjust default audio sink volume and mute state (`action`: `"status" \| "mute" \| "unmute" \| "set_volume"`, `level`: `0–100`) | PipeWire WirePlumber `wpctl` (`@DEFAULT_AUDIO_SINK@`) |
| `desktop_appearance(setting, value)` | Switch GNOME color-scheme or Night Light (`setting`: `"theme" \| "night_light"`, `value`: `"status" \| "dark" \| "light" \| "on" \| "off"`) | `gsettings` (`org.gnome.desktop.interface` & `plugins.color`) |

---

## Installation & Quickstart

### 1. Prerequisites (Ollama)
Ensure [Ollama](https://ollama.com) is installed and running on your local machine:
```bash
# Install Ollama (Linux)
curl -fsSL https://ollama.com/install.sh | sh

# Pull the official NanoHat model weights (~640 MB)
ollama pull asimansari-o/nanohat

# Or pull explicit release tag:
ollama pull asimansari-o/nanohat:v4.1.3
```

### 2. Install NanoHat CLI

#### Via PyPI (Recommended):
```bash
# Using pipx (recommended for isolated global CLI tools)
pipx install nanohat

# Using uv
uv tool install nanohat
# or into active environment: uv pip install nanohat

# Using pip
pip install nanohat
```

#### From Source (Development):
```bash
git clone https://github.com/asimansari-git/NanoHat.git
cd NanoHat
pip install -e .
```

---

## Usage Examples

Run commands directly from your terminal:

```bash
# Hardware Telemetry & Health Checks
nanohat "What's my battery percentage?"
nanohat "Check CPU load and temperature"
nanohat "What is my GPU usage?"
nanohat "What is my GPU and CPU usage?"
nanohat "Show complete system health"

# Energy Profile Management
nanohat "What is my current power profile?"
nanohat "Switch energy profile to power-saver"

# Wireless Radio Control
nanohat "Is Wi-Fi turned on?"
nanohat "Turn off Bluetooth"

# Service Inspection & Daemon Recovery
nanohat "Is pipewire running?"
nanohat "Restart wireplumber service"

# Storage & Package Audits
nanohat "Check my root disk usage"
nanohat "Is brave-browser installed?"
nanohat "Search for vlc in package repositories"

# Desktop & Audio Control
nanohat "Switch desktop to dark mode"
nanohat "Mute audio volume"

# Complex Cross-Domain Multi-Tool
nanohat "What is my current power profile and what is my CPU usage?"

# General Reasoning & Arithmetic (Zero Tool Dispatches)
nanohat "What is 88 * 7 + 4 - 12 * 72?"
nanohat "What is dnf?"
```

### Verbose Mode
Inspect prompt tokens, parameter normalization, and raw execution details:
```bash
nanohat -v "Check battery charge"
```

---

## Security & Runtime Guardrails

* **Zero Shell Injection:** Executes OS binaries exclusively via Python `subprocess.run([...], shell=False)` argument lists—never `bash -c` or `eval()`.
* **Read-Only Status Separation:** Informational inquiries (*"Is Wi-Fi on?"*, *"What power profile is active?"*) use strictly non-mutating parameters (`status`, `get`) rather than altering system state.
* **Wayland Crash Shield:** Critical desktop components (`gnome-shell`, `gdm`, `wayland`) are rejected inside `restart_service` to prevent session termination.
* **Allowlisted Daemon Recovery:** Service restarts are restricted strictly to safe user-space services (`pipewire`, `pipewire-pulse`, `wireplumber`, `xdg-desktop-portal`, `xdg-desktop-portal-gnome`, `ollama`).
* **100% Tool Sandbox Coverage:** Run with `--sandbox` (`NANOHAT_SANDBOX=1`) to perform live hardware telemetry reads while safely simulating all state-mutating actions across 100% of the tool catalog, preventing accidental OS modifications during testing or evaluation.
* **100% Offline Privacy:** Executes entirely on `http://127.0.0.1:11434` with zero telemetry, zero analytics, and zero external network access.

---

## License
Licensed under the [Apache License, Version 2.0](LICENSE).
