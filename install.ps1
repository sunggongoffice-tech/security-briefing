param([switch]$Update, [int]$WaitPid)
$ErrorActionPreference = 'Stop'
$source = $PSScriptRoot
foreach ($file in 'python\pythonw.exe', 'app.py', 'VERSION') {
    if (!(Test-Path -LiteralPath (Join-Path $source $file) -PathType Leaf)) { throw 'ZIP 압축을 모두 푼 뒤 install.cmd를 실행하세요.' }
}
$root = Join-Path $env:LOCALAPPDATA 'IssueCollector'
$version = (Get-Content -LiteralPath (Join-Path $source 'VERSION') -Raw).Trim()
$folder = Join-Path $root "app-$version"
$sid = [System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$taskName = 'IssueCollector-' + $sid

# The updater launches us from the collect run it belongs to: let that run finish first.
if ($WaitPid) { try { Wait-Process -Id $WaitPid -Timeout 300 -ErrorAction Stop } catch {} }
if (!$Update) { Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue | Stop-ScheduledTask }

# Free the older version's files: stop its web server (any earlier release, ZIP or exe).
$serverWasRunning = [bool](Get-NetTCPConnection -State Listen -LocalPort 8765 -ErrorAction SilentlyContinue | Where-Object LocalAddress -eq '127.0.0.1')
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $source 'stop-server.ps1')
if ($LASTEXITCODE) { throw '실행 중인 이전 버전 서버를 끄지 못했습니다.' }

# Each version lives in its own folder, so nothing in use is ever overwritten.
if ([IO.Path]::GetFullPath($source).TrimEnd('\') -ne [IO.Path]::GetFullPath($folder).TrimEnd('\')) {
    & robocopy.exe $source $folder /E /NFL /NDL /NJH /NJS /NP /R:2 /W:1 | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "프로그램 파일을 복사하지 못했습니다. (robocopy $LASTEXITCODE)" }
}
$program = Join-Path $folder 'python\pythonw.exe'
$app = Join-Path $folder 'app.py'

$start = (Get-Date).AddMinutes(30).ToString('yyyy-MM-ddTHH:mm:ss')
$exe = [System.Security.SecurityElement]::Escape($program)
$arguments = [System.Security.SecurityElement]::Escape(('"{0}" collect' -f $app))
$xml = @"
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <Triggers>
    <TimeTrigger>
      <Repetition><Interval>PT30M</Interval></Repetition>
      <StartBoundary>$start</StartBoundary>
    </TimeTrigger>
    <LogonTrigger><UserId>$sid</UserId></LogonTrigger>
  </Triggers>
  <Principals>
    <Principal id="User"><UserId>$sid</UserId><LogonType>InteractiveToken</LogonType><RunLevel>LeastPrivilege</RunLevel></Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <StartWhenAvailable>true</StartWhenAvailable>
    <ExecutionTimeLimit>PT10M</ExecutionTimeLimit>
  </Settings>
  <Actions Context="User"><Exec><Command>$exe</Command><Arguments>$arguments</Arguments></Exec></Actions>
</Task>
"@
Register-ScheduledTask -TaskName $taskName -Xml $xml -Force | Out-Null

$desktop = [Environment]::GetFolderPath('DesktopDirectory')
foreach ($old in 'Issue Collector.lnk', 'Issue Collector 서버 끄기.lnk') {
    Remove-Item -LiteralPath (Join-Path $desktop $old) -ErrorAction SilentlyContinue
}
$shell = New-Object -ComObject WScript.Shell
foreach ($link in @(
    @('보안 브리핑.lnk', $program, ('"{0}" open' -f $app)),
    @('보안 브리핑 서버 끄기.lnk', (Join-Path $folder 'Stop-Server.cmd'), ''),
    @('보안 브리핑 제거.lnk', (Join-Path $folder '제거.cmd'), '')
)) {
    $shortcut = $shell.CreateShortcut((Join-Path $desktop $link[0]))
    $shortcut.TargetPath = $link[1]
    $shortcut.Arguments = $link[2]
    $shortcut.WorkingDirectory = $folder
    if ($link[0] -eq '보안 브리핑.lnk') { $shortcut.IconLocation = (Join-Path $folder 'static\app.ico') + ',0' }
    $shortcut.Save()
}

# New or removed desktop shortcuts often stay invisible until a refresh: let Windows redraw the desktop and icons.
try { Start-Process -FilePath (Join-Path $env:SystemRoot 'System32\ie4uinit.exe') -ArgumentList '-show' -WindowStyle Hidden -Wait } catch {}

# Older versions: earlier app-* folders and the one-file exe build. Anything still locked goes next time.
Get-ChildItem -LiteralPath $root -Directory -Filter 'app-*' | Where-Object FullName -ne $folder |
    ForEach-Object { Remove-Item -LiteralPath $_.FullName -Recurse -Force -ErrorAction SilentlyContinue }
Remove-Item -LiteralPath (Join-Path $root '보안 브리핑.exe') -Force -ErrorAction SilentlyContinue

if ($Update) {
    if ($serverWasRunning) { Start-Process -FilePath $program -ArgumentList ('"{0}" serve' -f $app) -WorkingDirectory $folder }
} else {
    Start-ScheduledTask -TaskName $taskName
    # Start inside the install folder: an inherited working directory would lock the unzipped folder.
    Start-Process -FilePath $program -ArgumentList ('"{0}" open' -f $app) -WorkingDirectory $folder
    $copied = [IO.Path]::GetFullPath($source).TrimEnd('') -ne [IO.Path]::GetFullPath($folder).TrimEnd('')
    Write-Host ("보안 브리핑 $version 설치를 마쳤습니다." + $(if ($copied) { ' 압축을 푼 폴더는 이제 지워도 됩니다.' } else { '' }))
}
