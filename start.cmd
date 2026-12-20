@echo off
rem Windows: start the backend and website with one command, then open the browser.
cd /d "%~dp0backend"
start "Backend (close this window to stop)" cmd /k ..\.venv\Scripts\python.exe -m uvicorn main:app --port 8000 --reload
start "" /min cmd /c "timeout /t 10 >nul & start http://localhost:3000"
cd /d "%~dp0frontend"
npm run dev
