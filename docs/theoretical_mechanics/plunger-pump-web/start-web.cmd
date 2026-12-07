@echo off
setlocal
where py >nul 2>nul
if errorlevel 1 (
    python "%~dp0serve.py"
) else (
    py -3 "%~dp0serve.py"
)
if errorlevel 1 pause
