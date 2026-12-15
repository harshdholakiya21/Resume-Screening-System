# Launch CandidateAI (FastAPI backend + React/Vite frontend) for local development
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendDir = Join-Path $Root "backend"
$FrontendDir = Join-Path $Root "frontend"
$PythonExe = Join-Path $BackendDir ".venv\Scripts\python.exe"

if (-not (Test-Path $PythonExe)) {
    throw "Backend virtualenv not found at $PythonExe. Run 'cd backend; uv venv .venv; uv pip install -r requirements.txt' first."
}

if (-not (Test-Path (Join-Path $BackendDir "resume_ai.db"))) {
    Write-Host "Initializing local SQLite database and seeding dataset..." -ForegroundColor Cyan
    Push-Location $BackendDir
    & $PythonExe -m app.database.ready_db
    Pop-Location
}

Write-Host "Starting FastAPI backend on http://127.0.0.1:8000 ..." -ForegroundColor Green
$backendProc = Start-Process -FilePath $PythonExe `
    -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000", "--reload" `
    -WorkingDirectory $BackendDir `
    -PassThru

Write-Host "Starting Vite frontend on http://127.0.0.1:5173 ..." -ForegroundColor Green
$frontendProc = Start-Process -FilePath "npm.cmd" `
    -ArgumentList "run", "dev" `
    -WorkingDirectory $FrontendDir `
    -PassThru

Write-Host ""
Write-Host "CandidateAI is running:" -ForegroundColor Cyan
Write-Host "  Frontend: http://127.0.0.1:5173"
Write-Host "  Backend:  http://127.0.0.1:8000/docs"
Write-Host "Press Ctrl+C to stop both servers." -ForegroundColor Yellow

try {
    while (-not $backendProc.HasExited -and -not $frontendProc.HasExited) {
        Start-Sleep -Seconds 1
    }
} finally {
    if ($backendProc -and -not $backendProc.HasExited) { Stop-Process -Id $backendProc.Id -Force }
    if ($frontendProc -and -not $frontendProc.HasExited) { Stop-Process -Id $frontendProc.Id -Force }
}
