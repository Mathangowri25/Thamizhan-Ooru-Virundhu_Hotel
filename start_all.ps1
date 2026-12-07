$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Py = Join-Path $Root "backend\.venv\Scripts\python.exe"

Write-Host "Starting 4 Separate Backends (8001-8004)..." -ForegroundColor Green
Start-Process $Py -ArgumentList "-m","uvicorn","main:app","--host","127.0.0.1","--port","8001" -WorkingDirectory (Join-Path $Root "backends\waiter_backend")
Start-Process $Py -ArgumentList "-m","uvicorn","main:app","--host","127.0.0.1","--port","8002" -WorkingDirectory (Join-Path $Root "backends\chef_backend")
Start-Process $Py -ArgumentList "-m","uvicorn","main:app","--host","127.0.0.1","--port","8003" -WorkingDirectory (Join-Path $Root "backends\customer_backend")
Start-Process $Py -ArgumentList "-m","uvicorn","main:app","--host","127.0.0.1","--port","8004" -WorkingDirectory (Join-Path $Root "backends\admin_backend")

Write-Host "Starting 4 Separate Frontends (5174-5177)..." -ForegroundColor Cyan
Start-Process "npm.cmd" -ArgumentList "run","dev" -WorkingDirectory (Join-Path $Root "frontends\waiter_app")
Start-Process "npm.cmd" -ArgumentList "run","dev" -WorkingDirectory (Join-Path $Root "frontends\chef_app")
Start-Process "npm.cmd" -ArgumentList "run","dev" -WorkingDirectory (Join-Path $Root "frontends\customer_app")
Start-Process "npm.cmd" -ArgumentList "run","dev" -WorkingDirectory (Join-Path $Root "frontends\admin_app")

Write-Host ""
Write-Host "All 4 portals launched:" -ForegroundColor Yellow
Write-Host "  Waiter App   -> http://localhost:5174  (Backend :8001)"
Write-Host "  Chef App     -> http://localhost:5175  (Backend :8002)"
Write-Host "  Customer App -> http://localhost:5176  (Backend :8003)"
Write-Host "  Admin App    -> http://localhost:5177  (Backend :8004)"
