$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host "Starting backend on http://localhost:8000 ..."
$backend = Start-Process -FilePath "$root\.venv\Scripts\python.exe" `
  -ArgumentList "-m", "uvicorn", "app.api:app", "--port", "8000" `
  -WorkingDirectory $root -WindowStyle Hidden -PassThru

Write-Host "Starting frontend on http://localhost:5173 ..."
$frontend = Start-Process -FilePath "npm" -ArgumentList "run", "dev" `
  -WorkingDirectory "$root\frontend" -WindowStyle Hidden -PassThru

Write-Host ""
Write-Host "Open http://localhost:5173 in your browser."
Write-Host "Press Ctrl+C to stop both servers."

try {
  while ($true) { Start-Sleep -Seconds 1 }
} finally {
  Stop-Process -Id $frontend.Id -Force -ErrorAction SilentlyContinue
  Stop-Process -Id $backend.Id -Force -ErrorAction SilentlyContinue
}
