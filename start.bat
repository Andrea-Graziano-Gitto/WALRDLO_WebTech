@echo off
setlocal
cd /d "%~dp0"

echo Installing Python dependencies...
python -m pip install -r requirements.txt
if errorlevel 1 goto failed

echo Initializing story levels...
python seed.py
if errorlevel 1 goto failed

echo Starting Flask in a separate window...
start "WALRDLO Server" /D "%CD%" cmd /k python -m flask --app app --debug run --host 127.0.0.1 --no-reload

echo Waiting for the server...
for /L %%i in (1,1,30) do (
  curl.exe -fsS http://127.0.0.1:5000/ >nul 2>nul
  if not errorlevel 1 goto ready
  timeout /t 1 /nobreak >nul
)

echo The server did not respond at http://127.0.0.1:5000/
echo Check the WALRDLO Server window for errors.
pause
exit /b 1

:ready
start "" http://127.0.0.1:5000/
echo WALRDLO opened in your browser.
echo Leave the WALRDLO Server window open while playing.
pause
exit /b 0

:failed
echo Startup failed. Check the error above.
pause
exit /b 1
