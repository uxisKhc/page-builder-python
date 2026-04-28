@echo off
echo Starting Page Builder (Python/FastAPI)...
echo.

if not exist ".venv" (
    echo Creating virtual environment...
    python -m venv .venv
    echo Installing dependencies...
    .venv\Scripts\pip install -r requirements.txt
)

call .venv\Scripts\activate
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
