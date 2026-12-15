# Run the whole HomeChef AI app on http://localhost:8000 with one command (Windows PowerShell).
# Builds the web app, copies it into the API, and starts the API (which also serves the pages).
# With no AZURE_OPENAI_ENDPOINT set (in the environment or a root .env file) it runs in fake-AI mode.
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

if (Test-Path ".env") {
  foreach ($line in Get-Content ".env") {
    if ($line -match '^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)\s*$') {
      $value = $Matches[2].Trim('"').Trim("'")
      [Environment]::SetEnvironmentVariable($Matches[1], $value, "Process")
    }
  }
}
$Port = if ($env:PORT) { $env:PORT } else { "8000" }

$Py = Join-Path $Root "apps\api\.venv\Scripts\python.exe"
if (-not (Test-Path $Py)) {
  Write-Host "Creating the API virtual environment..."
  py -3.13 -m venv apps\api\.venv
  & $Py -m pip install --upgrade pip | Out-Null
}
# (Re)install the API dependencies when the venv is new or pyproject.toml changed since the last install.
$Stamp = "apps\api\.venv\.deps-installed"
if (-not (Test-Path $Stamp) -or (Get-Item "apps\api\pyproject.toml").LastWriteTime -gt (Get-Item $Stamp).LastWriteTime) {
  Write-Host "Installing the API dependencies..."
  & $Py -m pip install -e "apps\api[dev]"
  if ($LASTEXITCODE -ne 0) { throw "pip install failed" }
  New-Item -ItemType File -Force $Stamp | Out-Null
}

Push-Location apps\web
if (-not (Test-Path "node_modules")) { npm ci; if ($LASTEXITCODE -ne 0) { throw "npm ci failed" } }
npm run build
if ($LASTEXITCODE -ne 0) { throw "web build failed" }
Pop-Location

if (Test-Path "apps\api\static") { Remove-Item -Recurse -Force "apps\api\static" }
Copy-Item -Recurse "apps\web\out" "apps\api\static"

$Mode = if ($env:LLM_MODE) { $env:LLM_MODE } elseif ($env:AZURE_OPENAI_ENDPOINT) { "azure" } else { "fake" }
Write-Host ""
Write-Host "HomeChef AI -> http://localhost:$Port   (AI mode: $Mode)"
Write-Host ""
Set-Location apps\api
& $Py -m uvicorn homechef.main:app --host 127.0.0.1 --port $Port
