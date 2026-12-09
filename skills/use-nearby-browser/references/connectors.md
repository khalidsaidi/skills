# Connector handoff

The resolver reads one JSON object from stdin. An empty input to `resolve` uses the current snapshot. The command `snapshot` returns the platform's available signals and a list of windows in front-to-back or focus order when the provider knows it. Send a previous snapshot as `snapshot` only when it was taken for the current request. Use a live snapshot for verification.

```json
{
  "constraints": {"connector": "claude-in-chrome", "browser": "chrome"},
  "routes": [{"connector": "claude-in-chrome", "window": "win:123", "mode": "picker", "readiness": "ready"}]
}
```

Constraint fields are `origin`, `window`, `browser`, `profile`, `tab`, and `connector`. An explicit `window` is the native ID confirmed by the user or host. Resolve a user-supplied tab description through the connector's own chooser into an exact tab ID. Preserve the request if that ID is still pending. A route applies to its `window`, or to an explicitly matched `browser` and `profile`. Use `existing` or `exact` mode only with a window and connector-issued `tab` identity. Include `connection` for an existing binding. Modes that expose only a profile use `picker`. Readiness values are `ready`, `setup`, `unknown` and `unavailable`. Supply them from the connector or native UI. Missing evidence remains unknown.

The resulting decision retains the OS's native window identity and the route. For an exact route, verification needs the tab and connection identities confirmed by the connector. For a native picker, get the user's explicit selection of the intended window and tab. Use `method: "native-picker"` and `tab_confirmed: true` only after that selection and inspection of the resulting tab. Keep the following binding shape, with IDs taken from observation. Pass the returned decision unchanged.

```json
{
  "decision": {},
  "binding": {
    "connector": "claude-in-chrome",
    "window": "win:123",
    "profile": "Profile 3",
    "tab": "connector-scoped-tab-id",
    "connection": "connector-session-id",
    "readiness": "ready",
    "method": "native-picker",
    "tab_confirmed": true
  }
}
```

Use `method: "connector"` for an exact ID asserted by a bridge that can relate its target to the selected native window. A same-title page or a Chrome profile name alone leaves the binding unverified. Readiness requires a usable connector session on that target. A welcome screen, login, or pending permission prompt means setup is required.

A connector that reports its own tab and connection but no native window, such as Claude in Chrome, can report the tab already attached to this session as `{"connector": "claude-in-chrome", "browser": "chrome", "scope": "session", "mode": "existing", "readiness": "ready", "tab": "<tab id>", "connection": "<browser id>"}`. Exactly one such tab is selected without a question; verify it with a fresh report of the same tab and connection with `scope: "session"`. With no route at all and a known window order, the front-most browser window in the origin's desktop is returned as `setup` for the requested connector.

When desktop discovery is unavailable, the user can choose a window and tab in the connector's own UI. Set `constraints.window` to the resulting connector-issued window ID and include an `existing` route for that exact window, tab and connection with `scope: "connector"` and `user_confirmed: true`. This route is an explicit user choice. Supply `scope: "connector"` with a fresh report of the same binding to `verify`. If the connector exposes only a tab label or a profile, it cannot verify this route.

- **Claude in Chrome.** In the side panel, an explicitly selected open tab can be the origin and target. For requests from outside Chrome, use the native paired session if its tab is verified, or hand the selected window to the user through the native Chrome flow. The native Claude Code integration has a WSL restriction. [Claude in Chrome](https://support.claude.com/en/articles/12012173-get-started-with-claude-in-chrome) · [Claude Code Chrome](https://code.claude.com/docs/en/chrome)
- **ChatGPT for Chrome.** Use the native side chat on the confirmed tab or the desktop app's open-tab mention. Use the installed profile and confirm the resulting tab before taking action. [ChatGPT browser extension](https://learn.chatgpt.com/docs/chrome-extension)
- **Other connectors.** Use the actual scope reported by the installed tool. Playwright's Chrome extension can constrain a profile and lets the user choose the tab. Chrome DevTools MCP and Firefox MCP can select page IDs inside a verified instance. Browser MCP can address tabs in paired browsers. Treat preexisting endpoint connections as scoped to their configured browser. [Playwright extension](https://playwright.dev/mcp/configuration/browser-extension) · [Chrome DevTools MCP](https://github.com/ChromeDevTools/chrome-devtools-mcp/blob/main/docs/advanced-usage.md) · [Firefox MCP](https://github.com/mozilla/firefox-mcp#connect-to-existing-firefox) · [Browser MCP](https://browsermcp.io/docs/how-it-works)
