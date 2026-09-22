# Orbit — RAG Chatbot (React + FastAPI + MongoDB Atlas + Gemini)

A Retrieval-Augmented-Generation (RAG) chat application combining a React frontend, FastAPI backend, MongoDB Atlas, and Google Gemini. It includes JWT authentication, GitHub OAuth, an admin dashboard, and document ingestion.

## Prerequisites
- Node.js 18+ and npm or pnpm
- Python 3.10+ and pip
- Git
- A MongoDB Atlas cluster
- A Google Cloud project with GenAI (Gemini) access and credentials

## Quick Start (Windows - PowerShell or Command Prompt)

1. Copy environment templates and fill required values:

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

	 Edit the `.env` files and provide MongoDB Atlas, Gemini (Google GenAI), GitHub OAuth, and JWT settings.

2. Start the backend API.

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

3. Start the frontend (new PowerShell tab):

```powershell
cd frontend
npm install
npm run dev
```

Open the frontend URL shown by Vite (usually `http://localhost:5173`) and the backend at `http://localhost:8000`.

## Vercel Deployment

Deploy the frontend and backend as two separate Vercel projects:

1. Create the backend project with the repository Root Directory set to `backend`. Vercel detects `backend/api/index.py` and uses `backend/requirements.txt`.
2. Add all variables from [backend/.env.example](backend/.env.example) in the backend project's Vercel project settings. Replace every placeholder with a real value. Do not commit `.env` files or secrets.
3. Set the backend project's production URL as the GitHub OAuth callback URL, ending in `/api/github/callback`.
4. Create the frontend project with Root Directory set to `frontend`. Vercel uses [frontend/vercel.json](frontend/vercel.json) to run the Vite build.
5. Add `VITE_API_URL` to the frontend project's environment variables. Set it to the backend production URL plus `/api`, for example `https://orbit-api.vercel.app/api`.
6. Set the backend `FRONTEND_URL` to the frontend production URL, then redeploy the backend.

The backend health check is available at `https://<backend-domain>/api/health` after deployment.

## Environment Variables
- `backend/.env` (example keys)
	- `MONGODB_URI` — MongoDB Atlas connection string
	- `MONGODB_DB` — database name to use within the Atlas cluster
	- `JWT_SECRET` — secret used to sign access tokens
	- `GEMINI_API_KEY` — Gemini API key used by the backend
	- `GEMINI_MODEL`, `GEMINI_FALLBACK_MODEL`, `GEMINI_RETRY_ATTEMPTS` — optional Gemini settings
	- `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`, `GITHUB_CALLBACK_URL` — OAuth settings
	- `FRONTEND_URL` — deployed frontend origin used for CORS and redirects
	- `STATE_SECRET` — secret used to sign OAuth state values

- `frontend/.env` (example keys)
	- `VITE_API_URL` — backend API base URL, e.g. `http://localhost:8000/api`

Notes:
- Never expose `MONGODB_URI`, `JWT_SECRET`, Gemini keys, GitHub secrets, or other server-only values in the frontend. Only publish `VITE_...` values intended for browser use.

## GitHub OAuth
If you enable GitHub OAuth:

- Set the callback URL in your GitHub app to `http://localhost:8000/api/github/callback`.

GitHub tokens should be stored and managed by the backend; never return tokens to the browser.

## Gemini (Google GenAI)
- This project expects server-side Gemini usage through the official Google GenAI SDK. Configure credentials and API keys in `backend/.env` per Google Cloud best practices.
- Do not embed Gemini API keys in the frontend.

## Common Tasks
- MongoDB collections are created automatically as the application writes data.
- Add documents: implement ingestion or use the provided admin dashboard to upload/ingest documents.

## Troubleshooting
- Backend won't start: ensure Python venv activated and dependencies installed.
- Frontend fails to authenticate: verify `VITE_API_URL`, the backend is running, and `FRONTEND_URL` matches the Vite URL.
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