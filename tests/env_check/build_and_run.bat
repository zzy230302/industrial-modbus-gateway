@echo off
rem Run this inside "Developer Command Prompt for VS 2022" (a plain cmd window cannot find cl).
rem Usage: cd to this folder, then type build_and_run.bat
rem This file is kept ASCII-only on purpose: cmd reads .bat files in the console code page (GBK
rem on Chinese Windows), so UTF-8 Chinese text here could be misparsed.
rem /utf-8 : the C source has UTF-8 Chinese comments; without it MSVC on a GBK system emits C4819,
rem          which /WX turns into a build error.
setlocal
cd /d "%~dp0"
if not exist build mkdir build
cl /nologo /utf-8 /W4 /WX /std:c11 /Fo"build\\" /Fe"build\env_check.exe" env_check.c
if errorlevel 1 (
    echo BUILD FAILED
    exit /b 1
)
build\env_check.exe
exit /b %errorlevel%
