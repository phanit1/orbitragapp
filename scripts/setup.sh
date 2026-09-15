#!/usr/bin/env bash
set -euo pipefail
echo "=== RAG Chatbot setup (bash) ==="
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

echo "Setting up backend..."
cd backend
if [ ! -d .venv ]; then
  python3 -m venv .venv
fi
if [ -f .env.example ]; then
  cp .env.example .env
fi
source .venv/bin/activate
pip install -r requirements.txt

echo "Setting up frontend..."
cd ../frontend
if [ -f .env.example ]; then
  cp .env.example .env
fi
npm install

echo "Setup complete. To start backend: cd backend && source .venv/bin/activate && uvicorn app.main:app --reload --port 8000"
echo "To start frontend: cd frontend && npm run dev"
