"""Inspect a resolved Windows Chrome window and run the verified UIA read fallback."""

import json
import re
import subprocess
from urllib.parse import urlencode

from desktop import run, windows_command


def invoke(window, **options):
    if window.get("browser") != "chrome" or not window.get("pid") or not window.get("instance"):
        raise ValueError("The selected window has no verified running Windows Chrome process.")
    if not re.fullmatch(r"win:[1-9][0-9]*", window["id"]):
        raise ValueError("The selected target does not have a Windows window handle.")
    command = windows_command("windows-attach.ps1", {
        "handle": int(window["id"].partition(":")[2]),
        "pid": window["pid"],
        "instance": window["instance"],
        "workspace": window["workspace"],
        **options,
    })
    try:
        return json.loads(run(*command, timeout=38))
    except subprocess.CalledProcessError as error:
        for message in (
            "The selected Chrome window changed.",
            "The Chrome tab strip did not expose one selected tab.",
            "The selected Chrome tab changed before the read.",
            "UI Automation could not isolate one visible Chrome document.",
            "The selected Chrome tab changed during the read.",
        ):
            if message.encode() in error.stderr:
                raise ValueError(message) from None
        raise


def inspect_windows(window, request):
    result = invoke(window, profile_path=request.get("profile_path"),
                    probe_cdp=request.get("probe_cdp") is True, relay=request.get("relay"))
    result["window"] = window["id"]
    protocol = request.get("extension_protocol")
    if (type(protocol) is int and protocol > 0
            and result["playwright_relay"] == "windows-relay-reachable-attachment-unverified"
            and result["playwright_extension"] == "installed-attachment-unverified"):
        query = urlencode({
            "mcpRelayUrl": request["relay"],
            "protocolVersion": protocol,
            "client": json.dumps({"name": "Nearby browser"}),
        })
        result["playwright_connect_page"] = "chrome-extension://mmlmfjhmonkocbjadbfplnigmagldckm/connect.html?" + query
    return result


def read_windows_tab(window, binding, verdict):
    if (binding.get("connector") != "windows-uia" or binding.get("connector_window") != window["id"]
            or binding.get("method") != "connector"):
        raise ValueError("The UI Automation read requires its own window binding.")
    if verdict["status"] != "verified":
        return verdict
    return invoke(window, read_tab=verdict["tab"], connection=verdict["connection"])
