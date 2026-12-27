@echo off
setlocal
cd /d "%~dp0..\.."
if not exist build mkdir build
cl /nologo /std:c11 /utf-8 /W4 /WX /D_CRT_SECURE_NO_WARNINGS /Ifirmware\modbus /Ifirmware\stage2 /Ifirmware\acq tests\stage3\host.c firmware\modbus\rtu.c firmware\acq\poll.c /Fobuild\ /Febuild\stage3_host.exe || exit /b 1
python -X utf8 tests\stage3\test_poll.py || exit /b 1
