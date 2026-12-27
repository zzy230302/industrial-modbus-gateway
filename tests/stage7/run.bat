@echo off
setlocal
cd /d "%~dp0..\.."
if not exist build mkdir build
cl /nologo /std:c11 /utf-8 /W4 /WX /Ifirmware\modbus /Ifirmware\acq /Ifirmware\stage7 firmware\stage7\mbtcp.c tests\stage7\test_mbtcp.c /Fobuild\ /Febuild\test_mbtcp.exe || exit /b 1
build\test_mbtcp.exe || exit /b 1
python tests\stage7\test_client.py || exit /b 1
