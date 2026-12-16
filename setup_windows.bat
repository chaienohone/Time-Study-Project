@echo off
REM Cai dat moi truong cho skill /time-study (chay 1 lan). Can Python 3.10-3.13 (python.org, tick "Add to PATH").
cd /d "%~dp0"
where py >nul 2>nul && (set PY=py -3) || (set PY=python)
%PY% -m venv .venv || goto :err
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt || goto :err
python -m timestudy doctor || goto :err
echo.
echo === XONG. Mo thu muc nay trong Claude Code va go: /time-study D:\duong\dan\thu_muc_video ===
pause
exit /b 0
:err
echo LOI CAI DAT - xem thong bao phia tren.
pause
exit /b 1
