param([int]$Port = 8000)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$pythonExe = Join-Path $PSScriptRoot 'backend\.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $pythonExe)) { throw 'Create backend/.venv and install backend/requirements.txt first; see README.md.' }
$nodeCommand = Get-Command node -ErrorAction SilentlyContinue
$nodeExe = if ($nodeCommand) { $nodeCommand.Source } else { Join-Path $env:USERPROFILE '.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe' }
if (!(Test-Path -LiteralPath $nodeExe)) { throw 'Install Node 24 and frontend dependencies; see README.md.' }
if (!(Test-Path -LiteralPath 'frontend/node_modules/vite/bin/vite.js')) { throw 'Run pnpm install --frozen-lockfile in frontend first.' }
# Relative API URLs allow PC and mobile browsers to share one origin.
$env:VITE_API_BASE = ''
& $nodeExe frontend/node_modules/vite/bin/vite.js build frontend
if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed.' }
Write-Host "PC: http://localhost:$Port"
Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
    Where-Object { $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' } |
    ForEach-Object { Write-Host "Mobile on the same Wi-Fi: http://$($_.IPAddress):$Port" }
Write-Host 'Keep this terminal and PC running. Press Ctrl+C to stop.'
Set-Location (Join-Path $PSScriptRoot 'backend')
& $pythonExe -B -m uvicorn app.main:app --host 0.0.0.0 --port $Port --no-access-log
