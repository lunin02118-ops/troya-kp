@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "TROYA_KP_MODE=demo"
if not exist ".venv\Scripts\python.exe" (
    echo Run install.cmd first.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" -B base.py --demo || goto fail
".venv\Scripts\python.exe" -B app.pyw %* || goto fail
exit /b 0
:fail
echo See README.md and docs/usage.md
pause
exit /b 1
