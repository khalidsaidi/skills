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
[StructLayout(LayoutKind.Sequential)]
public struct NearbyPropertyKey { public Guid Format; public uint Index; }
[StructLayout(LayoutKind.Explicit, Size = 24)]
public struct NearbyVariant {
    [FieldOffset(0)] public ushort Type;
    [FieldOffset(8)] public IntPtr Pointer;
}
[ComImport, Guid("886d8eeb-8cf2-4446-8d02-cdba1dbdcf99"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface NearbyPropertyStore {
    [PreserveSig] int GetCount(out uint count);
    [PreserveSig] int GetAt(uint position, out NearbyPropertyKey key);
    [PreserveSig] int GetValue(ref NearbyPropertyKey key, out NearbyVariant value);
}
public static class NearbyWindows {
    public delegate bool Callback(IntPtr window, IntPtr data);
    [DllImport("user32.dll")] public static extern bool EnumWindows(Callback callback, IntPtr data);
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] public static extern IntPtr GetTopWindow(IntPtr window);
    [DllImport("user32.dll")] public static extern IntPtr GetWindow(IntPtr window, uint command);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr window);
    [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr window);
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr window, out uint pid);
    [DllImport("user32.dll")] public static extern IntPtr MonitorFromWindow(IntPtr window, uint flags);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetWindowText(IntPtr window, StringBuilder title, int size);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetClassName(IntPtr window, StringBuilder name, int size);
    [DllImport("shell32.dll")] static extern int SHGetPropertyStoreForWindow(IntPtr window, ref Guid iid, [MarshalAs(UnmanagedType.Interface)] out NearbyPropertyStore store);
    [DllImport("ole32.dll")] static extern int PropVariantClear(ref NearbyVariant value);

    static readonly NearbyDesktops Desktops = (NearbyDesktops)Activator.CreateInstance(
        Type.GetTypeFromCLSID(new Guid("aa509086-5ca9-4c25-8f95-589d3c07b48a")));

    public static string Desktop(IntPtr window) {
        Guid id;
        if (Desktops.GetWindowDesktopId(window, out id) != 0 || id == Guid.Empty) return null;
        return id.ToString("B");
    }

    public static string ShellId(IntPtr window) {
        var iid = typeof(NearbyPropertyStore).GUID;
        NearbyPropertyStore store;
        if (SHGetPropertyStoreForWindow(window, ref iid, out store) != 0) return null;
        var key = new NearbyPropertyKey { Format = new Guid("9f4c2855-9f79-4b39-a8d0-e1d42de1d5f3"), Index = 5 };
        NearbyVariant value;
        if (store.GetValue(ref key, out value) != 0) return null;
        try { return value.Type == 31 ? Marshal.PtrToStringUni(value.Pointer) : null; }
        finally { PropVariantClear(ref value); }
    }
}
'@

$desktopCatalog = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\VirtualDesktops\Desktops'
$chromeData = Join-Path $env:LOCALAPPDATA 'Google\Chrome\User Data'
$chromeExtensions = @{
    'claude-in-chrome' = 'fcoeoabgfenejglbffodgkkbkcdhcgfn'
    'chatgpt-for-chrome' = 'hehggadaopoacecdllhhajmbjkdcmajg'
}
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
    if (!$title.Length) { return $true }
    $class = [Text.StringBuilder]::new(128)
    [void][NearbyWindows]::GetClassName($handle, $class, $class.Capacity)
    $browser = $browserNames[$process.ProcessName]
    if ($browser -and ($class.ToString() -notin @('Chrome_WidgetWin_1', 'MozillaWindowClass') -or
        [NearbyWindows]::GetWindow($handle, 4) -ne [IntPtr]::Zero)) {
        $browser = $null
    }

    $profileDirectory = $null
    $extensions = @()
    $checked = @()
    if ($browser -eq 'chrome') {
        $applicationId = [NearbyWindows]::ShellId($handle)
        if ($applicationId -match '^Chrome(?:\.[A-Z0-9]+)?\.UserData\.Profile(\d+)$') { $profileDirectory = 'Profile ' + $Matches[1] }
        if ($applicationId -eq 'Chrome') { $profileDirectory = 'Default' }
        if ($profileDirectory) {
            $profilePath = Join-Path $chromeData $profileDirectory
            if (!(Test-Path -LiteralPath $profilePath -PathType Container)) {
                $profileDirectory = $null
            } else {
                $checked = @($chromeExtensions.Keys)
                $extensions = @($checked | Where-Object {
                    Test-Path -LiteralPath (Join-Path $profilePath ('Extensions\' + $chromeExtensions[$_])) -PathType Container
                })
            }
        }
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
        profile = $profileDirectory
        installed_connectors = $extensions
        checked_connectors = $checked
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
[pscustomobject]@{
    foreground = $confirmedForeground
    order = @($order.ToArray())
    windows = @($windows.ToArray())
} | ConvertTo-Json -Compress -Depth 5
