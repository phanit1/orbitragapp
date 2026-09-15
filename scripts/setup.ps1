<#
PowerShell setup script.
Run from project root: .\scripts\setup.ps1
#>
Write-Host "=== RAG Chatbot setup (PowerShell) ==="
Push-Location -LiteralPath (Join-Path $PSScriptRoot "..")

Write-Host "Setting up backend..."
Set-Location backend
if (-Not (Test-Path -Path .venv)) {
    python -m venv .venv
}
if (Test-Path -Path .env.example) {
    Copy-Item -Force .env.example .env
}
Write-Host "Activating virtualenv (use: .\.venv\Scripts\Activate.ps1)"
Write-Host "Installing backend dependencies..."
. .venv\Scripts\Activate.ps1
pip install -r requirements.txt

Write-Host "Setting up frontend..."
Set-Location ..\frontend
if (Test-Path -Path .env.example) {
    Copy-Item -Force .env.example .env
}
npm install

Write-Host "Setup complete.`nTo start backend: cd backend; . .venv\Scripts\Activate.ps1; uvicorn app.main:app --reload --port 8000"
Write-Host "To start frontend: cd frontend; npm run dev"
Pop-Location
