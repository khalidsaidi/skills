"""Read desktop metadata on the caller's host. No provider changes window focus."""

import base64
import json
import os
from pathlib import Path
import re
import subprocess
import sys


HERE = Path(__file__).resolve().parent
BROWSERS = {
    "google-chrome": "chrome", "chrome": "chrome", "chromium": "chromium",
    "chromium-browser": "chromium", "firefox": "firefox", "firefox-esr": "firefox",
    "microsoft-edge": "edge", "msedge": "edge", "brave-browser": "brave", "brave": "brave",
    "safari": "safari", "vivaldi": "vivaldi", "opera": "opera", "zen": "zen",
}


def browser_kind(app):
    # Desktop entries may be reverse-DNS names or a browser channel.
    app = app.lower().replace(" ", "-").split(".")[-1]
    app = re.sub(r"-(stable|beta|unstable|nightly)$", "", app)
    return BROWSERS.get(app)


def run(*args, timeout=8):
    completed = subprocess.run(args, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
    return completed.stdout.decode("utf-8", errors="replace")


def is_wsl():
    if os.environ.get("WSL_INTEROP") or os.environ.get("WSL_DISTRO_NAME"):
        return True
    return "microsoft" in os.uname().release.lower() if sys.platform.startswith("linux") else False


def unavailable(provider, reason):
    return {"provider": provider, "origin": None, "windows": [], "order": [], "reason": reason}


def native_snapshot(command, provider, caller_apps):
    desktop = json.loads(run(*command))
    desktop["provider"] = provider
    desktop["origin"] = None
    foreground = next((win for win in desktop["windows"] if win["id"] == desktop.get("foreground")), None)
    # WT_SESSION and similar variables identify a frontend, not its HWND or workspace.
    frontends = [win for win in desktop["windows"] if win["app"].casefold() in caller_apps]
    workspaces = {win.get("workspace") for win in frontends}
    if len(workspaces) == 1 and None not in workspaces:
        desktop["origin_workspace"] = next(iter(workspaces))
        desktop["origin_evidence"] = "matching frontend is confined to this workspace"
        if len(frontends) == 1:
            desktop["origin"] = frontends[0]["id"]
        elif foreground in frontends:
            desktop["origin"] = foreground["id"]
    elif len(workspaces) > 1:
        desktop["reason"] = "The session's frontend has windows on multiple workspaces. Supply its workspace or native origin."
    return desktop


def windows_command(script, request=None):
    path = str(HERE / script)
    if is_wsl():
        path = run("wslpath", "-w", path).strip()
    encoded_path = base64.b64encode(path.encode()).decode("ascii")
    program = (
        f"$nearbyScript = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('{encoded_path}'))\n"
        "& ([scriptblock]::Create([IO.File]::ReadAllText($nearbyScript)))"
    )
    if request is not None:
        payload = base64.b64encode(json.dumps(request).encode()).decode("ascii")
        program = (
            f"$nearbyRequest = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('{payload}'))"
            " | ConvertFrom-Json\n" + program
        )
    encoded = base64.b64encode(program.encode("utf-16-le")).decode("ascii")
    return ("powershell.exe", "-NoProfile", "-NonInteractive", "-STA", "-EncodedCommand", encoded)


def windows_snapshot(wsl):
    callers = {"windowsterminal", "windowsterminalpreview"} if os.environ.get("WT_SESSION") else set()
    if os.environ.get("TERM_PROGRAM") == "vscode" and os.environ.get("VSCODE_IPC_HOOK_CLI"):
        callers = {"code", "code - insiders"}
    return native_snapshot(
        windows_command("windows.ps1"),
        "wsl-win32" if wsl else "win32",
        callers,
    )


def mac_snapshot():
    terminal = os.environ.get("TERM_PROGRAM")
    apps = {
        "Apple_Terminal": {"terminal"},
        "iTerm.app": {"iterm2", "iterm"},
        "vscode": {"visual studio code", "visual studio code - insiders", "code"},
        "WezTerm": {"wezterm-gui", "wezterm"},
    }
    return native_snapshot(
        ("/usr/bin/osascript", "-l", "JavaScript", str(HERE / "macos.js")),
        "macos",
        apps.get(terminal, set()),
    )


def ancestors():
    result = set()
    pid = os.getpid()
    while pid > 1 and pid not in result:
        result.add(pid)
        try:
            contents = Path(f"/proc/{pid}/status").read_text()
            pid = int(re.search(r"^PPid:\s+(\d+)", contents, re.M).group(1))
        except (OSError, AttributeError):
            break
    return result


def process_instance(pid):
    try:
        data = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
        return data[19]
    except (OSError, IndexError):
        return None


def x_property(text, name):
    match = re.search(r"^" + re.escape(name) + r"(?:\([^\n)]*\))?\s*(?:=|:)\s*(.*)$", text, re.M)
    return match.group(1) if match else ""


def x11_snapshot():
    root = run("xprop", "-root", "_NET_ACTIVE_WINDOW", "_NET_CLIENT_LIST_STACKING")
    order = re.findall(r"0x[0-9a-fA-F]+", x_property(root, "_NET_CLIENT_LIST_STACKING"))[::-1]
    foreground = re.search(r"0x[0-9a-fA-F]+", x_property(root, "_NET_ACTIVE_WINDOW"))
    if not order:
        return unavailable("x11", "The window manager exposes no EWMH stacking list.")
    windows = []
    for xid in order:
        try:
            properties = run(
                "xprop", "-id", xid, "_NET_WM_NAME", "WM_NAME", "WM_CLASS", "_NET_WM_PID",
                "_NET_WM_DESKTOP", "_NET_WM_STATE", "_NET_WM_WINDOW_TYPE",
            )
        except subprocess.CalledProcessError:
            continue
        names = re.findall(r'"([^"]*)"', x_property(properties, "WM_CLASS"))
        app = names[-1] if names else ""
        title = x_property(properties, "_NET_WM_NAME") or x_property(properties, "WM_NAME")
        pid = x_property(properties, "_NET_WM_PID")
        workspace = x_property(properties, "_NET_WM_DESKTOP")
        kind = x_property(properties, "_NET_WM_WINDOW_TYPE")
        windows.append({
            "id": f"x11:{xid}",
            "pid": int(pid) if pid.isdigit() else None,
            "instance": process_instance(pid) if pid.isdigit() else None,
            "app": app,
            "title": title.strip('"'),
            "browser": browser_kind(app) if not kind or kind == "_NET_WM_WINDOW_TYPE_NORMAL" else None,
            "workspace": f"x11:{workspace}" if workspace.isdigit() and workspace != "4294967295" else None,
            "visible": "_NET_WM_STATE_HIDDEN" not in x_property(properties, "_NET_WM_STATE"),
        })
    active = foreground.group(0) if foreground else None
    return local_linux_snapshot("x11", windows, f"x11:{active}", [f"x11:{xid}" for xid in order])


def sway_snapshot():
    tree = json.loads(run("swaymsg", "-t", "get_tree", "-r"))
    windows = []
    ordered = True

    def visit(node, workspace=None, display=None):
        nonlocal ordered
        kind = node["type"]
        if kind == "output":
            display = node["name"]
        if kind == "workspace":
            workspace = node
        app = node.get("app_id") or (node.get("window_properties") or {}).get("class")
        if app and workspace:
            pid = node.get("pid")
            windows.append({
                "id": f"sway:{node['id']}",
                "pid": pid,
                "instance": process_instance(pid) if pid else None,
                "app": app,
                "title": node.get("name") or "",
                "browser": browser_kind(app),
                "workspace": f"sway:{workspace['id']}",
                "workspace_label": workspace["name"],
                "display": display,
                "visible": node.get("visible", False),
                "focused": node.get("focused", False),
            })
        children = {child["id"]: child for child in node.get("nodes", []) + node.get("floating_nodes", [])}
        for child_id in node.get("focus", []):
            if child_id in children:
                visit(children.pop(child_id), workspace, display)
        if children and workspace:
            ordered = False
        for child in children.values():
            visit(child, workspace, display)

    visit(tree)
    active = next((window["id"] for window in windows if window["focused"]), None)
    return local_linux_snapshot("sway", windows, active, [window["id"] for window in windows] if ordered else [])


def local_linux_snapshot(provider, windows, active, order):
    processes = ancestors()
    origin = next((window["id"] for window in windows if window["id"] == active
                   and window["pid"] in processes and window["workspace"]), None)
    return {
        "provider": provider,
        "origin": origin,
        "origin_evidence": "focused window belongs to the agent process ancestry" if origin else None,
        "foreground": active,
        "windows": windows,
        "order": order,
    }


def snapshot():
    provider = "desktop"
    try:
        if os.environ.get("SSH_CONNECTION") or os.environ.get("SSH_TTY"):
            return unavailable("remote", "The agent needs an origin or browser target from the user's local host.")
        wsl = is_wsl()
        if wsl or sys.platform == "win32":
            provider = "wsl-win32" if wsl else "win32"
            return windows_snapshot(wsl)
        if sys.platform == "darwin":
            provider = "macos"
            return mac_snapshot()
        if os.environ.get("SWAYSOCK"):
            provider = "sway"
            return sway_snapshot()
        if os.environ.get("WAYLAND_DISPLAY") or os.environ.get("XDG_SESSION_TYPE") == "wayland":
            return unavailable("wayland", "This session needs a compositor origin or a user-selected browser target.")
        if os.environ.get("DISPLAY") and sys.platform.startswith("linux"):
            provider = "x11"
            return x11_snapshot()
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        if provider == "wsl-win32":
            return unavailable(provider, "The current shell cannot query the Windows desktop through WSL interop.")
        return unavailable(provider, "The desktop provider could not confirm the current window inventory.")
    return unavailable(provider, "The execution environment has no supported interactive desktop.")
