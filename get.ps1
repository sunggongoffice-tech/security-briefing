# 보안 이슈 수집기 온라인 설치: 압축 프로그램(탐색기)을 거치지 않고 설치 폴더에 바로 풀고, 쓴 파일을 다시 읽어 검증한다.
# 사용: PowerShell 창에 아래 한 줄을 붙여 넣는다 (릴리스 페이지에 안내).
#   [Net.ServicePointManager]::SecurityProtocol='Tls12'; iex ([Text.Encoding]::UTF8.GetString((New-Object Net.WebClient).DownloadData('https://github.com/sunggongoffice-tech/security-briefing/releases/latest/download/get.ps1')))
& {
    $ErrorActionPreference = 'Stop'
    $repo = 'https://github.com/sunggongoffice-tech/security-briefing/releases/'
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    $web = New-Object Net.WebClient
    $sha = [Security.Cryptography.SHA256]::Create()
    function Get-Hash([byte[]]$bytes) { -join ($sha.ComputeHash($bytes) | ForEach-Object { $_.ToString('x2') }) }

    try {
        Write-Host '최신 버전 정보를 확인합니다...'
        $latest = [Text.Encoding]::UTF8.GetString($web.DownloadData($repo + 'latest/download/latest.json')) | ConvertFrom-Json
        if (-not $latest.url.StartsWith($repo + 'download/')) { throw '업데이트 주소가 올바르지 않습니다.' }
        Write-Host "보안 이슈 수집기 $($latest.version) 를 내려받습니다..."
        $zipBytes = $web.DownloadData($latest.url)
        if ((Get-Hash $zipBytes) -ne $latest.sha256.ToLower()) { throw '내려받은 파일의 해시가 맞지 않습니다. 잠시 후 다시 시도하세요.' }

        $root = Join-Path $env:LOCALAPPDATA 'IssueCollector'
        $final = Join-Path $root ('app-' + $latest.version)
        # Unpack and verify beside the install first, so a failure never breaks a working copy.
        $folder = $final + '.tmp'
        if (Test-Path -LiteralPath $folder) { Remove-Item -LiteralPath $folder -Recurse -Force }
        [IO.Directory]::CreateDirectory($folder) | Out-Null

        Add-Type -AssemblyName System.IO.Compression
        $zip = New-Object IO.Compression.ZipArchive((New-Object IO.MemoryStream(, $zipBytes)), [IO.Compression.ZipArchiveMode]::Read)
        $base = [IO.Path]::GetFullPath($folder).TrimEnd('\') + '\'
        foreach ($entry in $zip.Entries) {
            $relative = $entry.FullName -replace '^[^/]+/', ''
            if (-not $relative -or $relative.EndsWith('/')) { continue }
            $target = [IO.Path]::GetFullPath((Join-Path $folder $relative))
            if (-not $target.StartsWith($base, [StringComparison]::OrdinalIgnoreCase)) { throw "잘못된 파일 경로: $relative" }
            [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($target)) | Out-Null
            $in = $entry.Open(); $out = [IO.File]::Create($target)
            try { $in.CopyTo($out) } finally { $out.Dispose(); $in.Dispose() }
        }
        $zip.Dispose()

        Write-Host '설치한 파일을 하나씩 다시 읽어 확인합니다...'
        $manifest = [IO.File]::ReadAllText((Join-Path $folder 'MANIFEST.json'), [Text.Encoding]::UTF8) | ConvertFrom-Json
        $changed = @()
        foreach ($item in $manifest.PSObject.Properties) {
            $path = Join-Path $folder $item.Name
            try { if ((Get-Hash ([IO.File]::ReadAllBytes($path))) -ne $item.Value) { $changed += $item.Name } }
            catch { $changed += $item.Name }
        }
        if ($changed.Count) {
            Write-Host ''
            Write-Host '회사 보안 프로그램이 아래 파일을 바꾸거나 막았습니다. 보안 담당자에게 이 폴더의 예외 등록을 요청하세요.' -ForegroundColor Yellow
            Write-Host "  폴더: $root"
            $changed | ForEach-Object { Write-Host "  - $_" }
            Remove-Item -LiteralPath $folder -Recurse -Force -ErrorAction SilentlyContinue
            return
        }

        if (Test-Path -LiteralPath $final) {
            # Same version already installed (reinstall): stop it so its folder can be replaced.
            $stop = Join-Path $final 'stop-server.ps1'
            if (Test-Path -LiteralPath $stop) { & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $stop | Out-Null }
            Get-ScheduledTask -TaskName 'IssueCollector-*' -ErrorAction SilentlyContinue | Stop-ScheduledTask
            Remove-Item -LiteralPath $final -Recurse -Force
        }
        Rename-Item -LiteralPath $folder -NewName (Split-Path -Leaf $final)  # same disk: a rename, not a copy
        Write-Host '확인 완료. 설치를 마무리합니다...'
        & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $final 'install.ps1')
    } catch {
        Write-Host "설치하지 못했습니다. $($_.Exception.Message)" -ForegroundColor Red
    }
}
