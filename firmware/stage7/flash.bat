@echo off
setlocal
cd /d "%~dp0..\.."
echo GatewayStage7 - STM32F407ZG 1024 KiB - DAP
echo Close Keil debug and all serial monitors.
"build\dap\Scripts\python.exe" "firmware\stage7\flash.py" --program
if errorlevel 1 echo FAILED - send the complete output.
pause
