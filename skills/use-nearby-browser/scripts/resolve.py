#!/usr/bin/env python3
"""Resolve and verify nearby browser targets without opening a browser connection."""

import argparse
import json
import os
import subprocess
import sys
import time

sys.dont_write_bytecode = True
from desktop import snapshot


MAX_AGE = 300
CONSTRAINTS = ("origin", "workspace", "browser", "profile", "window", "tab", "connector")
MODE_RANK = {"existing": 0, "exact": 1, "picker": 2}
READINESS = {"ready", "setup", "unknown", "unavailable"}


def index(desktop):
    windows = desktop.get("windows", [])
    by_id = {item["id"]: item for item in windows}
    if len(by_id) != len(windows):
        raise ValueError("Desktop window IDs must be unique")
    return by_id


def window_identity(window):
    return {key: window.get(key) for key in ("id", "pid", "instance", "workspace", "browser", "profile")}


def short_title(title):
    # Enough to tell windows apart in a question.
    if not title or len(title) <= 60:
        return title
    return title[:57] + "..."


def label(window):
    return {
        "id": window["id"],
        "browser": window.get("browser"),
        "profile": window.get("profile"),
        "title": short_title(window.get("title")),
        "workspace": window.get("workspace_label") or window.get("workspace"),
    }


def choose(question, candidates=()):
    return {"status": "needs_choice", "question": question, "candidates": [label(w) for w in candidates]}


def matches_route(route, window, tab):
    if route.get("mode") not in MODE_RANK or route.get("readiness") not in READINESS:
        raise ValueError("A route must declare mode and readiness")
    if not route.get("connector"):
        raise ValueError("A route must name its connector")
    if route["mode"] == "existing" and not route.get("connection"):
        raise ValueError("An existing route needs a connection identity")
    if route["mode"] != "picker" and (not route.get("window") or not route.get("tab")):
        raise ValueError("An exact or existing route needs a native window and connector tab identity")
    if route.get("window"):
        if route["window"] != window["id"]:
            return False
        if route.get("browser") and route["browser"] != window["browser"]:
            return False
        if route.get("profile") and window.get("profile") and route["profile"] != window["profile"]:
            return False
    elif not (
        route.get("profile")
        and route["profile"] == window.get("profile")
        and route.get("browser") == window["browser"]
    ):
        return False
    return not tab or not route.get("tab") or route["tab"] == tab


def routes_for(window, reported, constraints):
    connector = constraints.get("connector")
    profile = constraints.get("profile")
    tab = constraints.get("tab")
    routes = [route for route in reported if matches_route(route, window, tab)]
    reported_names = {route["connector"] for route in routes}
    if not tab:
        routes.extend(
            {"connector": name, "window": window["id"], "mode": "picker", "readiness": "unknown"}
            for name in window.get("installed_connectors", [])
            if name not in reported_names
        )
    return [
        route
        for route in routes
        if (not connector or route["connector"] == connector)
        and (not profile or profile == (route.get("profile") or window.get("profile")))
    ]


def route_rank(route):
    readiness = {"ready": 0, "unknown": 1, "setup": 2}
    connector = {"playwright-extension": 0, "chrome-cdp": 1, "windows-uia": 2}
    return readiness[route["readiness"]], MODE_RANK[route["mode"]], connector.get(route["connector"], 0)


def window_rank(window, origin, ordered):
    if not origin:
        return (0, 0, 0, 0)
    display_rank = 0
    if origin.get("display"):
        if not window.get("display"):
            display_rank = 1
        elif window["display"] != origin["display"]:
            display_rank = 2
    return (
        window["id"] != origin["id"],
        display_rank,
        not window.get("visible", False),
        ordered.get(window["id"], 0),
    )


def explicit_connector_choice(constraints, reported, now):
    routes = [
        route for route in reported
        if route.get("scope") == "connector"
        and route.get("mode") == "existing"
        and route.get("user_confirmed") is True
        and route.get("window") == constraints["window"]
        and route.get("connector") and route.get("connection") and route.get("tab")
        and all(not constraints.get(key) or constraints[key] == route.get(key)
                for key in ("browser", "profile", "connector", "tab", "workspace", "origin"))
    ]
    if len(routes) != 1:
        return choose("Which window and tab did you select in the connector's native chooser?")
    route = {**routes[0], "connector_window": routes[0].get("connector_window") or routes[0]["window"]}
    if route.get("readiness") == "unavailable":
        return choose("Which window and tab can the requested connector reach?")
    return {
        "status": "setup" if route.get("readiness") == "setup" else "selected",
        "target": {key: route.get(key) for key in ("window", "browser", "profile")},
        "origin": None,
        "origin_evidence": "explicit browser choice in the connector",
        "evidence": {"provider": "native-chooser", "same_workspace": None, "order": None},
        "window": {"id": route["window"], "profile": route.get("profile")},
        "route": route,
        "tab": route["tab"],
        "created": now,
    }


def session_route(constraints, reported):
    """The connector's tab already attached to this agent session.

    A connector can identify its own window, tab and connection without exposing an OS
    window handle. Reuse exactly one such binding for an otherwise unconstrained session.
    """
    routes = [
        route for route in reported
        if route.get("scope") == "session"
        and route.get("mode") == "existing"
        and route.get("readiness") == "ready"
        and all(route.get(key) for key in ("connector", "connector_window", "connection", "tab"))
        and all(not constraints.get(key) or constraints[key] == route.get(key)
                for key in ("browser", "profile", "connector", "tab"))
    ]
    return routes[0] if len(routes) == 1 else None


def workspace_id(name, windows):
    if any(window.get("workspace") == name for window in windows):
        return name
    matches = {window["workspace"] for window in windows
               if window.get("workspace") and (window.get("workspace_label") or "").casefold() == name.casefold()}
    return next(iter(matches)) if len(matches) == 1 else None


def request_context(desktop, supplied):
    return {**desktop.get("request_context", {}), **supplied}


def environment_context():
    return {key: os.environ[var] for key, var in (
        ("workspace", "NEARBY_BROWSER_WORKSPACE"), ("origin", "NEARBY_BROWSER_ORIGIN")
    ) if os.environ.get(var)}


def resolve(desktop, constraints, reported, now):
    constraints = request_context(desktop, constraints)
    unknown = constraints.keys() - set(CONSTRAINTS)
    if unknown:
        raise ValueError("Unknown constraint: " + ", ".join(sorted(unknown)))
    captured = desktop.get("captured")
    if captured is not None and not 0 <= now - captured <= MAX_AGE:
        return choose("Which browser window should I use now? The previous desktop snapshot expired.")
    windows = index(desktop)
    explicit_window = constraints.get("window")
    if explicit_window and explicit_window not in windows:
        return explicit_connector_choice(constraints, reported, now)
    named_workspace = constraints.get("workspace")
    workspace = workspace_id(named_workspace, list(windows.values())) if named_workspace else None
    if named_workspace and not workspace:
        return choose("Can you select the intended tab in its existing workspace using the native picker?")
    origin_id = constraints.get("origin") or (None if workspace else desktop.get("origin"))
    origin = windows.get(origin_id)
    if origin and workspace and origin.get("workspace") != workspace:
        return choose("Which workspace should I use, the one you named or the one containing your origin window?")
    workspace = workspace or (origin or {}).get("workspace") or desktop.get("origin_workspace")
    if origin_id and not origin:
        return choose("Which window are you working from now?")
    console_scope = origin and desktop.get("origin_evidence") == "wsl-console-owner"
    constrained = explicit_window or named_workspace or constraints.get("origin") or (
        console_scope and not constraints.get("tab")
    )
    attached = None if constrained else session_route(constraints, reported)
    if attached:
        return {
            "status": "selected",
            "target": {"browser": attached.get("browser"), "profile": attached.get("profile")},
            "origin": window_identity(origin) if origin else None,
            "origin_evidence": desktop.get("origin_evidence"),
            "evidence": {"provider": "connector-session", "same_workspace": None, "order": None},
            "window": None,
            "route": attached,
            "tab": attached["tab"],
            "created": now,
        }
    if not explicit_window and not workspace:
        return choose("Which existing browser tab should I use in your workspace? Select it once in the native picker.")

    # A session route can participate in desktop selection only with a native mapping.
    reported = [route for route in reported if route.get("scope") != "session" or route.get("window")]
    candidates = []
    for window in windows.values():
        if not window.get("browser"):
            continue
        if explicit_window and window["id"] != explicit_window:
            continue
        if (not explicit_window or named_workspace) and window.get("workspace") != workspace:
            continue
        if constraints.get("browser") and constraints["browser"] != window["browser"]:
            continue
        if constraints.get("profile") and window.get("profile") and constraints["profile"] != window["profile"]:
            continue
        candidates.append((window, routes_for(window, reported, constraints)))
    if not candidates:
        return choose("Which open browser window matches the browser or profile you asked for?")
    order = {window_id: pos for pos, window_id in enumerate(desktop.get("order", []))}
    # Compare stacking only when the provider can place every candidate in that order.
    if any(window["id"] not in order for window, _ in candidates):
        order = {}
    rank_origin = origin or ({"id": None} if workspace else None)
    candidates.sort(key=lambda pair: window_rank(pair[0], rank_origin, order))
    eligible = [
        (window, [route for route in routes if route["readiness"] != "unavailable"])
        for window, routes in candidates
        if any(route["readiness"] != "unavailable" for route in routes)
    ]
    if not eligible:
        target, target_routes = candidates[0]
        rank = window_rank(target, rank_origin, order)
        tied_windows = sum(window_rank(window, rank_origin, order) == rank for window, _ in candidates)
        connector = constraints.get("connector")
        if not connector and desktop.get("provider") in ("win32", "wsl-win32") and target["browser"] == "chrome":
            connector = "playwright-extension"
        if tied_windows != 1 or (not order and not explicit_window) or not connector or target_routes:
            return choose(
                "Which of these windows is connected to the browser tool you want to use?",
                (window for window, _ in candidates)
            )
        # Use the observed stacking order for a native setup handoff.
        return {
            "status": "setup",
            "target": label(target),
            "origin": window_identity(origin) if origin else None,
            "origin_evidence": desktop.get("origin_evidence"),
            "evidence": {
                "provider": desktop.get("provider"),
                "same_workspace": bool(workspace and workspace == target.get("workspace")),
                "order": order.get(target["id"]),
            },
            "window": window_identity(target),
            "route": {"connector": connector, "window": target["id"], "mode": "picker", "readiness": "setup"},
            "tab": constraints.get("tab"),
            "created": now,
        }
    target, routes = eligible[0]
    rank = window_rank(target, rank_origin, order)
    eligible_ids = {window["id"] for window, _ in eligible}
    connector = constraints.get("connector")
    uncertain = []
    for window, candidate_routes in candidates:
        if window["id"] == target["id"] or window_rank(window, rank_origin, order) > rank:
            continue
        if window["id"] in eligible_ids or (
            not candidate_routes and connector not in window.get("checked_connectors", [])
        ):
            uncertain.append(window)
    if uncertain:
        return choose("Which of these nearby browser windows should I use?", [target, *uncertain])

    routes.sort(key=route_rank)
    route = routes[0]
    tied = [item for item in routes if route_rank(item) == route_rank(route)]
    if any(item != route for item in tied):
        decision = choose("Which connector or existing tab should I use in this window?", [target])
        decision["routes"] = tied
        return decision

    return {
        "status": "setup" if route["readiness"] == "setup" else "selected",
        "target": {**label(target), "profile": route.get("profile") or target.get("profile")},
        "origin": window_identity(origin) if origin else None,
        "origin_evidence": "explicit" if constraints.get("origin") or named_workspace else desktop.get("origin_evidence"),
        "evidence": {
            "provider": desktop.get("provider"),
            "same_workspace": bool(workspace and workspace == target.get("workspace")),
            "order": order.get(target["id"]),
        },
        "window": window_identity(target),
        "route": route,
        "tab": constraints.get("tab") or route.get("tab"),
        "created": now,
    }


def verify(desktop, decision, binding, now):
    def unavailable(reason):
        return {"status": "unverified", "reason": reason}

    if decision.get("status") not in ("selected", "setup"):
        return unavailable("Resolve a window before connecting.")
    if not 0 <= now - decision["created"] <= MAX_AGE:
        return unavailable("Resolve again because the selection expired.")
    provider = decision["evidence"]["provider"]
    if provider not in ("native-chooser", "connector-session") and desktop.get("provider") != provider:
        return unavailable("The desktop provider changed. Resolve again.")
    expected = decision["window"]
    route = decision["route"]
    if provider == "connector-session":
        if binding.get("scope") != "session" or binding.get("connector") != route["connector"]:
            return unavailable("The connector must report this session's attached tab again.")
        if binding.get("readiness") != "ready" or binding.get("tab") != route["tab"] or binding.get("connection") != route["connection"]:
            return unavailable("The attached tab or connection changed. Resolve again.")
        if not route.get("connector_window") or binding.get("connector_window") != route["connector_window"]:
            return unavailable("The attached connector window changed. Resolve again.")
        return {"status": "verified", "connector": route["connector"], "window": None,
                "connector_window": route["connector_window"],
                "tab": route["tab"], "connection": route["connection"], "evidence": "connector-session"}
    if provider == "native-chooser":
        if binding.get("scope") != "connector":
            return unavailable("Confirm the tab and window again in the connector's native scope.")
    else:
        windows = index(desktop)
        for identity in (expected, decision.get("origin")):
            if identity is None:
                continue
            fresh = windows.get(identity["id"])
            if not fresh or window_identity(fresh) != identity:
                return unavailable("The selected window or the originating context changed. Resolve again.")
    if binding.get("readiness") != "ready":
        return unavailable("The connector needs to be ready on the selected target.")
    if binding.get("connector") != route["connector"] or binding.get("window") != expected["id"]:
        return unavailable("The connector reported a different window or connector.")
    profile = route.get("profile") or expected.get("profile")
    if profile and binding.get("profile") != profile:
        return unavailable("The connector reported a different or unknown profile.")
    if not all(binding.get(key) for key in ("connector_window", "tab", "connection")):
        return unavailable("Get the connector's current window, tab and connection identities.")
    if route.get("connector_window") and binding["connector_window"] != route["connector_window"]:
        return unavailable("The connector window changed. Resolve again.")
    if decision.get("tab") and binding["tab"] != decision["tab"]:
        return unavailable("The connector reported a different tab.")
    if route.get("connection") and binding["connection"] != route["connection"]:
        return unavailable("The existing connection changed. Resolve again.")
    method = binding.get("method")
    if method == "native-picker" and binding.get("tab_confirmed") is True:
        provenance = "user-selected"
    elif method == "connector" and route["mode"] in ("exact", "existing") and route.get("connector_window"):
        provenance = "connector-verified"
    else:
        return unavailable("Confirm the exact target through the connector or the user's native tab choice.")
    return {
        "status": "verified",
        "connector": binding["connector"],
        "window": binding["window"],
        "connector_window": binding["connector_window"],
        "tab": binding["tab"],
        "connection": binding["connection"],
        "evidence": provenance,
    }


def selected_windows_window(desktop, decision, now):
    if decision.get("status") not in ("selected", "setup") or not 0 <= now - decision["created"] <= MAX_AGE:
        raise ValueError("Resolve the Windows target again before inspecting it.")
    if desktop.get("provider") not in ("win32", "wsl-win32") or desktop["provider"] != decision["evidence"]["provider"]:
        raise ValueError("Use the resolved native Windows target from a shell with Windows interop.")
    expected = decision.get("window") or {}
    windows = index(desktop)
    window = windows.get(expected.get("id"))
    origin = decision.get("origin")
    if not window or window_identity(window) != expected or (
        origin and window_identity(windows.get(origin["id"], {})) != origin
    ):
        raise ValueError("The selected window or origin changed. Resolve again.")
    return window


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("snapshot", "resolve", "verify", "inspect-windows", "read-windows-tab"))
    parser.add_argument("--workdir", help=argparse.SUPPRESS)  # accepted for older instructions; unused
    parser.add_argument("--workspace", help="Workspace ID or unique name supplied by the current session")
    parser.add_argument("--origin", help="Native origin window ID supplied by the current session")
    args = parser.parse_args()
    action = args.action
    try:
        context = {**environment_context(), **{key: getattr(args, key) for key in ("workspace", "origin")
                                              if getattr(args, key)}}
        if action == "snapshot":
            result = snapshot()
            result["request_context"] = context
            result["captured"] = time.time()
            windows = index(result)
            origin = windows.get(context.get("origin") or (None if context.get("workspace") else result.get("origin")), {})
            workspace = workspace_id(context["workspace"], list(windows.values())) if context.get("workspace") else (
                origin.get("workspace") or result.get("origin_workspace")
            )
            known_ids = {window["id"] for window in result["windows"]}
            result["order"] = [window_id for window_id in result["order"] if window_id in known_ids]
            for window in result["windows"]:
                if not workspace or window.get("workspace") != workspace:
                    window.pop("title", None)
        else:
            raw = sys.stdin.read() if not sys.stdin.isatty() else ""
            request = json.loads(raw) if raw.strip() else {}
            if not isinstance(request, dict):
                raise ValueError("The request must be a JSON object")
            desktop = request.get("snapshot") if action == "resolve" else None
            if desktop is None:
                desktop = snapshot()
            now = time.time()
            if action == "resolve":
                result = resolve(desktop, {**context, **request.get("constraints", {})}, request.get("routes", []), now)
            elif action == "verify":
                result = verify(desktop, request["decision"], request["binding"], now)
            else:
                from windows_attach import inspect_windows, read_windows_tab
                decision = request["decision"]
                window = selected_windows_window(desktop, decision, now)
                if action == "inspect-windows":
                    result = inspect_windows(window, request)
                else:
                    binding = request["binding"]
                    result = read_windows_tab(window, binding, verify(desktop, decision, binding, now))
    except subprocess.CalledProcessError:
        print(json.dumps({"status": "invalid", "reason": "The Windows probe could not inspect the selected target."}))
        return 2
    except subprocess.TimeoutExpired:
        print(json.dumps({"status": "invalid", "reason": "Windows interop timed out while inspecting the selected target."}))
        return 2
    except (KeyError, TypeError, ValueError, AttributeError, OSError, subprocess.SubprocessError) as error:
        print(json.dumps({"status": "invalid", "reason": str(error)}))
        return 2
    print(json.dumps(result, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
