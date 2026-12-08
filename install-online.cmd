@echo off
rem Online installer: downloads, verifies and installs without unzipping (works where security software blocks ZIP extraction).
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "[Net.ServicePointManager]::SecurityProtocol='Tls12'; iex ([Text.Encoding]::UTF8.GetString((New-Object Net.WebClient).DownloadData('https://github.com/sunggongoffice-tech/security-briefing/releases/latest/download/get.ps1')))"
pause
