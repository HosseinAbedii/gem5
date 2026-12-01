@echo off
setlocal
set "labFolder=%~dp0."
set "labDistro=%GEM5_WSL_DISTRO%"
set "labAction="
if /i "%~1"=="doctor" set "labAction=doctor"
for /f "tokens=1,2 delims=\" %%A in ("%~dp0") do (
  if /i "%%A"=="wsl.localhost" set "labDistro=%%B"
  if /i "%%A"=="wsl$" set "labDistro=%%B"
)
powershell.exe -NoLogo -NoProfile -Command "$wslArgs=@(); if($env:labDistro){$wslArgs+=@('-d',$env:labDistro)}; $wslArgs+=@('--cd',$env:labFolder,'--exec','bash','./start-lab.sh'); if($env:labAction){$wslArgs+=$env:labAction}; & wsl.exe @wslArgs; exit $LASTEXITCODE"
if "%errorlevel%"=="0" exit /b 0
echo Check your WSL distribution, or run python3 lab.py from Linux.
if "%~1"=="" pause
exit /b 1

