param([string]$BundlePath)
$ErrorActionPreference = 'Stop'
if ($BundlePath) {
    $folder = Join-Path $env:LOCALAPPDATA 'IssueCollector'
    [IO.Directory]::CreateDirectory($folder) | Out-Null
    $program = Join-Path $folder '보안 브리핑.exe'
    if (!(Test-Path -LiteralPath $program) -or (Get-FileHash -LiteralPath $BundlePath).Hash -ne (Get-FileHash -LiteralPath $program).Hash) {
        $stage = Join-Path $folder ([guid]::NewGuid().ToString() + '.tmp')
        try {
            [IO.File]::Copy($BundlePath, $stage)
            if ([IO.File]::Exists($program)) {
                [IO.File]::Replace($stage, $program, [System.Management.Automation.Language.NullString]::Value)
            } else {
                [IO.File]::Move($stage, $program)
            }
        } finally {
            if ([IO.File]::Exists($stage)) { [IO.File]::Delete($stage) }
        }
    }
    $collectArgs = 'collect'
    $openArgs = 'open'
    $shortcutName = '보안 브리핑.lnk'
} else {
    $folder = $PSScriptRoot
    $program = Join-Path $folder 'python\pythonw.exe'
    $app = Join-Path $folder 'app.py'
    if (!(Test-Path -LiteralPath $program -PathType Leaf) -or !(Test-Path -LiteralPath $app -PathType Leaf)) {
        throw 'Extract the entire ZIP before running install.cmd.'
    }
    $collectArgs = '"{0}" collect' -f $app
    $openArgs = '"{0}" open' -f $app
    $shortcutName = 'Issue Collector.lnk'
}

$sid = [System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$start = (Get-Date).AddMinutes(30).ToString('yyyy-MM-ddTHH:mm:ss')
$exe = [System.Security.SecurityElement]::Escape($program)
$arguments = [System.Security.SecurityElement]::Escape($collectArgs)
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
    <ExecutionTimeLimit>PT5M</ExecutionTimeLimit>
  </Settings>
  <Actions Context="User"><Exec><Command>$exe</Command><Arguments>$arguments</Arguments></Exec></Actions>
</Task>
"@

$taskName = 'IssueCollector-' + $sid
Register-ScheduledTask -TaskName $taskName -Xml $xml -Force | Out-Null

$desktop = [Environment]::GetFolderPath('DesktopDirectory')
$shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $desktop $shortcutName))
$shortcut.TargetPath = $program
$shortcut.Arguments = $openArgs
$shortcut.WorkingDirectory = $folder
$shortcut.Save()
if (!$BundlePath) {
    $stop = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $desktop 'Issue Collector 서버 끄기.lnk'))
    $stop.TargetPath = Join-Path $folder 'Stop-Server.cmd'
    $stop.WorkingDirectory = $folder
    $stop.Save()
}

Start-ScheduledTask -TaskName $taskName
if ($BundlePath) { Start-Process -FilePath $program -ArgumentList $openArgs -WindowStyle Hidden }
Write-Host 'Installed. Open Issue Collector from your desktop.'
