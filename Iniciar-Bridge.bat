@echo off
title KB+M Pro Overlay - Input Bridge (Puerto 16899)
cd /d "%~dp0"

where python >nul 2>nul
if %errorlevel%==0 (
    python "%~dp0input-bridge.py" --port 16899
    goto :end
)

where py >nul 2>nul
if %errorlevel%==0 (
    py -3 "%~dp0input-bridge.py" --port 16899
    goto :end
)

echo.
echo [ERROR] No se encontro Python 3 en el sistema.
echo Instala Python 3 desde https://www.python.org/downloads/
echo (marca "Add Python to PATH") o usa el plugin OBS Input Overlay WS.
echo.
pause
:end
