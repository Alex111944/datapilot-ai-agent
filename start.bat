@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -3.11 -m venv .venv || python -m venv .venv || goto fail
)
".venv\Scripts\python.exe" -c "import streamlit, plotly, duckdb, pandas, openpyxl, xlrd, sqlglot, pyarrow, langgraph.graph" 2>nul
if errorlevel 1 (
  ".venv\Scripts\python.exe" -m pip install --no-compile -r requirements.txt || goto fail
)
".venv\Scripts\python.exe" run.py
if errorlevel 1 goto fail
exit /b 0
:fail
echo Setup failed. Check Python 3.11 and internet access.
pause
exit /b 1
