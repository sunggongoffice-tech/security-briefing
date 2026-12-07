param([ValidateRange(1,65535)][int]$Port = 8765)
$ErrorActionPreference = 'Stop'
function Get-Listener {
    Get-NetTCPConnection -State Listen -ErrorAction Stop | Where-Object { $_.LocalAddress -eq '127.0.0.1' -and $_.LocalPort -eq $Port } | Select-Object -First 1
}
try {
    $listener = Get-Listener
    if (!$listener) { Write-Host '서버가 이미 꺼져 있습니다.'; exit 0 }
    $uri = "http://127.0.0.1:$Port"
    $ping = Invoke-WebRequest "$uri/" -UseBasicParsing -TimeoutSec 5 -MaximumRedirection 0
    if ($ping.Headers['X-Issue-Collector'] -ne '1') { throw '이슈수집기 서버인지 확인할 수 없습니다.' }
    try {
        $reply = Invoke-WebRequest "$uri/shutdown" -Method Post -Headers @{Origin=$uri} -UseBasicParsing -TimeoutSec 5
        if ($reply.StatusCode -ne 204) { throw '서버가 종료 요청을 수락하지 않았습니다.' }
    } catch {
        if (!$_.Exception.Response -or [int]$_.Exception.Response.StatusCode -ne 404) { throw }
        # Earlier ZIP releases do not expose the shutdown endpoint.
        $serverProcess = Get-Process -Id $listener.OwningProcess
        # The one-file exe build installed itself here; its bootloader parent shares the path.
        $legacyExe = Join-Path $env:LOCALAPPDATA 'IssueCollector\보안 브리핑.exe'
        if ($serverProcess.Path -eq $legacyExe) {
            Get-Process | Where-Object Path -eq $legacyExe | ForEach-Object { $_.Kill(); [void]$_.WaitForExit(5000) }
        } else {
        $p = Get-CimInstance Win32_Process -Filter "ProcessId = $($serverProcess.Id)"
        if (!$p -or !$p.ExecutablePath -or $p.CommandLine -notmatch '(?i)\s"([^"]+\\app\.py)"\s+open\s*$') { throw '실행 중인 프로그램이 이슈수집기 서버인지 확인할 수 없습니다.' }
        $appFolder = Split-Path -Parent $Matches[1]
        $expected = Join-Path $appFolder 'python\pythonw.exe'
        $owner = Invoke-CimMethod -InputObject $p -MethodName GetOwnerSid
        if ($p.ExecutablePath -ne $expected -or $serverProcess.Path -ne $expected -or $owner.Sid -ne [Security.Principal.WindowsIdentity]::GetCurrent().User.Value -or (Get-Listener).OwningProcess -ne $p.ProcessId) { throw '실행 경로 또는 서버 소유자가 달라 종료하지 않았습니다.' }
        $serverProcess.Kill()
        [void]$serverProcess.WaitForExit(5000)
        }
    }
    for ($i=0; $i -lt 15; $i++) {
        if (!(Get-Listener)) { Write-Host '이슈수집기 서버를 종료했습니다.'; exit 0 }
        Start-Sleep -Milliseconds 250
    }
    throw '서버가 아직 실행 중입니다.'
} catch {
    Write-Host "종료하지 못했습니다. $($_.Exception.Message)"
    exit 1
}
