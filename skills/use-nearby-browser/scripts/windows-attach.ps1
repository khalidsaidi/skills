$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)

Add-Type @'
using System;
using System.Net.WebSockets;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;

[ComImport, Guid("a5cd92ff-29be-454c-8d04-d82879fb3f1b"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface NearbyAttachDesktops {
    [PreserveSig] int IsWindowOnCurrentVirtualDesktop(IntPtr h, out bool current);
    [PreserveSig] int GetWindowDesktopId(IntPtr h, out Guid id);
}
public static class NearbyAttach {
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
    [DllImport("shell32.dll", CharSet = CharSet.Unicode)]
    static extern IntPtr CommandLineToArgvW(string command, out int count);
    [DllImport("kernel32.dll")] static extern IntPtr LocalFree(IntPtr pointer);

    public static string Desktop(IntPtr h) {
        var manager = (NearbyAttachDesktops)Activator.CreateInstance(
            Type.GetTypeFromCLSID(new Guid("aa509086-5ca9-4c25-8f95-589d3c07b48a")));
        Guid id;
        return manager.GetWindowDesktopId(h, out id) == 0 ? id.ToString("B") : null;
    }

    public static string[] Args(string command) {
        int count;
        IntPtr pointer = CommandLineToArgvW(command, out count);
        if (pointer == IntPtr.Zero) return new string[0];
        try {
            var args = new string[count];
            for (int i = 0; i < count; i++)
                args[i] = Marshal.PtrToStringUni(Marshal.ReadIntPtr(pointer, i * IntPtr.Size));
            return args;
        } finally { LocalFree(pointer); }
    }

    public static string Version(string endpoint) {
        using (var socket = new ClientWebSocket())
        using (var deadline = new CancellationTokenSource(22000)) {
            socket.Options.Proxy = null;
            bool connected = false;
            try {
                socket.ConnectAsync(new Uri(endpoint), deadline.Token).GetAwaiter().GetResult();
                connected = true;
                var message = Encoding.UTF8.GetBytes("{\"id\":1,\"method\":\"Browser.getVersion\"}");
                socket.SendAsync(new ArraySegment<byte>(message), WebSocketMessageType.Text, true, deadline.Token)
                    .GetAwaiter().GetResult();
                var buffer = new byte[65536];
                WebSocketReceiveResult frame;
                using (var reply = new System.IO.MemoryStream()) {
                    do {
                        frame = socket.ReceiveAsync(new ArraySegment<byte>(buffer), deadline.Token).GetAwaiter().GetResult();
                        if (frame.MessageType != WebSocketMessageType.Text || reply.Length + frame.Count > buffer.Length)
                            return "";
                        reply.Write(buffer, 0, frame.Count);
                    } while (!frame.EndOfMessage);
                    return Encoding.UTF8.GetString(reply.ToArray());
                }
            } catch (Exception) {
                return deadline.IsCancellationRequested ? (connected ? "response-timeout" : "timeout") : "";
            }
        }
    }
}
'@

$handle = [IntPtr][long]$nearbyRequest.handle
$ownerId = [uint32]0
[void][NearbyAttach]::GetWindowThreadProcessId($handle, [ref]$ownerId)
$process = Get-Process -Id $ownerId
if ($process.ProcessName -ne 'chrome' -or $ownerId -ne $nearbyRequest.pid -or
    $process.StartTime.ToUniversalTime().Ticks.ToString() -ne $nearbyRequest.instance -or
    [NearbyAttach]::Desktop($handle) -ne $nearbyRequest.workspace) {
    throw 'The selected Chrome window changed.'
}

function Get-ChromeUIA {
    Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
    $root = [System.Windows.Automation.AutomationElement]::FromHandle($handle)
    $scope = [System.Windows.Automation.TreeScope]::Descendants
    $element = [System.Windows.Automation.AutomationElement]
    $type = [System.Windows.Automation.ControlType]
    $condition = [System.Windows.Automation.AndCondition]::new(
        [System.Windows.Automation.PropertyCondition]::new($element::ControlTypeProperty, $type::TabItem),
        [System.Windows.Automation.PropertyCondition]::new($element::AutomationIdProperty, 'view_20'))
    $tabs = @(foreach ($tab in $root.FindAll($scope, $condition)) {
        $selection = $null
        if ($tab.TryGetCurrentPattern([System.Windows.Automation.SelectionItemPattern]::Pattern, [ref]$selection) -and
            $selection.Current.IsSelected) { $tab }
    })
    if ($tabs.Count -ne 1) { throw 'The Chrome tab strip did not expose one selected tab.' }
    @{
        root = $root
        tab = 'uia-tab:' + ($tabs[0].GetRuntimeId() -join '.')
        connection = 'uia:' + $ownerId + ':' + $nearbyRequest.instance + ':' + $handle.ToInt64()
    }
}

if ($nearbyRequest.read_tab) {
    $uia = Get-ChromeUIA
    if ($uia.tab -ne $nearbyRequest.read_tab -or $uia.connection -ne $nearbyRequest.connection) {
        throw 'The selected Chrome tab changed before the read.'
    }
    $element = [System.Windows.Automation.AutomationElement]
    $scope = [System.Windows.Automation.TreeScope]::Descendants
    $condition = [System.Windows.Automation.AndCondition]::new(
        [System.Windows.Automation.PropertyCondition]::new($element::ControlTypeProperty, [System.Windows.Automation.ControlType]::Document),
        [System.Windows.Automation.PropertyCondition]::new($element::AutomationIdProperty, 'RootWebArea'))
    $walker = [System.Windows.Automation.TreeWalker]::RawViewWalker
    $documents = @(foreach ($document in $uia.root.FindAll($scope, $condition)) {
        if ($document.Current.IsOffscreen) { continue }
        $ancestor = $walker.GetParent($document)
        # Chromium's main contents views exclude browser side panels and nested web documents.
        for ($depth = 0; $ancestor -and $depth -lt 16; $depth++) {
            if ($ancestor.Current.ControlType -eq [System.Windows.Automation.ControlType]::Document) { break }
            if ($ancestor.Current.ClassName -in @('ContentsWebView', 'MultiContentsView') -or
                $ancestor.Current.AutomationId -eq 'view_1034') {
                $document
                break
            }
            $ancestor = $walker.GetParent($ancestor)
        }
    })
    if ($documents.Count -ne 1) {
        throw 'UI Automation could not isolate one visible Chrome document. Select the tab and close any competing browser pane.'
    }
    $pattern = $null
    if ($documents[0].TryGetCurrentPattern([System.Windows.Automation.TextPattern]::Pattern, [ref]$pattern)) {
        $content = $pattern.DocumentRange.GetText(12000)
    } else {
        $condition = [System.Windows.Automation.PropertyCondition]::new($element::ControlTypeProperty, [System.Windows.Automation.ControlType]::Text)
        $content = ($documents[0].FindAll($scope, $condition) | Where-Object { !$_.Current.IsOffscreen } |
            Select-Object -First 150 | ForEach-Object { $_.Current.Name }) -join "`n"
        $content = $content.Substring(0, [Math]::Min(12000, $content.Length))
    }
    if ((Get-ChromeUIA).tab -ne $uia.tab) { throw 'The selected Chrome tab changed during the read.' }
    [pscustomobject]@{status='read'; tab=$uia.tab; text=$content} | ConvertTo-Json -Compress
    return
}

$running = Get-CimInstance Win32_Process -Filter "ProcessId = $ownerId"
$arguments = [NearbyAttach]::Args($running.CommandLine)
function Get-ChromeSwitch($flag) {
    for ($i = 1; $i -lt $arguments.Count; $i++) {
        if ($arguments[$i].StartsWith("$flag=")) { return $arguments[$i].Substring($flag.Length + 1) }
        if ($arguments[$i] -eq $flag -and $i + 1 -lt $arguments.Count) { return $arguments[$i + 1] }
    }
}
$dataRoot = Get-ChromeSwitch '--user-data-dir'
$channel = $null
if ($running.ExecutablePath -match '\\Google\\(Chrome|Chrome Beta|Chrome Dev|Chrome SxS)\\Application\\chrome\.exe$') {
    $channel = @{Chrome='chrome'; 'Chrome Beta'='chrome-beta'; 'Chrome Dev'='chrome-dev'; 'Chrome SxS'='chrome-canary'}[$Matches[1]]
    if (!$dataRoot) { $dataRoot = Join-Path $env:LOCALAPPDATA ("Google\" + $Matches[1] + '\User Data') }
}
# Chrome's mandatory directory policy takes precedence over its launch switch.
foreach ($policy in @('HKLM:\Software\Policies\Google\Chrome',
                     'HKCU:\Software\Policies\Google\Chrome')) {
    $override = (Get-ItemProperty -LiteralPath $policy -Name UserDataDir -ErrorAction SilentlyContinue).UserDataDir
    if ($override) {
        $dataRoot = $override.Replace('${local_app_data}', $env:LOCALAPPDATA)
        break
    }
}
$absolutePath = '^([A-Za-z]:[\\/]|\\\\[^\\]+\\[^\\]+)'
if ($dataRoot -and ($dataRoot -notmatch $absolutePath -or $dataRoot -match '\$\{')) { $dataRoot = $null }
if ($dataRoot) { $dataRoot = [IO.Path]::GetFullPath($dataRoot).TrimEnd('\') }
$profile = $null
if ($dataRoot -and $nearbyRequest.profile_path -match $absolutePath) {
    $observedPath = [IO.Path]::GetFullPath($nearbyRequest.profile_path).TrimEnd('\')
    if ([IO.Path]::GetDirectoryName($observedPath) -eq $dataRoot -and
        (Test-Path -LiteralPath $observedPath -PathType Container)) { $profile = $observedPath }
}
$extension = if ($profile) {
    if (Test-Path -LiteralPath (Join-Path $profile 'Extensions\mmlmfjhmonkocbjadbfplnigmagldckm')) {
        'installed-attachment-unverified'
    } else { 'not-found-in-observed-profile' }
} else { 'profile-path-unverified' }

function Get-ChromeCDP {
    if (!$dataRoot) { return @{status='user-data-directory-unverified'} }
    $path = '/devtools/browser'
    $configuredPort = Get-ChromeSwitch '--remote-debugging-port'
    $port = 0
    if ($configuredPort -match '^\d{1,5}$') { $port = [int]$configuredPort }
    $file = Get-Item -LiteralPath (Join-Path $dataRoot 'DevToolsActivePort') -ErrorAction SilentlyContinue
    if ($file -and $file.LastWriteTimeUtc -lt $process.StartTime.ToUniversalTime()) {
        if (!$port) { return @{status='stale-devtools-active-port'} }
        $file = $null
    }
    if ($file) {
        $lines = @(Get-Content -LiteralPath $file.FullName -TotalCount 2)
        if (!$lines -or $lines[0] -notmatch '^\d{1,5}$' -or
            ($lines.Count -gt 1 -and $lines[1] -notmatch '^/devtools/browser(/[A-Za-z0-9_-]+)?$')) {
            return @{status='invalid-devtools-active-port'}
        }
        if ($port -and $port -ne [int]$lines[0]) { return @{status='conflicting-devtools-port'} }
        $port = [int]$lines[0]
        if ($lines.Count -gt 1) { $path = $lines[1] }
    }
    if ($port -lt 1 -or $port -gt 65535) { return @{status='no-current-devtools-endpoint'} }
    $listeners = @(Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue |
        Where-Object { $_.LocalAddress -in @('127.0.0.1','0.0.0.0','::1','::') })
    $selected = @($listeners | Where-Object OwningProcess -eq $ownerId)
    if (!$selected) { return @{status='devtools-listener-not-owned-by-selected-chrome'} }
    if ($listeners.Count -ne $selected.Count) { return @{status='conflicting-devtools-listener'} }
    $address = if ($selected.LocalAddress -match '127\.0\.0\.1|0\.0\.0\.0') { '127.0.0.1' } else { '[::1]' }
    $authority = "${address}:${port}"
    $httpStatus = $null
    try {
        $response = Invoke-WebRequest -Uri "http://$authority/json/version" -UseBasicParsing -MaximumRedirection 0 -TimeoutSec 2
        $httpStatus = [int]$response.StatusCode
        $reported = [uri](($response.Content | ConvertFrom-Json).webSocketDebuggerUrl)
        if ($reported.Scheme -ne 'ws' -or !$reported.IsLoopback -or $reported.Port -ne $port -or
            $reported.PathAndQuery -notmatch '^/devtools/browser(/[A-Za-z0-9_-]+)?$' -or
            ($file -and $path -ne '/devtools/browser' -and $path -ne $reported.AbsolutePath)) {
            return @{status='conflicting-devtools-websocket'; http_status=$httpStatus}
        }
        $path = $reported.AbsolutePath
    } catch {
        if ($_.Exception.Response) { $httpStatus = [int]$_.Exception.Response.StatusCode }
    }
    $endpoint = "ws://$authority$path"
    $reply = [NearbyAttach]::Version($endpoint)
    if ($reply -eq 'timeout') { return @{status='websocket-timeout-or-approval-pending'; http_status=$httpStatus} }
    if ($reply -eq 'response-timeout') { return @{status='cdp-response-timeout'; http_status=$httpStatus} }
    $version = if ($reply) { $reply | ConvertFrom-Json }
    if (!$version -or $version.id -ne 1 -or !$version.result.product) {
        return @{status='websocket-not-verified'; http_status=$httpStatus}
    }
    return @{status='windows-websocket-verified'; http_status=$httpStatus; endpoint=$endpoint}
}

function Test-PlaywrightRelay($endpoint) {
    if (!$endpoint) { return 'no-live-relay-supplied' }
    if ($endpoint -notmatch '^ws://(127\.0\.0\.1|\[::1\]):(\d{1,5})/extension/[A-Za-z0-9_-]+$') {
        return 'invalid-loopback-relay'
    }
    $port = [int]$Matches[2]
    if ($port -lt 1 -or $port -gt 65535) { return 'invalid-loopback-relay' }
    $address = $Matches[1].Trim('[', ']')
    $client = [Net.Sockets.TcpClient]::new()
    try {
        $connecting = $client.ConnectAsync($address, $port)
        if ($connecting.Wait(1200) -and $client.Connected) { return 'windows-relay-reachable-attachment-unverified' }
        return 'windows-relay-unreachable'
    } catch {
        return 'windows-relay-unreachable'
    } finally { $client.Dispose() }
}

$uiaBinding = $null
if (!$nearbyRequest.probe_cdp) {
    try {
        $uia = Get-ChromeUIA
        $nativeId = 'win:' + $handle.ToInt64()
        $uiaBinding = @{
            connector='windows-uia'; window=$nativeId; connector_window=$nativeId; tab=$uia.tab
            connection=$uia.connection; readiness='ready'; method='connector'; mode='existing'
        }
    } catch {}
}
$diagnostics = if ($nearbyRequest.probe_cdp) {
    try { Get-ChromeCDP } catch { @{status='cdp-probe-failed'} }
} else { @{status='not-probed'} }
[pscustomobject]@{
    transport = 'windows'
    executable = $running.ExecutablePath
    user_data_directory = $dataRoot
    channel = $channel
    observed_profile_path = $profile
    playwright_extension = $extension
    playwright_relay = Test-PlaywrightRelay $nearbyRequest.relay
    cdp = $diagnostics
    uia_binding = $uiaBinding
    uia_status = $(if ($uiaBinding) { 'selected-tab-identified' } elseif ($nearbyRequest.probe_cdp) { 'not-probed' } else { 'selected-tab-unavailable' })
} | ConvertTo-Json -Compress -Depth 5
