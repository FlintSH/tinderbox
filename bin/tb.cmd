@echo off
where py >nul 2>nul
if %ERRORLEVEL%==0 goto :use_py

where python >nul 2>nul
if %ERRORLEVEL%==0 goto :use_python

where python3 >nul 2>nul
if %ERRORLEVEL%==0 goto :use_python3

echo [err] python 3.10+ not found on PATH 1>&2
echo [hint] install with: winget install Python.Python.3.12 1>&2
exit /b 1

:use_py
py -3 "%~dp0tb" %*
exit /b

:use_python
python "%~dp0tb" %*
exit /b

:use_python3
python3 "%~dp0tb" %*
exit /b
