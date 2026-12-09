#!/usr/bin/env python3
"""Resolve and verify nearby browser targets without opening a browser connection."""

import argparse
import json
import sys
import time

sys.dont_write_bytecode = True
from desktop import snapshot


MAX_AGE = 300
CONSTRAINTS = ("origin", "browser", "profile", "window", "tab", "connector")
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
    return readiness[route["readiness"]], MODE_RANK[route["mode"]]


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
                for key in ("browser", "profile", "connector", "tab"))
    ]
    if len(routes) != 1:
        return choose("Which window and tab did you select in the connector's native chooser?")
    route = routes[0]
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

    Connectors such as Claude in Chrome report their own tab and connection but no native
    window. A tab this session already holds is the one it would act on, so it needs no
    window match and no question; anything less than exactly one such tab still does.
    """
    routes = [
        route for route in reported
        if route.get("scope") == "session"
        and route.get("mode") == "existing"
        and route.get("readiness") == "ready"
        and route.get("connector") and route.get("connection") and route.get("tab")
        and all(not constraints.get(key) or constraints[key] == route.get(key)
                for key in ("browser", "profile", "connector", "tab"))
    ]
    return routes[0] if len(routes) == 1 else None


def resolve(desktop, constraints, reported, now):
    unknown = constraints.keys() - set(CONSTRAINTS)
    if unknown:
        raise ValueError("Unknown constraint: " + ", ".join(sorted(unknown)))
    captured = desktop.get("captured")
    if captured is not None and not 0 <= now - captured <= MAX_AGE:
        return choose("Which browser window should I use now? The previous desktop snapshot expired.")
    windows = index(desktop)
    origin_id = constraints.get("origin") or desktop.get("origin")
    origin = windows.get(origin_id)
    explicit_window = constraints.get("window")
    if explicit_window and explicit_window not in windows:
        return explicit_connector_choice(constraints, reported, now)
    if origin_id and not origin:
        return choose("Which window are you working from now?")
    attached = None if explicit_window else session_route(constraints, reported)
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
    if not explicit_window and (not origin or not origin.get("workspace")):
        return choose("Which open browser window should I use?")

    # Session routes have no native window identity.
    reported = [route for route in reported if route.get("scope") != "session"]
    candidates = []
    for window in windows.values():
        if not window.get("browser"):
            continue
        if explicit_window and window["id"] != explicit_window:
            continue
        if not explicit_window and window.get("workspace") != origin["workspace"]:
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
    candidates.sort(key=lambda pair: window_rank(pair[0], origin, order))
    eligible = [
        (window, [route for route in routes if route["readiness"] != "unavailable"])
        for window, routes in candidates
        if any(route["readiness"] != "unavailable" for route in routes)
    ]
    if not eligible:
        target, target_routes = candidates[0]
        rank = window_rank(target, origin, order)
        tied_windows = sum(window_rank(window, origin, order) == rank for window, _ in candidates)
        if tied_windows != 1 or not order or not constraints.get("connector") or target_routes:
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
                "same_workspace": bool(origin and origin.get("workspace") == target.get("workspace")),
                "order": order.get(target["id"]),
            },
            "window": window_identity(target),
            "route": {"connector": constraints["connector"], "window": target["id"], "mode": "picker", "readiness": "setup"},
            "tab": constraints.get("tab"),
            "created": now,
        }
    target, routes = eligible[0]
    rank = window_rank(target, origin, order)
    eligible_ids = {window["id"] for window, _ in eligible}
    connector = constraints.get("connector")
    uncertain = []
    for window, candidate_routes in candidates:
        if window["id"] == target["id"] or window_rank(window, origin, order) > rank:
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
        "origin_evidence": "explicit" if constraints.get("origin") else desktop.get("origin_evidence"),
        "evidence": {
            "provider": desktop.get("provider"),
            "same_workspace": bool(origin and origin.get("workspace") == target.get("workspace")),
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
        return {"status": "verified", "connector": route["connector"], "window": None,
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
    if not binding.get("tab") or not binding.get("connection"):
        return unavailable("Get the connector's current tab and connection identities.")
    if decision.get("tab") and binding["tab"] != decision["tab"]:
        return unavailable("The connector reported a different tab.")
    if route.get("connection") and binding["connection"] != route["connection"]:
        return unavailable("The existing connection changed. Resolve again.")
    method = binding.get("method")
    if method == "native-picker" and binding.get("tab_confirmed") is True:
        provenance = "user-selected"
    elif method == "connector" and route["mode"] in ("exact", "existing"):
        provenance = "connector-verified"
    else:
        return unavailable("Confirm the exact target through the connector or the user's native tab choice.")
    return {
        "status": "verified",
        "connector": binding["connector"],
        "window": binding["window"],
        "tab": binding["tab"],
        "connection": binding["connection"],
        "evidence": provenance,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("snapshot", "resolve", "verify"))
    parser.add_argument("--workdir", help=argparse.SUPPRESS)  # accepted for older instructions; unused
    args = parser.parse_args()
    action = args.action
    try:
        if action == "snapshot":
            result = snapshot()
            result["captured"] = time.time()
            origin = index(result).get(result.get("origin"), {})
            known_ids = {window["id"] for window in result["windows"]}
            result["order"] = [window_id for window_id in result["order"] if window_id in known_ids]
            for window in result["windows"]:
                if not origin.get("workspace") or window.get("workspace") != origin["workspace"]:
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
                result = resolve(desktop, request.get("constraints", {}), request.get("routes", []), now)
            else:
                result = verify(desktop, request["decision"], request["binding"], now)
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        print(json.dumps({"status": "invalid", "reason": str(error)}))
        return 2
    print(json.dumps(result, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
