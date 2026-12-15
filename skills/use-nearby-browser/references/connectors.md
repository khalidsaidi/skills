# Connector handoff

The resolver reads one JSON object from stdin. An empty input to `resolve` uses the current snapshot. The command `snapshot` returns the platform's available signals and a list of windows in front-to-back or focus order when the provider knows it. Send a previous snapshot as `snapshot` only when it was taken for the current request. Use a live snapshot for verification.

```json
{
  "constraints": {"workspace": "deepseek", "connector": "claude-in-chrome", "browser": "chrome"},
  "routes": [{"connector": "claude-in-chrome", "window": "win:123", "mode": "picker", "readiness": "ready"}]
}
```

Constraint fields are `workspace`, `origin`, `window`, `browser`, `profile`, `tab`, and `connector`. A workspace is its native ID or a unique name supplied for this request. An explicit origin or target window uses the native ID confirmed by the user or host. A launcher may set `NEARBY_BROWSER_WORKSPACE` or `NEARBY_BROWSER_ORIGIN` for its own session. The snapshot retains those constraints and foreground only helps order windows inside the established workspace. Resolve a user-supplied tab description through the connector's chooser into an exact tab ID.

A route applies to its `window`, or to an explicitly matched `browser` and `profile` for a chooser. Use `existing` or `exact` mode with a native `window` and observed connector `connector_window` and `tab` identities. Include `connection` for an existing binding. Routes that expose only a profile use `picker`. Readiness values are `ready`, `setup`, `unknown` and `unavailable`. Supply them from the connector or native UI.

The resulting decision retains the OS's native window identity and the route. For an exact route, verification needs the tab and connection identities confirmed by the connector. For a native picker, get the user's explicit selection of the intended window and tab. Use `method: "native-picker"` and `tab_confirmed: true` only after that selection and inspection of the resulting tab. Keep the following binding shape, with IDs taken from observation. Pass the returned decision unchanged.

```json
{
  "decision": {},
  "binding": {
    "connector": "claude-in-chrome",
    "window": "win:123",
    "connector_window": "connector-window-id",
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

A connector that reports the tab already attached to this agent can use `{"connector": "claude-in-chrome", "browser": "chrome", "scope": "session", "mode": "existing", "readiness": "ready", "connector_window": "<browser window id>", "tab": "<tab id>", "connection": "<connection id>"}`. Verify with a fresh report of all three IDs. A verified WSL console origin scopes automatic selection to its workspace. Honor explicit tab choices. To satisfy an automatic or explicit workspace selection, include the verified native `window` mapping, or use the native chooser when the connector cannot map the tab.

When desktop discovery is unavailable, the user can choose a window and tab in the connector's own UI. Set `constraints.window` to the resulting connector-issued window ID and include an `existing` route for that exact window, tab and connection with `scope: "connector"` and `user_confirmed: true`. Include any requested `workspace` or `origin` on that route only if the user confirmed the picked tab belongs there. Supply `scope: "connector"` with a fresh report of the same binding to `verify`. A tab label or profile alone leaves the route unverified.

- **Claude in Chrome.** In the side panel, an explicitly selected open tab can be the origin and target. For requests from outside Chrome, use the native paired session if its tab is verified, or hand the selected window to the user through the native Chrome flow. The native Claude Code integration has a WSL restriction. [Claude in Chrome](https://support.claude.com/en/articles/12012173-get-started-with-claude-in-chrome) · [Claude Code Chrome](https://code.claude.com/docs/en/chrome)
- **ChatGPT for Chrome.** Use the native side chat on the confirmed tab or the desktop app's open-tab mention. Use the installed profile and confirm the resulting tab before taking action. [ChatGPT browser extension](https://learn.chatgpt.com/docs/chrome-extension)
- **Other connectors.** Use the actual scope reported by the installed tool. Playwright's Chrome extension can constrain a profile and lets the user choose the tab. Chrome DevTools MCP and Firefox MCP can select page IDs inside a verified instance. Browser MCP can address tabs in paired browsers. Treat preexisting endpoint connections as scoped to their configured browser. [Playwright extension](https://playwright.dev/mcp/configuration/browser-extension) · [Chrome DevTools MCP](https://github.com/ChromeDevTools/chrome-devtools-mcp/blob/main/docs/advanced-usage.md) · [Firefox MCP](https://github.com/mozilla/firefox-mcp#connect-to-existing-firefox) · [Browser MCP](https://browsermcp.io/docs/how-it-works)
