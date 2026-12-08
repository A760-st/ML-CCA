@echo off
setlocal
cd /d "%~dp0"
if not exist "node_modules\vite\bin\vite.js" (
  echo Installing the isolated 3D experiment dependencies...
  call npm install
  if errorlevel 1 (
    echo.
    echo Dependency installation failed. Check your Node.js and npm installation, then try again.
    pause
    exit /b 1
  )
)
echo Starting SmartFulfill AI 3D experiment at http://127.0.0.1:5174
start "SmartFulfill AI 3D" http://127.0.0.1:5174
call npm run dev -- --host 127.0.0.1 --port 5174
endlocal
