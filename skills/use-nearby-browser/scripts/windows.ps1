$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)

Add-Type @'
using System;
using System.Runtime.InteropServices;
using System.Text;

[ComImport, Guid("a5cd92ff-29be-454c-8d04-d82879fb3f1b"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface NearbyDesktops {
    [PreserveSig] int IsWindowOnCurrentVirtualDesktop(IntPtr window, out bool current);
    [PreserveSig] int GetWindowDesktopId(IntPtr window, out Guid id);
}
public static class NearbyWindows {
    public delegate bool Callback(IntPtr window, IntPtr data);
    [DllImport("user32.dll")] public static extern bool EnumWindows(Callback callback, IntPtr data);
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] public static extern IntPtr GetTopWindow(IntPtr window);
    [DllImport("user32.dll")] public static extern IntPtr GetWindow(IntPtr window, uint command);
    [DllImport("user32.dll")] public static extern IntPtr GetAncestor(IntPtr window, uint flags);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr window);
    [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr window);
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr window, out uint pid);
    [DllImport("user32.dll")] public static extern IntPtr MonitorFromWindow(IntPtr window, uint flags);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetWindowText(IntPtr window, StringBuilder title, int size);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetClassName(IntPtr window, StringBuilder name, int size);
    [DllImport("kernel32.dll")] public static extern bool FreeConsole();
    [DllImport("kernel32.dll")] public static extern bool AttachConsole(uint process);
    [DllImport("kernel32.dll")] public static extern IntPtr GetConsoleWindow();

    static readonly NearbyDesktops Desktops = (NearbyDesktops)Activator.CreateInstance(
        Type.GetTypeFromCLSID(new Guid("aa509086-5ca9-4c25-8f95-589d3c07b48a")));

    public static string Desktop(IntPtr window) {
        Guid id;
        if (Desktops.GetWindowDesktopId(window, out id) != 0 || id == Guid.Empty) return null;
        return id.ToString("B");
    }

    // The pseudoconsole HWND itself is hidden. Only its owner chain can identify Terminal.
    public static IntPtr[] ConsoleOwners(uint process) {
        FreeConsole();
        if (!AttachConsole(process)) return new IntPtr[0];
        try {
            var console = GetConsoleWindow();
            if (console == IntPtr.Zero) return new IntPtr[0];
            var owner = GetWindow(console, 4); // GW_OWNER
            return new[] { owner, GetAncestor(console, 3), GetAncestor(owner, 3) }; // GA_ROOTOWNER
        } finally {
            FreeConsole();
        }
    }
}
'@

function Get-TerminalConsoleOrigin($parentId, $parentInstance) {
    $parent = Get-Process -Id $parentId -ErrorAction SilentlyContinue
    if (!$parent -or $parent.ProcessName -ne 'wsl' -or
        $parent.StartTime.ToUniversalTime().Ticks.ToString() -ne $parentInstance) { return }
    $matches = @(foreach ($handle in ([NearbyWindows]::ConsoleOwners($parentId) | Select-Object -Unique)) {
        if ($handle -eq [IntPtr]::Zero -or ![NearbyWindows]::IsWindowVisible($handle)) { continue }
        $terminalId = [uint32]0
        [void][NearbyWindows]::GetWindowThreadProcessId($handle, [ref]$terminalId)
        $terminal = Get-Process -Id $terminalId -ErrorAction SilentlyContinue
        if (!$terminal -or $terminal.ProcessName -notin @('WindowsTerminal', 'WindowsTerminalPreview')) { continue }
        $class = [Text.StringBuilder]::new(128)
        [void][NearbyWindows]::GetClassName($handle, $class, $class.Capacity)
        if ($class.ToString() -ne 'CASCADIA_HOSTING_WINDOW_CLASS') { continue }
        $workspace = [NearbyWindows]::Desktop($handle)
        if (!$workspace) { continue }
        [pscustomobject]@{
            id = 'win:' + $handle.ToInt64()
            pid = $terminalId
            instance = $terminal.StartTime.ToUniversalTime().Ticks.ToString()
            workspace = $workspace
        }
    })
    if ($matches.Count -eq 1) { $matches[0] }
}

$consoleOrigin = $null
if ($nearbyRequest.console_origin) {
    try {
        $helper = Get-Process -Id $PID
        $parentId = (Get-CimInstance Win32_Process -Filter "ProcessId=$PID").ParentProcessId
        $parent = Get-Process -Id $parentId -ErrorAction SilentlyContinue
        if ($parent -and $parent.ProcessName -eq 'wsl' -and $parent.StartTime -le $helper.StartTime -and
            $parent.SessionId -eq $helper.SessionId) {
            $parentInstance = $parent.StartTime.ToUniversalTime().Ticks.ToString()
            $consoleOrigin = Get-TerminalConsoleOrigin $parentId $parentInstance
        }
    } catch {
        $consoleOrigin = $null
    }
}

$desktopCatalog = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\VirtualDesktops\Desktops'
$browserNames = @{
    chrome = 'chrome'; msedge = 'edge'; firefox = 'firefox'; brave = 'brave'
    vivaldi = 'vivaldi'; opera = 'opera'; chromium = 'chromium'; zen = 'zen'
}
$foreground = [NearbyWindows]::GetForegroundWindow()
$windows = [Collections.Generic.List[object]]::new()
$callback = [NearbyWindows+Callback]{
    param($handle, $data)
    if (![NearbyWindows]::IsWindowVisible($handle)) { return $true }
    $desktop = [NearbyWindows]::Desktop($handle)
    if (!$desktop) { return $true }
    $owner = [uint32]0
    [void][NearbyWindows]::GetWindowThreadProcessId($handle, [ref]$owner)
    $process = Get-Process -Id $owner -ErrorAction SilentlyContinue
    if (!$process) { return $true }
    $title = [Text.StringBuilder]::new(512)
    [void][NearbyWindows]::GetWindowText($handle, $title, $title.Capacity)
    if (!$title.Length -and $process.ProcessName -notin @('WindowsTerminal', 'WindowsTerminalPreview')) { return $true }
    $class = [Text.StringBuilder]::new(128)
    [void][NearbyWindows]::GetClassName($handle, $class, $class.Capacity)
    $browser = $browserNames[$process.ProcessName]
    if ($browser -and ($class.ToString() -notin @('Chrome_WidgetWin_1', 'MozillaWindowClass') -or
        [NearbyWindows]::GetWindow($handle, 4) -ne [IntPtr]::Zero)) {
        $browser = $null
    }

    $instance = try { $process.StartTime.ToUniversalTime().Ticks.ToString() } catch { $null }
    $desktopName = (Get-ItemProperty -LiteralPath (Join-Path $desktopCatalog $desktop) -Name Name -ErrorAction SilentlyContinue).Name
    $monitor = [NearbyWindows]::MonitorFromWindow($handle, 0)
    $windows.Add([pscustomobject]@{
        id = 'win:' + $handle.ToInt64()
        pid = $owner
        instance = $instance
        app = $process.ProcessName
        title = $title.ToString()
        browser = $browser
        workspace = $desktop
        workspace_label = $desktopName
        display = $(if ($monitor -ne [IntPtr]::Zero) { $monitor.ToInt64().ToString() })
        visible = ![NearbyWindows]::IsIconic($handle)
    })
    return $true
}
[void][NearbyWindows]::EnumWindows($callback, [IntPtr]::Zero)

# Bound the Z-order walk to the current snapshot. A missing window leaves its order unknown.
$seen = [Collections.Generic.HashSet[long]]::new()
$order = [Collections.Generic.List[string]]::new()
$handle = [NearbyWindows]::GetTopWindow([IntPtr]::Zero)
while ($handle -ne [IntPtr]::Zero -and $seen.Count -lt 1024 -and $seen.Add($handle.ToInt64())) {
    $order.Add('win:' + $handle.ToInt64())
    $handle = [NearbyWindows]::GetWindow($handle, 2)
}
$confirmedForeground = if ($foreground -ne [IntPtr]::Zero -and $foreground -eq [NearbyWindows]::GetForegroundWindow()) {
    'win:' + $foreground.ToInt64()
}
if ($consoleOrigin) {
    try {
        $currentOrigin = Get-TerminalConsoleOrigin $parentId $parentInstance
        if (!$currentOrigin -or $currentOrigin.id -ne $consoleOrigin.id -or
            $currentOrigin.pid -ne $consoleOrigin.pid -or $currentOrigin.instance -ne $consoleOrigin.instance -or
            $currentOrigin.workspace -ne $consoleOrigin.workspace) { $consoleOrigin = $null }
    } catch {
        $consoleOrigin = $null
    }
}
[pscustomobject]@{
    console_origin = $consoleOrigin
    foreground = $confirmedForeground
    order = @($order.ToArray())
    windows = @($windows.ToArray())
} | ConvertTo-Json -Compress -Depth 5
