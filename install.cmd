@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not exist ".venv\Scripts\python.exe" (
    py -3.11 -m venv .venv || goto fail
)
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt || goto fail
".venv\Scripts\python.exe" -c "import tkinter, pythoncom, win32cred, reportlab, base" || goto fail
echo Installation complete. Run demo.cmd.
exit /b 0
:fail
echo Installation failed. See README.md. Python 3.11 with py launcher and Tk is required.
pause
exit /b 1
