@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo ERROR: Virtual environment not found.
  echo Create it with: python -m venv .venv
  echo Then install dependencies: .venv\Scripts\python -m pip install -r requirements.txt
  pause
  exit /b 1
)
call ".venv\Scripts\activate.bat"
python scripts\initialize_database.py
if errorlevel 1 (echo Database initialization failed.& pause & exit /b 1)
python -m streamlit run app.py
if errorlevel 1 (echo Streamlit exited with an error.& pause & exit /b 1)
