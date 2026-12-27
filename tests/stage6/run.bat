@echo off
setlocal
cd /d "%~dp0..\.."
if not exist build mkdir build
cl /nologo /std:c11 /utf-8 /W4 /WX /Itests\stage6\mock /Ifirmware\stage2 tests\stage6\test_irq.c /Fobuild\ /Febuild\irq_test.exe || exit /b 1
build\irq_test.exe || exit /b 1
python -X utf8 tests\stage6\test_logs.py || exit /b 1
