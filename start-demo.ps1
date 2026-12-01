# Start the whole Smart Vitals demo: API, dashboard and simulator, each in its own window.
# Run from the project folder:   powershell -ExecutionPolicy Bypass -File .\start-demo.ps1
# First time only, create the synthetic patients and logins:   .venv\Scripts\python -m app.seed

$py = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path (Join-Path $PSScriptRoot "data\private\smartvitals.db"))) {
    Write-Host "No database yet: creating the synthetic pilot first..."
    & $py -m app.seed
}
Start-Process powershell -WorkingDirectory $PSScriptRoot -ArgumentList "-NoExit", "-Command", "& '$py' -m app"
Start-Sleep -Seconds 3
Start-Process powershell -WorkingDirectory $PSScriptRoot -ArgumentList "-NoExit", "-Command", "& '$py' -m dashboard"
Start-Sleep -Seconds 2
Start-Process "http://127.0.0.1:8080"
Start-Process powershell -WorkingDirectory $PSScriptRoot -ArgumentList "-NoExit", "-Command", "& '$py' -m simulator"
Write-Host "Started. Logins are in secrets\demo-logins.txt"
