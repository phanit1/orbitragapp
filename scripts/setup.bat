@echo off
REM Cross-shell setup for Windows Command Prompt (cmd.exe)
REM Run from project root: scripts\setup.bat

echo === RAG Chatbot setup (cmd) ===
cd /d %~dp0\..

echo Setting up backend...
cd backend
if not exist .venv (
    python -m venv .venv
)
if exist .env.example (
    copy /Y .env.example .env >nul
)
echo Activating virtualenv (this activation will affect the current shell)...
call .venv\Scripts\activate
pip install -r requirements.txt

echo Setting up frontend...
cd ..\frontend
if exist .env.example (
    copy /Y .env.example .env >nul
)
npm install

echo.
echo Setup complete.
echo To start the backend (in this cmd session):
echo     cd backend && .venv\Scripts\activate && uvicorn app.main:app --reload --port 8000
echo To start the frontend (new cmd window):
echo     cd frontend && npm run dev
pause
