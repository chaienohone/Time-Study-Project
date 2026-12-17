@echo off
setlocal EnableExtensions
REM Cai dat moi truong cho skill /time-study (chay 1 lan). Can Python 3.11-3.15 (python.org, tick "Add to PATH").
cd /d "%~dp0"
where py >nul 2>nul && (set "PY=py -3") || (set "PY=python")
if not exist ".venv\Scripts\python.exe" (
  %PY% -m venv .venv || goto :err
)
set "VPY=.venv\Scripts\python.exe"
"%VPY%" --version

REM 1) Goi cai OFFLINE: neu co thu muc wheels\ (giai nen tu TimeStudy_offline_wheels.zip)
if exist "wheels\" (
  echo === Cai dat OFFLINE tu thu muc wheels ===
  "%VPY%" -m pip install --no-index --find-links wheels -r requirements.txt || goto :err
  goto :check
)

REM 2) Cai ONLINE, tu dung proxy cua Windows neu co (pip khong tu doc proxy cua Windows)
set "PIPX="
set "PXEN="
for /f "tokens=1,2,*" %%a in ('reg query "HKCU\Software\Microsoft\Windows\CurrentVersion\Internet Settings" /v ProxyEnable 2^>nul ^| find "0x1"') do set "PXEN=1"
if defined PXEN for /f "tokens=1,2,*" %%a in ('reg query "HKCU\Software\Microsoft\Windows\CurrentVersion\Internet Settings" /v ProxyServer 2^>nul ^| find "ProxyServer"') do set "PXY=%%c"
if defined PXY (
  echo %PXY% | find "=" >nul || set "PIPX=--proxy http://%PXY%"
)
if defined PIPX echo === Dung proxy cua Windows: %PXY% ===
"%VPY%" -m pip install %PIPX% --retries 2 --timeout 30 -r requirements.txt || goto :neterr

:check
"%VPY%" -m timestudy doctor || goto :err
echo.
echo === XONG. Mo thu muc nay trong Claude Code va go: /time-study D:\duong\dan\thu_muc_video ===
pause
exit /b 0

:neterr
echo.
echo ================= KHONG TAI DUOC THU VIEN (mang chan pypi.org) =================
echo Cach 1 (de nhat): giai nen TimeStudy_offline_wheels.zip vao thu muc nay
echo         (phai co thu muc "wheels" canh file setup_windows.bat), roi chay lai file nay.
echo Cach 2: thu mang khac (vd. phat WiFi tu dien thoai) roi chay lai.
echo Cach 3: hoi IT dia chi proxy, roi chay:  set HTTPS_PROXY=http://dia_chi:cong  ^&^& setup_windows.bat
echo ==================================================================================
pause
exit /b 1

:err
echo LOI CAI DAT - xem thong bao phia tren.
pause
exit /b 1
