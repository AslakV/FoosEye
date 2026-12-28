@echo off
rem Starts FoosEye. The first time it installs what is needed, in the folder .venv beside this file.
cd /d "%~dp0"
set "PY=.venv\Scripts\python.exe"
fc /b requirements.txt .venv\installed.txt >nul 2>nul && goto start
echo FoosEye is getting ready. The first time takes a few minutes.
if not exist "%PY%" py -3 -m venv .venv 2>nul
if not exist "%PY%" python -m venv .venv 2>nul
if not exist "%PY%" goto nopython
"%PY%" -m pip install --quiet --upgrade pip
"%PY%" -m pip install -r requirements.txt
if errorlevel 1 goto failed
rem Links to YouTube and Facebook, and the virtual camera. FoosEye runs without them too.
for /f "usebackq" %%p in ("requirements-extra.txt") do "%PY%" -m pip install --only-binary :all: "%%p"
copy /y requirements.txt .venv\installed.txt >nul
:start
"%PY%" fooseye.py %*
if errorlevel 1 pause
exit /b

:nopython
echo Python was not found. Install it from https://www.python.org/downloads and tick "Add python.exe to PATH".
pause
exit /b 1

:failed
echo Something could not be installed. Look at the lines above, then start this file again.
pause
exit /b 1
