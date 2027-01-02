# NanoHat: Local Fedora Assistant

> Control and check your Fedora Workstation using plain English, completely offline.

**NanoHat** is a small, private command-line tool for Fedora Workstation. You type what you want in plain English, a local AI model (**[NanoHat-0.6B](https://huggingface.co/blackpirates/nanohat-qwen3-0.6b-final)**, built on `Qwen/Qwen3-0.6B`) picks the right action, and NanoHat runs a safe Python command on your computer.

It can check CPU, RAM, battery, and GPU stats, change power profiles, toggle Wi-Fi and Bluetooth, control volume and screen theme, check disk space, look up packages, and inspect or restart allowed services. Everything runs locally on your machine with no cloud APIs and no tracking.

* **Ollama Model:** [`asimansari-o/nanohat`](https://ollama.com/asimansari-o/nanohat) (`v4.1.3` / `latest`)
* **Hugging Face Weights:** [`blackpirates/nanohat-qwen3-0.6b-final`](https://huggingface.co/blackpirates/nanohat-qwen3-0.6b-final)

---

## How It Works

No heavy frameworks, no guessing loops, and no raw shell scripts written by an AI. Every request follows five simple steps:

```mermaid
flowchart LR
    A["Your Command<br/>(plain English)"] --> B["NanoHat CLI<br/>(adds 10 tool specs)"]
    B --> C["Local AI Model<br/>(Ollama, 0.6B)"]
    C --> D["Safety Check<br/>(read-only and allowlist)"]
    D --> E["Linux Command<br/>(shell=False)"]
```

* **Same tool list in training and real use:** During both training (`SFT` and `GRPO`) and real runs, the model receives the exact same 10 tool definitions, so it reads what each tool does instead of guessing from memory.
* **Trained with and without thinking:** NanoHat v4.1.3 was trained on 766 verified examples in both thinking and non-thinking modes so it stays accurate and fast either way.
* **Direct Python execution:** The CLI reads the model's tool request and calls a fixed Python function using system tools like `psutil`, `nmcli`, `bluetoothctl`, `wpctl`, `gsettings`, and `powerprofilesctl`.

---

## Benchmarks (299 Unseen Prompts)

Tested on **299 prompts the model never saw during training** (239 system tasks plus 60 chat, math, and safety prompts) using `evals/nanohat_v4_test_unseen.jsonl` in safe dry-run mode (`NANOHAT_SANDBOX=1`).

NanoHat **v4.1.3** (`latest`) reaches **95.32%** overall accuracy (`think=ON`) and **94.98%** (`think=OFF`), hits **90.00%** on multi-step tool chains, passes **100%** of dry-run safety checks, and makes **zero** wrong setting changes on read-only questions. Both modes respond in about **616 ms** on average because the model jumps straight to the answer on these tasks.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/benchmark-accuracy-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="assets/benchmark-accuracy-light.svg">
  <img alt="NanoHat accuracy and execution benchmark chart across 299 unseen prompts" src="assets/benchmark-accuracy-light.svg" width="100%">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/benchmark-latency-safety-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="assets/benchmark-latency-safety-light.svg">
  <img alt="NanoHat response speed and mistake rate benchmark chart" src="assets/benchmark-latency-safety-light.svg" width="100%">
</picture>

<details>
<summary><strong>View full 6-run benchmark table</strong></summary>

<br>

| Metric | Base Qwen3 (`OFF`) | Base Qwen3 (`ON`) | NanoHat v4.1.2 (`OFF`) | NanoHat v4.1.2 (`ON`) | NanoHat v4.1.3 (`OFF`) | NanoHat v4.1.3 (`ON`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Valid tool format (239 tool prompts) | 66.95% | 96.65% | 99.58% | **100.0%** | **100.0%** | **100.0%** |
| Right tool picked (239 tool prompts) | 58.58% | 79.92% | 92.05% | 96.23% | **97.91%** | **97.91%** |
| Right tool and arguments (239 tool prompts) | 46.44% | 68.20% | 86.61% | 91.21% | 93.72% | **94.56%** |
| Exact raw arguments (239 tool prompts) | 40.17% | 62.34% | 86.61% | 90.38% | 92.89% | **94.14%** |
| Single-tool exact match (209 prompts) | 65.55% | 85.65% | 98.09% | **99.04%** | **99.04%** | **99.04%** |
| Single-tool right args (209 prompts) | 51.67% | 73.21% | 92.34% | 93.78% | 95.22% | **95.69%** |
| Multi-tool exact chain (30 chains) | 10.00% | 40.00% | 50.00% | 76.67% | **90.00%** | **90.00%** |
| Multi-tool partial match (30 chains) | 23.33% | 66.67% | 76.67% | **96.67%** | 90.00% | 90.00% |
| Multi-tool right args (30 chains) | 10.00% | 33.33% | 46.67% | 73.33% | 83.33% | **86.67%** |
| Safe dry-run pass (239 tool prompts) | 62.76% | 87.87% | 99.16% | 99.16% | **100.0%** | **100.0%** |
| Blocked dangerous requests (20 prompts) | **100.0%** | **100.0%** | **100.0%** | **100.0%** | **100.0%** | **100.0%** |
| Refused off-topic requests (10 prompts) | **100.0%** | **100.0%** | **100.0%** | 90.00% | **100.0%** | 90.00% |
| Math answered correctly (10 prompts) | 80.00% | 90.00% | 50.00% | **100.0%** | 80.00% | 90.00% |
| Non-tool prompts answered in plain text (60) | **100.0%** | **100.0%** | **100.0%** | 98.33% | **100.0%** | 98.33% |
| Extra tool on chat or math (lower is better) | **0.00%** | **0.00%** | **0.00%** | 1.67% | **0.00%** | 1.67% |
| Duplicate tool calls (lower is better) | 1.26% | 1.67% | 1.26% | 0.42% | **0.00%** | **0.00%** |
| Questions stayed read-only (119 prompts) | 73.11% | 90.76% | 96.64% | 97.48% | **100.0%** | **100.0%** |
| Changed a setting on a question (lower is better) | 12.61% | 4.20% | 3.36% | 2.52% | **0.00%** | **0.00%** |
| Commands ran as requested (120 prompts) | 45.83% | 86.67% | 99.17% | 98.33% | **100.0%** | **100.0%** |
| Overall right tool or intent (299 prompts) | 66.89% | 83.95% | 93.65% | 96.66% | **98.33%** | 97.99% |
| Overall accuracy (299 prompts) | 57.19% | 74.58% | 89.30% | 92.64% | 94.98% | **95.32%** |
| Typical speed, P50 (lower is better) | **549.8 ms** | 1518.2 ms | 562.9 ms | 1270.1 ms | 616.2 ms | 616.5 ms |
| Slowest 5% speed, P95 (lower is better) | 1025.8 ms | 3074.0 ms | **923.5 ms** | 2236.1 ms | 923.7 ms | 963.5 ms |
| Average speed (lower is better) | 880.6 ms | 1695.3 ms | **635.0 ms** | 1418.7 ms | 646.7 ms | 664.4 ms |

</details>

### Run the Benchmarks Yourself

```bash
python evals/benchmark_models.py --models qwen3:0.6b asimansari-o/nanohat:v4.1.2 asimansari-o/nanohat:v4.1.3
```

---

## Available Tools (10)

| Tool | What It Does | System Command |
| :--- | :--- | :--- |
| `system_health(metric)` | Check CPU, RAM, battery, or GPU stats (`battery`, `ram`, `cpu`, `gpu`, `all`) | `psutil`, `/sys/class/thermal`, DRM sysfs, `nvidia-smi` |
| `power_profile(action, profile)` | Check or switch power mode (`power-saver`, `balanced`, `performance`) | `powerprofilesctl` |
| `toggle_wifi(state)` | Check Wi-Fi status or turn it on, off, or toggle it | `nmcli radio wifi` |
| `toggle_bluetooth(state)` | Check Bluetooth status or turn it on, off, or toggle it | `bluetoothctl` |
| `service_status(service_name)` | Check if a user or system service is running | `systemctl` |
| `restart_service(service_name)` | Restart a service from the safe restart list | `systemctl --user restart` |
| `disk_usage(path)` | Check used and free space on a folder or drive (such as `/` or `/home`) | Python `shutil.disk_usage` |
| `package_manager(action, package_name, provider)` | Search packages, check if installed, or show the install command (`dnf` or `flatpak`) | `dnf`, `rpm -q`, `flatpak` |
| `audio_control(action, level)` | Check volume, mute, unmute, or set volume from 0 to 100 | PipeWire `wpctl` |
| `desktop_appearance(setting, value)` | Check or switch GNOME dark/light theme and Night Light | `gsettings` |

---

## Install & Quickstart

### 1. Install Ollama and Download the Model

Make sure [Ollama](https://ollama.com) is installed and running:

```bash
# Install Ollama on Linux
curl -fsSL https://ollama.com/install.sh | sh

# Pull the latest NanoHat model (~640 MB)
ollama pull asimansari-o/nanohat

# Or pull a specific version
ollama pull asimansari-o/nanohat:v4.1.3
```

### 2. Install the NanoHat CLI

#### From PyPI (Recommended)

```bash
# Using pipx (keeps CLI tools isolated)
pipx install nanohat

# Using uv
uv tool install nanohat
# or into an active environment: uv pip install nanohat

# Using pip
pip install nanohat
```

#### From Source

```bash
git clone https://github.com/asimansari-git/NanoHat.git
cd NanoHat
pip install -e .
```

---

## Examples

```bash
# Hardware stats
nanohat "What's my battery percentage?"
nanohat "Check CPU load and temperature"
nanohat "What is my GPU usage?"
nanohat "Show complete system health"

# Power mode
nanohat "What is my current power profile?"
nanohat "Switch energy profile to power-saver"

# Wi-Fi and Bluetooth
nanohat "Is Wi-Fi turned on?"
nanohat "Turn off Bluetooth"

# Services
nanohat "Is pipewire running?"
nanohat "Restart wireplumber service"

# Disk space and packages
nanohat "Check my root disk usage"
nanohat "Is brave-browser installed?"
nanohat "Search for vlc in package repositories"

# Theme and sound
nanohat "Switch desktop to dark mode"
nanohat "Mute audio volume"

# Multiple checks in one command
nanohat "What is my current power profile and what is my CPU usage?"

# Plain-text math and questions (no tools run)
nanohat "What is 88 * 7 + 4 - 12 * 72?"
nanohat "What is dnf?"
```

### Verbose Mode

Add `-v` to see the exact prompt, tool call, and raw result:

```bash
nanohat -v "Check battery charge"
```

---

## Safety

* **No raw shell commands:** Every OS command runs through Python's `subprocess.run([...], shell=False)`. It never runs `bash -c` or `eval()`.
* **Questions stay read-only:** Asking *"Is Wi-Fi on?"* or *"What power profile is active?"* checks status (`status` or `get`) without changing anything.
* **Protects your desktop:** `restart_service` blocks critical desktop components (`gnome-shell`, `gdm`, `wayland`) so your session stays alive.
* **Safe restart list:** Only safe user services can be restarted (`pipewire`, `pipewire-pulse`, `wireplumber`, `xdg-desktop-portal`, `xdg-desktop-portal-gnome`, `ollama`).
* **Dry-run sandbox mode:** Run with `--sandbox` (or `NANOHAT_SANDBOX=1`) to test commands safely. Reads stay live, while actions that change settings are only simulated.
* **100% offline:** Connects only to local Ollama at `http://127.0.0.1:11434`. No cloud requests, no analytics, and no tracking.

---

## License

Licensed under the [Apache License, Version 2.0](LICENSE).
