@echo off
setlocal
cd /d "%~dp0"
if /I not "%~d0"=="G:" (
 echo Extract this folder to drive G: first.
 goto fail
)
if not exist cache mkdir cache
set "TEMP=%CD%\cache"
set "TMP=%TEMP%"
set "PIP_CACHE_DIR=%TEMP%\pip"
set "HF_HOME=%TEMP%\hf"
set "NUMBA_CACHE_DIR=%TEMP%\numba"
set "XDG_CACHE_HOME=%TEMP%\xdg"
set "MPLCONFIGDIR=%TEMP%\mpl"
set "PYTHONNOUSERSITE=1"
set "PIP_DISABLE_PIP_VERSION_CHECK=1"
set "PIP_DEFAULT_TIMEOUT=180"
set "PIP_RETRIES=6"
set "P=.venv\Scripts\python.exe"
if not exist models\chordnet.onnx goto fail
if exist "%P%" goto install
echo [1/3] Preparing isolated Python environment on G:
if exist G:\conda_envs\chordmate\python.exe (
 set "PATH=G:\conda_envs\chordmate\Library\bin;%PATH%"
 G:\conda_envs\chordmate\python.exe -m venv .venv
) else (
 py -3.11 -m venv .venv
)
if errorlevel 1 goto fail
:install
if exist G:\conda_envs\chordmate\Library\bin set "PATH=G:\conda_envs\chordmate\Library\bin;%PATH%"
if exist .venv\ready3 goto launch
echo [2/3] Installing dependencies. Please keep this window open.
"%P%" -m pip install -r requirements.txt --prefer-binary
if errorlevel 1 (
 echo Retrying with Tsinghua PyPI mirror...
 "%P%" -m pip install -r requirements.txt --prefer-binary -i https://pypi.tuna.tsinghua.edu.cn/simple
)
if errorlevel 1 goto fail
"%P%" -c "import server,librosa,neural; neural.session()"
if errorlevel 1 goto fail
echo OK>.venv\ready3
:launch
echo [3/3] Opening http://127.0.0.1:8766
"%P%" launch.py
if errorlevel 1 goto fail
exit /b
:fail
echo Startup failed. Please send the last 20 lines.
pause
exit /b 1
