$ErrorActionPreference = 'Stop'
$root = Join-Path $env:LOCALAPPDATA 'IssueCollector'
$sid = [System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value
try {
    $task = Get-ScheduledTask -TaskName ('IssueCollector-' + $sid) -ErrorAction SilentlyContinue
    if ($task) {
        $task | Stop-ScheduledTask
        $task | Unregister-ScheduledTask -Confirm:$false
    }
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'stop-server.ps1')
    if ($LASTEXITCODE) { throw '서버를 끄지 못했습니다.' }
    # Whatever else still runs from the install folder (a manual collect, an AI CLI) would keep files locked.
    $prefix = $root.TrimEnd('\') + '\'
    Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -and $_.ExecutablePath.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase) } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    Start-Sleep -Milliseconds 500

    $desktop = [Environment]::GetFolderPath('DesktopDirectory')
    foreach ($name in '보안 브리핑.lnk', '보안 브리핑 서버 끄기.lnk', '보안 브리핑 제거.lnk', 'Issue Collector.lnk', 'Issue Collector 서버 끄기.lnk') {
        Remove-Item -LiteralPath (Join-Path $desktop $name) -ErrorAction SilentlyContinue
    }
    if (Test-Path -LiteralPath $root) {
        Get-ChildItem -LiteralPath $root -Directory -Filter 'app-*' | Remove-Item -Recurse -Force
        Get-ChildItem -LiteralPath $root -Filter '*.tmp' | Remove-Item -Recurse -Force
        Remove-Item -LiteralPath (Join-Path $root '보안 브리핑.exe') -Force -ErrorAction SilentlyContinue
        Remove-Item -LiteralPath (Join-Path $root 'update') -Recurse -Force -ErrorAction SilentlyContinue
        $answer = Read-Host '수집한 기사·AI 브리핑 기록(issues.db)과 AI 로그인 도구(ai-tools)도 지울까요? 지우려면 y, 남기려면 Enter'
        if ($answer -eq 'y') { Remove-Item -LiteralPath $root -Recurse -Force }
    }
    # New or removed desktop shortcuts often stay invisible until a refresh: let Windows redraw the desktop and icons.
    try { Start-Process -FilePath (Join-Path $env:SystemRoot 'System32\ie4uinit.exe') -ArgumentList '-show' -WindowStyle Hidden -Wait } catch {}

    Write-Host '보안 브리핑을 제거했습니다. 재부팅하지 않아도 됩니다.'
} catch {
    Write-Host "제거하지 못했습니다. $($_.Exception.Message)"
    exit 1
}
