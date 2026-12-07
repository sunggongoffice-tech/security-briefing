@echo off
set "T=%TEMP%\IssueCollector-uninstall"
mkdir "%T%" 2>nul
copy /y "%~dp0uninstall.ps1" "%T%\" >nul
copy /y "%~dp0stop-server.ps1" "%T%\" >nul
cd /d "%T%"
rem One line: this .cmd is deleted while PowerShell runs, so cmd must not read further.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%T%\uninstall.ps1" & pause & exit /b
