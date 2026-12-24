@echo off
setlocal
cd /d "%~dp0..\.."
if not exist build mkdir build
cl /nologo /std:c11 /utf-8 /W4 /WX /Ifirmware\modbus firmware\modbus\rtu.c tests\modbus\test_rtu.c /Fobuild\ /Febuild\test_rtu.exe || exit /b 1
build\test_rtu.exe || exit /b 1
python -m unittest discover -s tests/modbus -v || exit /b 1
link /nologo /dll build\rtu.obj /out:build\rtu.dll /export:rtu_request /export:rtu_parse || exit /b 1
python tests\modbus\replay.py || exit /b 1
