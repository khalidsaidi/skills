---
name: use-nearby-browser
description: Find and use the existing browser window closest to the user's working session. Use before connecting a browser extension or bridge, or before reusing a connection for work in an open tab or signed-in browser.
---

# Use the nearby browser

Use the existing browser in the requesting agent's workspace. Preserve any browser, connector or tab the user explicitly chose.

1. **Snapshot.** Run `python3 /absolute/path/to/use-nearby-browser/scripts/resolve.py snapshot` from the interactive environment. WSL2 resolves the requesting terminal's native console owner and virtual desktop automatically when available. Pass `--workspace` or `--origin` when the user or launcher supplied verified evidence for this request. Keep that evidence when focus changes. A folder name, retitled terminal, foreground app or terminal environment marker alone identifies no workspace.
2. **Resolve.** Pass the snapshot, explicit constraints and observed connector metadata to `resolve` on stdin. Reuse an attached session only when it matches the request. For Windows Chrome, including WSL, follow the [Windows attachment guide](references/windows-attachment.md). It checks the selected running Chrome configuration and uses Playwright extension, current Chrome CDP, then Windows UI Automation, subject to the user's connector choice.
3. **Verify.** Before any page read, navigation or interaction, run `verify` with the unchanged decision and fresh connector window, tab and connection identities. The [handoff reference](references/connectors.md) gives the JSON fields. The preflight may inspect desktop and connector metadata. On reconnect or a changed binding, verify again. If the exact binding is unavailable, ask the user to choose the tab once in the native picker and verify the resulting IDs. If those IDs remain unavailable, stop at the handoff.

Use public connector APIs and native consent. Keep the chosen browser, desktop, profile, and unrelated sessions intact. In WSL, use the Windows Chrome process and Windows-side transport evidence. Treat window titles, browser names, profile labels and PIDs as metadata. They cannot establish a tab binding by themselves.
