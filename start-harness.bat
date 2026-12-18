@echo off
rem Double-click to resume work. Usage: start-harness.bat [project-folder]
set "PROJECT=%~1"
if "%PROJECT%"=="" set "PROJECT=%CD%"
python "%~dp0harness_run.py" resume --project "%PROJECT%"
set CODE=%ERRORLEVEL%
echo Exit code %CODE%
pause
exit /b %CODE%
