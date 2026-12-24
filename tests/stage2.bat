@echo off
setlocal
cd /d "%~dp0.."
if not exist build mkdir build
cl /nologo /std:c11 /utf-8 /W4 /WX /D_CRT_SECURE_NO_WARNINGS /Ifirmware\modbus tests\stage2_host.c firmware\modbus\rtu.c /Fobuild\ /Febuild\stage2_host.exe || exit /b 1
python tests\stage2_replay.py || exit /b 1
