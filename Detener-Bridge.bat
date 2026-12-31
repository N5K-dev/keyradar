@echo off
title Detener KB+M Overlay Bridge
powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*input-bridge.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force; Write-Host ('Proceso detenido PID ' + $_.ProcessId) }"
echo Listo.
timeout /t 2 >nul
