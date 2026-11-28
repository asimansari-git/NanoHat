import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import psutil

VALID_POWER_PROFILES = {"power-saver", "balanced", "performance"}

SAFE_RESTART_SERVICES = {
    "pipewire", "pipewire.service", "pipewire-pulse", "pipewire-pulse.service",
    "wireplumber", "wireplumber.service", "xdg-desktop-portal", "xdg-desktop-portal.service",
    "xdg-desktop-portal-gnome", "xdg-desktop-portal-gnome.service", "ollama", "ollama.service",
}

BLOCKED_WAYLAND_SERVICES = {
    "gnome-shell", "gnome-shell.service", "org.gnome.shell",
    "org.gnome.shell@wayland", "gdm", "gdm.service", "wayland",
}

SAFE_PKG_PATTERN = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._+-]*$")
SAFE_SEARCH_PATTERN = re.compile(r"^[a-zA-Z0-9._+\-\s]+$")


def _clean_env() -> Dict[str, str]:
    env = os.environ.copy()
    env["LC_ALL"] = "C"
    return env


def _is_sandbox() -> bool:
    return os.environ.get("NANOHAT_SANDBOX", "0").strip() in {"1", "true", "yes"}


def _require_bin(name: str, label: Optional[str] = None) -> Tuple[Optional[str], Optional[str]]:
    binary = shutil.which(name)
    if not binary and not _is_sandbox():
        display = label or name
        return None, f"Error: {display} not found on this system."
    return binary, None


def _run_cmd(
    cmd: List[str],
    check: bool = True,
    timeout: Optional[int] = None,
) -> subprocess.CompletedProcess:
    return subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        check=check,
        timeout=timeout,
        env=_clean_env(),
    )


def _get_cpu_str() -> str:
    if _is_sandbox():
        return "CPU: 14% (42.0°C)"
    cpu = psutil.cpu_percent(interval=0.1)
    temps = psutil.sensors_temperatures() if hasattr(psutil, "sensors_temperatures") else {}
    for sensor_name in ("coretemp", "k10temp", "acpitz", "cpu_thermal"):
        if sensor_name in temps and temps[sensor_name]:
            current_temp = temps[sensor_name][0].current
            return f"CPU: {cpu}% ({current_temp:.1f}°C)"
    return f"CPU: {cpu}%"


def _get_gpu_str() -> str:
    if _is_sandbox():
        return "GPU 0 (Intel Integrated): Active | GPU 1 (NVIDIA GeForce): 14% (46°C), VRAM: 1.45GB / 8.00GB (18.1%)"

    gpus = []
    drm_path = Path("/sys/class/drm")
    if drm_path.exists():
        for card in sorted(drm_path.glob("card[0-9]")):
            vendor_path = card / "device" / "vendor"
            if vendor_path.exists():
                try:
                    vendor_id = vendor_path.read_text().strip().lower()
                    if "0x8086" in vendor_id:
                        gpus.append("GPU 0 (Intel Integrated): Active")
                    elif "0x1002" in vendor_id:
                        gpus.append("GPU 0 (AMD Radeon iGPU): Active")
                except Exception:
                    pass

    nvsmi = shutil.which("nvidia-smi")
    if nvsmi:
        try:
            res = _run_cmd(
                [
                    nvsmi,
                    "--query-gpu=name,utilization.gpu,temperature.gpu,memory.used,memory.total",
                    "--format=csv,noheader,nounits",
                ],
                check=False,
                timeout=5,
            )
            if res.returncode == 0 and res.stdout.strip():
                for idx, line in enumerate(res.stdout.strip().splitlines(), 1):
                    parts = [p.strip() for p in line.split(",")]
                    if len(parts) >= 5:
                        name, util, temp, used, total = parts[:5]
                        try:
                            used_gb = round(float(used) / 1024.0, 2)
                            tot_gb = round(float(total) / 1024.0, 2)
                            pct = round((float(used) / float(total)) * 100.0, 1) if float(total) > 0 else 0
                            gpus.append(f"GPU {idx} ({name}): {util}% ({temp}°C), VRAM: {used_gb}GB / {tot_gb}GB ({pct}%)")
                        except Exception:
                            gpus.append(f"GPU {idx} ({name}): {util}% ({temp}°C), VRAM: {used}MB / {total}MB")
        except Exception:
            pass

    return " | ".join(gpus) if gpus else "GPU: No dedicated or discrete GPU detected"


def _get_ram_str() -> str:
    if _is_sandbox():
        return "RAM: 3.20GB / 15.80GB (20.2%)"
    mem = psutil.virtual_memory()
    return f"RAM: {round(mem.used / (1024 ** 3), 2)}GB / {round(mem.total / (1024 ** 3), 2)}GB ({mem.percent}%)"


def _get_battery_str() -> str:
    if _is_sandbox():
        return "Battery: 85% (discharging)"
    batt = psutil.sensors_battery()
    if not batt:
        return "Battery: No battery detected"
    state = "charging" if batt.power_plugged else "discharging"
    return f"Battery: {int(round(batt.percent))}% ({state})"


def system_health(metric: str = "all") -> str:
    """Inspect local CPU, GPU, RAM, or battery telemetry.

    Args:
        metric: Telemetry target (`battery`, `ram`, `cpu`, `gpu`, or `all`).

    Returns:
        Formatted telemetry summary, or simulated metrics when `NANOHAT_SANDBOX=1`.
    """
    try:
        metric_norm = (metric or "all").strip().lower()
        if "batt" in metric_norm:
            return _get_battery_str()
        if "gpu" in metric_norm:
            return _get_gpu_str()
        if "cpu" in metric_norm:
            return _get_cpu_str()
        if "ram" in metric_norm or "mem" in metric_norm:
            return _get_ram_str()
        return f"{_get_cpu_str()} | {_get_gpu_str()} | {_get_ram_str()} | {_get_battery_str()}"
    except Exception as e:
        return f"Error querying system health: {e}"


def power_profile(action: str = "get", profile: Optional[str] = None) -> str:
    """Inspect or switch the system energy profile via `powerprofilesctl`.

    Args:
        action: `get` (or `status`) to read, `set` to apply a profile.
        profile: Target profile (`power-saver`, `balanced`, or `performance`) when `action='set'`.

    Returns:
        Active or updated power profile status message.
    """
    binary, err = _require_bin("powerprofilesctl")
    if err:
        return err

    action_norm = (action or "get").strip().lower()
    if action_norm in {"get", "status"} or (action_norm == "set" and not profile):
        if _is_sandbox():
            return "Current power profile: balanced"
        try:
            res = _run_cmd([binary, "get"])
            return f"Current power profile: {res.stdout.strip()}"
        except subprocess.CalledProcessError as e:
            return f"Error getting power profile: {e.stderr.strip() or str(e)}"

    if action_norm == "set":
        if not profile or profile.strip().lower() not in VALID_POWER_PROFILES:
            return f"Error: Invalid profile '{profile}'. Choose from: {', '.join(sorted(VALID_POWER_PROFILES))}"
        target = profile.strip().lower()
        if not _is_sandbox():
            try:
                _run_cmd([binary, "set", target])
            except subprocess.CalledProcessError as e:
                return f"Error setting power profile: {e.stderr.strip() or str(e)}"
        return f"Power profile set to: {target}"

    return f"Error: Unsupported action '{action}'. Use 'get' or 'set'."


def toggle_wifi(state: Optional[str] = None, action: Optional[str] = None) -> str:
    """Inspect or change Wi-Fi radio state via `nmcli`.

    Args:
        state: Desired state (`status`, `on`, `off`, or `toggle`).
        action: Optional alias for `state`.

    Returns:
        Resulting Wi-Fi radio status message.
    """
    nmcli_bin, err = _require_bin("nmcli", "nmcli binary")
    if err:
        return err

    target = (state or action or "status").strip().lower()
    try:
        if target in {"status", "check", "get"}:
            if _is_sandbox():
                return "Wi-Fi radio is enabled."
            res = _run_cmd([nmcli_bin, "radio", "wifi"], check=False)
            enabled = res.stdout.strip() == "enabled"
            return "Wi-Fi radio is enabled." if enabled else "Wi-Fi radio is disabled."
        if target in {"on", "enable", "enabled"}:
            if not _is_sandbox():
                _run_cmd([nmcli_bin, "radio", "wifi", "on"])
            return "Wi-Fi radio turned on."
        if target in {"off", "disable", "disabled"}:
            if not _is_sandbox():
                _run_cmd([nmcli_bin, "radio", "wifi", "off"])
            return "Wi-Fi radio turned off."
        if target in {"toggle", "flip"}:
            if _is_sandbox():
                return "Wi-Fi toggled from enabled to off."
            current = _run_cmd([nmcli_bin, "radio", "wifi"], check=False).stdout.strip()
            new_state = "off" if current == "enabled" else "on"
            _run_cmd([nmcli_bin, "radio", "wifi", new_state])
            return f"Wi-Fi toggled from {current} to {new_state}."
        return f"Error: Unsupported Wi-Fi action '{target}'."
    except subprocess.CalledProcessError as e:
        return f"Error managing Wi-Fi radio: {e.stderr.strip() or str(e)}"


def toggle_bluetooth(state: Optional[str] = None, action: Optional[str] = None) -> str:
    """Inspect or change Bluetooth adapter power via `bluetoothctl`.

    Args:
        state: Desired state (`status`, `on`, `off`, or `toggle`).
        action: Optional alias for `state`.

    Returns:
        Resulting Bluetooth adapter status message.
    """
    bt_bin, err = _require_bin("bluetoothctl", "bluetoothctl binary")
    if err:
        return err

    def _is_powered() -> bool:
        if _is_sandbox():
            return True
        res = _run_cmd([bt_bin, "show"], check=False)
        return "Powered: yes" in res.stdout

    target = (state or action or "status").strip().lower()
    try:
        if target in {"status", "check", "get"}:
            return "Bluetooth is powered on." if _is_powered() else "Bluetooth is powered off."
        if target in {"on", "enable", "enabled"}:
            if not _is_sandbox():
                _run_cmd([bt_bin, "power", "on"])
            return "Bluetooth powered on."
        if target in {"off", "disable", "disabled"}:
            if not _is_sandbox():
                _run_cmd([bt_bin, "power", "off"])
            return "Bluetooth powered off."
        if target in {"toggle", "flip"}:
            if _is_sandbox():
                return "Bluetooth toggled from powered on to off."
            new_state = "off" if _is_powered() else "on"
            _run_cmd([bt_bin, "power", new_state])
            return f"Bluetooth power toggled to {new_state}."
        return f"Error: Unsupported Bluetooth action '{target}'."
    except subprocess.CalledProcessError as e:
        return f"Error managing Bluetooth adapter: {e.stderr.strip() or str(e)}"


def service_status(
    service_name: Optional[str] = None,
    name: Optional[str] = None,
    service: Optional[str] = None,
    unit: Optional[str] = None,
) -> str:
    """Check whether a systemd user or system service is active.

    Args:
        service_name: Systemd unit name (with or without `.service`).
        name: Optional alias for `service_name`.
        service: Optional alias for `service_name`.
        unit: Optional alias for `service_name`.

    Returns:
        Reported systemd unit status string.
    """
    raw_svc = service_name or name or service or unit or ""
    svc = str(raw_svc).strip()
    if not svc:
        return "Error: Please specify the service name to inspect."
    clean = os.path.basename(svc)
    if clean.startswith("-"):
        return f"Error: Invalid service name '{svc}'."
    target_unit = clean if "." in clean else f"{clean}.service"
    if _is_sandbox():
        return f"Systemd service '{target_unit}' status: active"

    sys_bin, err = _require_bin("systemctl", "systemctl binary")
    if err:
        return err

    status = _run_cmd([sys_bin, "--user", "is-active", "--", target_unit], check=False).stdout.strip()
    if status == "active":
        return f"Systemd user service '{target_unit}' status: active"

    sys_status = _run_cmd([sys_bin, "is-active", "--", target_unit], check=False).stdout.strip()
    if sys_status == "active":
        return f"Systemd system service '{target_unit}' status: active"

    if not clean.endswith("d"):
        d_unit = f"{clean}d.service"
        if _run_cmd([sys_bin, "is-active", "--", d_unit], check=False).stdout.strip() == "active":
            return f"Systemd system service '{d_unit}' status: active"

    return f"Systemd service '{target_unit}' status: {status or sys_status or 'inactive'}"


def restart_service(
    service_name: Optional[str] = None,
    name: Optional[str] = None,
    service: Optional[str] = None,
    unit: Optional[str] = None,
) -> str:
    """Restart an allowlisted systemd user service with Wayland session protection.

    Args:
        service_name: Name of an allowlisted user service (e.g. `pipewire`, `wireplumber`).
        name: Optional alias for `service_name`.
        service: Optional alias for `service_name`.
        unit: Optional alias for `service_name`.

    Returns:
        Restart confirmation or `ERROR[security_blocked]` if disallowed.
    """
    svc = (service_name or name or service or unit or "").strip().lower()
    if not svc:
        return "Error: Please specify the service name to restart."
    if "/" in svc or "\\" in svc or ".." in svc:
        return f"ERROR[security_blocked]: Path traversal in service name '{svc}' is blocked."
    if svc in BLOCKED_WAYLAND_SERVICES:
        return f"ERROR[security_blocked]: Restarting '{svc}' is blocked to protect the Wayland session."
    if svc not in SAFE_RESTART_SERVICES:
        allowed = ", ".join(sorted(set(s.replace(".service", "") for s in SAFE_RESTART_SERVICES)))
        return f"ERROR[security_blocked]: Service '{svc}' is not allowlisted. Safe services: {allowed}"

    clean_unit = svc if "." in svc else f"{svc}.service"
    if _is_sandbox():
        return f"Service '{clean_unit}' restarted successfully."

    sys_bin, err = _require_bin("systemctl", "systemctl binary")
    if err:
        return err

    try:
        _run_cmd([sys_bin, "--user", "restart", clean_unit])
        return f"Service '{clean_unit}' restarted successfully."
    except subprocess.CalledProcessError as e:
        return f"Error restarting service '{clean_unit}': {e.stderr.strip() or str(e)}"


def audio_control(action: str = "status", level: Optional[int] = None) -> str:
    """Inspect or adjust default PipeWire audio sink volume and mute state via `wpctl`.

    Args:
        action: One of `status`, `mute`, `unmute`, or `set_volume`.
        level: Volume percentage clamped to `0..100` when `action='set_volume'`.

    Returns:
        Audio sink status or confirmation message.
    """
    wpctl, err = _require_bin("wpctl", "wpctl (WirePlumber)")
    if err:
        return err

    act = (action or "status").strip().lower()
    try:
        if act == "status":
            if _is_sandbox():
                return "Audio sink status: Volume: 0.50"
            res = _run_cmd([wpctl, "get-volume", "@DEFAULT_AUDIO_SINK@"])
            return f"Audio sink status: {res.stdout.strip()}"
        if act == "mute":
            if not _is_sandbox():
                _run_cmd([wpctl, "set-mute", "@DEFAULT_AUDIO_SINK@", "1"])
            return "Audio output muted."
        if act == "unmute":
            if not _is_sandbox():
                _run_cmd([wpctl, "set-mute", "@DEFAULT_AUDIO_SINK@", "0"])
            return "Audio output unmuted."
        if act == "set_volume":
            if level is None:
                return "Error: 'level' (0-100) is required for set_volume."
            try:
                parsed_level = int(level)
            except (TypeError, ValueError):
                return f"Error: Invalid volume level '{level}'. Expected an integer from 0 to 100."
            clamped = max(0, min(100, parsed_level))
            if not _is_sandbox():
                _run_cmd([wpctl, "set-volume", "@DEFAULT_AUDIO_SINK@", f"{clamped}%"])
            return f"Audio volume set to {clamped}%."
        return f"Error: Unsupported audio action '{act}'."
    except subprocess.CalledProcessError as e:
        return f"Error controlling audio: {e.stderr.strip() or str(e)}"


def desktop_appearance(setting: str = "theme", value: str = "status") -> str:
    """Inspect or update GNOME desktop color scheme or Night Light via `gsettings`.

    Args:
        setting: Target setting (`theme` or `night_light`).
        value: `status` to inspect, `dark`/`light` for theme, or `on`/`off` for Night Light.

    Returns:
        Current or updated GNOME setting message.
    """
    gsettings, err = _require_bin("gsettings")
    if err:
        return err

    if (setting is not None and not isinstance(setting, str)) or (value is not None and not isinstance(value, str)):
        return f"Error: Unsupported setting '{setting}' or value '{value}'."
    target_setting = (setting or "theme").strip().lower()
    val = (value or "status").strip().lower()

    try:
        if target_setting == "theme":
            schema, key = "org.gnome.desktop.interface", "color-scheme"
            if val == "status":
                if _is_sandbox():
                    return "GNOME color-scheme: 'default'"
                res = _run_cmd([gsettings, "get", schema, key])
                return f"GNOME color-scheme: {res.stdout.strip()}"
            if val == "dark":
                if not _is_sandbox():
                    _run_cmd([gsettings, "set", schema, key, "'prefer-dark'"])
                return "GNOME appearance set to Dark mode."
            if val == "light":
                if not _is_sandbox():
                    _run_cmd([gsettings, "set", schema, key, "'default'"])
                return "GNOME appearance set to Light mode."
        elif target_setting == "night_light":
            schema, key = "org.gnome.settings-daemon.plugins.color", "night-light-enabled"
            if val == "status":
                if _is_sandbox():
                    return "GNOME Night Light enabled: false"
                res = _run_cmd([gsettings, "get", schema, key])
                return f"GNOME Night Light enabled: {res.stdout.strip()}"
            if val in {"on", "true"}:
                if not _is_sandbox():
                    _run_cmd([gsettings, "set", schema, key, "true"])
                return "GNOME Night Light turned on."
            if val in {"off", "false"}:
                if not _is_sandbox():
                    _run_cmd([gsettings, "set", schema, key, "false"])
                return "GNOME Night Light turned off."
        return f"Error: Unsupported setting '{setting}' or value '{value}'."
    except subprocess.CalledProcessError as e:
        return f"Error updating GNOME desktop setting: {e.stderr.strip() or str(e)}"


def disk_usage(path: str = "/") -> str:
    """Check used and available disk space on a mounted filesystem path.

    Args:
        path: Mount point or directory path to inspect.

    Returns:
        Formatted disk usage summary in GB and percentage full.
    """
    target = (path or "/").strip()
    if _is_sandbox():
        return f"Disk ({target}): 12.50GB used / 64.00GB total (51.50GB free, 19.5% full)"
    if not os.path.exists(target):
        return f"Error: Path '{target}' does not exist."
    try:
        usage = shutil.disk_usage(target)
        used_gb = round(usage.used / (1024 ** 3), 2)
        free_gb = round(usage.free / (1024 ** 3), 2)
        total_gb = round(usage.total / (1024 ** 3), 2)
        pct = round((usage.used / usage.total) * 100, 1) if usage.total > 0 else 0.0
        return f"Disk ({target}): {used_gb}GB used / {total_gb}GB total ({free_gb}GB free, {pct}% full)"
    except Exception as e:
        return f"Error checking disk usage for '{target}': {e}"


def package_manager(action: str = "search", package_name: str = "", provider: str = "dnf") -> str:
    """Search packages, verify installation status, or stage an install command.

    Args:
        action: `search`, `is_installed`, or `install_cmd`.
        package_name: Package identifier or search query.
        provider: Package backend (`dnf` or `flatpak`).

    Returns:
        Search results, installation status, or a ready-to-run install command.
    """
    pkg = (package_name or "").strip()
    act = (action or "search").strip().lower()
    prov = (provider or "dnf").strip().lower()

    if not pkg:
        return "Error: Please specify a package name or search term."
    if act == "search":
        if not SAFE_SEARCH_PATTERN.match(pkg) or any(t.startswith("-") for t in pkg.split()):
            return f"Error: Invalid search query '{pkg}'."
    elif not SAFE_PKG_PATTERN.match(pkg):
        return f"Error: Invalid package identifier '{pkg}'."

    if act == "install_cmd":
        if prov == "flatpak":
            return f"Ready to install via Flatpak. Run: flatpak install flathub {pkg}"
        return f"Ready to install via DNF. Run: sudo dnf install -y {pkg}"

    if _is_sandbox():
        if act == "is_installed":
            return f"RPM '{pkg}': installed (x86_64)"
        if act == "search":
            return f"{pkg}.x86_64 : Primary package candidate for {pkg}\n{pkg}-devel.x86_64 : Development headers"
        return f"Error: Unsupported package action '{act}'."

    try:
        if act == "is_installed":
            if prov == "flatpak":
                flatpak_bin, err = _require_bin("flatpak")
                if err:
                    return err
                res = _run_cmd([flatpak_bin, "list", "--app"], check=False)
                installed = pkg.lower() in res.stdout.lower()
                return f"Flatpak match for '{pkg}': {'installed' if installed else 'not installed'}"
            rpm_bin, err = _require_bin("rpm")
            if err:
                return err
            res = _run_cmd([rpm_bin, "-q", "--", pkg], check=False)
            return f"RPM '{pkg}': {'installed (' + res.stdout.strip() + ')' if res.returncode == 0 else 'not installed'}"

        if act == "search":
            terms = pkg.split()
            if prov == "flatpak":
                flatpak_bin, err = _require_bin("flatpak")
                if err:
                    return err
                res = _run_cmd([flatpak_bin, "search", "--"] + terms, check=False, timeout=20)
                raw_lines = [line.strip() for line in res.stdout.strip().splitlines() if line.strip()]
                lines = list(dict.fromkeys(raw_lines))[:5]
                return "\n".join(lines) if lines else f"No Flatpak results found for '{pkg}'."

            dnf_bin, err = _require_bin("dnf")
            if err:
                return err
            # Use -C (cacheonly) first for instant speed; fall back to normal search if cache is empty
            res = _run_cmd([dnf_bin, "-C", "-q", "search", "--"] + terms, check=False, timeout=15)
            if res.returncode != 0 or not res.stdout.strip():
                res = _run_cmd([dnf_bin, "-q", "search", "--"] + terms, check=False, timeout=30)
            raw_lines = [
                line.strip()
                for line in res.stdout.strip().splitlines()
                if line.strip() and not line.startswith("Matched fields")
            ]
            lines = list(dict.fromkeys(raw_lines))[:6]
            return "\n".join(lines) if lines else f"No DNF packages found matching '{pkg}'."

        return f"Error: Unsupported package action '{act}'."
    except subprocess.TimeoutExpired:
        return f"Package search for '{pkg}' timed out while refreshing repo metadata. Try running 'sudo dnf makecache' once."
    except Exception as e:
        return f"Error querying package manager: {e}"


REGISTRY = {
    "system_health": system_health,
    "power_profile": power_profile,
    "toggle_wifi": toggle_wifi,
    "toggle_bluetooth": toggle_bluetooth,
    "service_status": service_status,
    "restart_service": restart_service,
    "audio_control": audio_control,
    "desktop_appearance": desktop_appearance,
    "disk_usage": disk_usage,
    "package_manager": package_manager,
}
