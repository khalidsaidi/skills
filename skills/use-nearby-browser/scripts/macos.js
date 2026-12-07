ObjC.import("AppKit");
ObjC.import("CoreGraphics");

const workspace = $.NSWorkspace.sharedWorkspace;
const foregroundPid = Number(workspace.frontmostApplication.processIdentifier);
const screens = Number($.NSScreen.screens.count);
const onScreen = $.CGWindowListCopyWindowInfo(1 | 16, 0);
const windowList = onScreen ? ObjC.castRefToObject(onScreen) : null;
const browsers = {
    "google chrome": "chrome",
    "chromium": "chromium",
    "safari": "safari",
    "firefox": "firefox",
    "microsoft edge": "edge",
    "brave browser": "brave",
    "vivaldi": "vivaldi",
    "opera": "opera",
};
const windows = [];
// Core Graphics returns a CFArray. Read its dictionaries one field at a time;
// titles may be unavailable when the caller lacks Screen Recording permission.
for (let index = 0; windowList && index < windowList.count; index++) {
    const entry = windowList.objectAtIndex(index);
    const value = key => ObjC.unwrap(entry.objectForKey(key));
    if (Number(value("kCGWindowLayer")) !== 0) continue;
    const app = value("kCGWindowOwnerName") || "";
    windows.push({
        id: "mac:" + value("kCGWindowNumber"),
        pid: Number(value("kCGWindowOwnerPID")),
        app,
        title: value("kCGWindowName") || "",
        browser: browsers[app.toLowerCase()] || null,
        workspace: screens === 1 ? "mac:visible-space" : null,
        visible: true,
    });
}
const foreground = windows.find(w => w.pid === foregroundPid);
JSON.stringify({
    foreground: foreground && foreground.pid === Number(workspace.frontmostApplication.processIdentifier)
        ? foreground.id : null,
    order: windows.map(w => w.id),
    windows,
});
