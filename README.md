# Orbit — RAG Chatbot (React + FastAPI + Supabase + Gemini)

A minimal Retrieval-Augmented-Generation (RAG) chat application combining a React frontend, FastAPI backend, Supabase database/auth, and Google Gemini for LLM capabilities. Includes user auth (Supabase + GitHub OAuth), an admin dashboard, and document ingestion schema.

## Prerequisites
- Node.js 18+ and npm or pnpm
- Python 3.10+ and pip
- Git
- A Supabase project (or self-hosted Postgres compatible service)
- A Google Cloud project with GenAI (Gemini) access and credentials

## Quick Start (Windows - PowerShell or Command Prompt)

1. Open Supabase SQL editor and run `supabase/schema.sql` located in the `supabase/` folder.

2. Copy environment templates and fill required values:

	 - Backend:

	 ```powershell
	 cd backend
	 copy .env.example .env
	 ```

	 - Frontend:

	 ```powershell
	 cd ..\frontend
	 copy .env.example .env
	 ```

	 Edit the `.env` files and provide keys for Supabase, Gemini (Google GenAI), GitHub OAuth, and any other required secrets.

3. Start the backend API.

PowerShell example:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Command Prompt (cmd.exe) example:

```cmd
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Automated setup scripts

Three convenience scripts are provided to create virtual environments, copy `.env.example` files, and install dependencies:

- Command Prompt (Windows): [scripts/setup.bat](scripts/setup.bat)
- PowerShell (Windows): [scripts/setup.ps1](scripts/setup.ps1)
- Bash (macOS / Linux / WSL): [scripts/setup.sh](scripts/setup.sh)

Usage examples:

```cmd
scripts\setup.bat
```

```powershell
.\scripts\setup.ps1
```

```bash
./scripts/setup.sh
```

Each script prints next-step instructions for starting the backend and frontend.

4. Start the frontend (new PowerShell tab):

```powershell
cd frontend
npm install
npm run dev
```

Open the frontend URL shown by Vite (usually `http://localhost:5173`) and the backend at `http://localhost:8000`.

## Environment Variables
- `backend/.env` (example keys)
	- `SUPABASE_URL` — your Supabase project URL
	- `SUPABASE_SECRET_KEY` — service role / server key (must remain secret)
	- `GOOGLE_API_KEY` or other Gemini credentials used by the backend
	- `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET` — for OAuth (optional)
	- `DATABASE_URL` — optional if using external Postgres
	- `MONGODB_URI` — optional MongoDB Atlas connection URI (when using MongoDB for storage)
	- `MONGODB_DB` — optional MongoDB database name

- `frontend/.env` (example keys)
	- `VITE_SUPABASE_URL`
	- `VITE_SUPABASE_PUBLISHABLE_KEY` — safe to expose in browser
	- `VITE_GEMINI_MODEL` — model selection (if required client-side)

Notes:
- Never expose `SUPABASE_SECRET_KEY` or any server-only keys in the frontend. Only publish `VITE_...` keys intended for browser use.
- Supabase Row Level Security (RLS) protects user-level access when rules are configured correctly; the backend uses the server key for privileged operations.

## GitHub OAuth
If you enable GitHub OAuth:

- Set the callback URL in your GitHub app to `http://localhost:8000/api/github/callback`.
- Add the frontend URL and `http://localhost:8000` to Supabase Auth redirect URLs.

GitHub tokens should be stored and managed by the backend; never return tokens to the browser.

## Gemini (Google GenAI)
- This project expects server-side Gemini usage through the official Google GenAI SDK. Configure credentials and API keys in `backend/.env` per Google Cloud best practices.
- Do not embed Gemini API keys in the frontend.

## Common Tasks
- Run database migrations / apply schema: use the SQL file at `supabase/schema.sql`.
- Add documents: implement ingestion or use the provided admin dashboard to upload/ingest documents.

## Troubleshooting
- Backend won't start: ensure Python venv activated and dependencies installed.
- Frontend fails to authenticate: verify `VITE_SUPABASE_PUBLISHABLE_KEY` and Supabase redirect URLs.
- OAuth callback errors: confirm GitHub app callback matches backend route exactly.

## Development Tips
- Use two terminal tabs/windows: one for backend, one for frontend.
- Keep secrets in `.env` files and never commit them.

## Contributing
PRs welcome. Create feature branches and open pull requests describing changes.

## License
Project template — add your license or attribution here.

---
If you want, I can also: update the example `.env` files, add a short setup script, or prepare a Docker Compose for local development. Which would you like next?
