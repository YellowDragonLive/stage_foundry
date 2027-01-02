@echo off
setlocal
set "REPO_ROOT=%~dp0.."
set "PY_EXE="
if defined STAGE_FOUNDRY_PYTHON (
    set "PY_EXE=%STAGE_FOUNDRY_PYTHON%"
) else if exist "%REPO_ROOT%\.venv\Scripts\python.exe" (
    set "PY_EXE=%REPO_ROOT%\.venv\Scripts\python.exe"
) else (
    for /f "delims=" %%I in ('where python 2^>nul') do (
        if not defined PY_EXE set "PY_EXE=%%I"
    )
)
if not defined PY_EXE (
    echo [ERROR] No Python interpreter found for stage-foundry. 1>&2
    echo [HINT] Set STAGE_FOUNDRY_PYTHON, create "%REPO_ROOT%\.venv", or install python on PATH. 1>&2
    exit /b 1
)
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"
if defined PYTHONPATH (
    set "PYTHONPATH=%REPO_ROOT%;%PYTHONPATH%"
) else (
    set "PYTHONPATH=%REPO_ROOT%"
)
"%PY_EXE%" -m stage_foundry %*
exit /b %ERRORLEVEL%
