# Redeploy HomeChef AI to Azure Container Apps after a code change (Windows PowerShell).
# Builds the image with the local Docker (free), pushes it to the existing registry and switches the app to it.
# Settings and secrets stay as they are. Needs: Docker Desktop running and `az login`.
# Usage: scripts/redeploy.ps1            (defaults match docs/prototype/DEPLOY.md, "The live deployment")
#        scripts/redeploy.ps1 -SetEnv "NAME=value","OTHER=value"   (also adds or changes plain settings, never secrets)
param(
  [string]$App = "homechef",
  [string]$ResourceGroup = "rg-homechef",
  [string]$Registry = "ainviotamregistry",
  [string[]]$SetEnv = @()
)
# "Continue": docker and az write progress to stderr, which Windows PowerShell 5.1 would turn into errors.
# Every native command is checked through $LASTEXITCODE instead.
$ErrorActionPreference = "Continue"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

docker info --format '{{.ServerVersion}}' | Out-Null
if ($LASTEXITCODE -ne 0) { throw "Docker is not running: start Docker Desktop first." }

$sha = (git rev-parse --short HEAD).Trim()
if (git status --porcelain) { $sha += "-dirty" }
$Tag = "$Registry.azurecr.io/homechef:$sha-$(Get-Date -Format 'yyyyMMdd-HHmm')"

Write-Host "Building $Tag ..."
docker build --platform linux/amd64 --progress=plain -t $Tag . 2>&1 | Select-Object -Last 3 | ForEach-Object { "$_" }
if ($LASTEXITCODE -ne 0) { throw "docker build failed" }

az acr login -n $Registry | Out-Null
if ($LASTEXITCODE -ne 0) { throw "az acr login failed (run az login)" }
docker push $Tag
if ($LASTEXITCODE -ne 0) { throw "docker push failed" }

Write-Host "Switching the app to the new image ..."
$Extra = @()
if ($SetEnv.Count -gt 0) { $Extra = @("--set-env-vars") + $SetEnv; Write-Host "Settings: $($SetEnv -join ', ')" }
$Revision = (az containerapp update -n $App -g $ResourceGroup --image $Tag @Extra --query properties.latestRevisionName -o tsv).Trim()
if ($LASTEXITCODE -ne 0) { throw "az containerapp update failed" }
# Wait until the new revision is the ready one, so the health check below reaches the new image.
for ($i = 0; $i -lt 60; $i++) {
  $ready = (az containerapp show -n $App -g $ResourceGroup --query properties.latestReadyRevisionName -o tsv).Trim()
  if ($ready -eq $Revision) { break }
  Start-Sleep 5
}
if ($ready -ne $Revision) { throw "Revision $Revision did not become ready: check az containerapp revision list -n $App -g $ResourceGroup" }

$Fqdn = (az containerapp show -n $App -g $ResourceGroup --query properties.configuration.ingress.fqdn -o tsv).Trim()
$Url = "https://$Fqdn"
for ($i = 0; $i -lt 30; $i++) {
  try {
    $h = Invoke-RestMethod "$Url/api/health" -TimeoutSec 60
    Write-Host ("Live: {0}  (ai: {1}, store: {2}, AI budget used: {3} of {4} USD)" -f $Url, $h.llm_mode, $h.store, $h.ai_spent_usd, $h.ai_budget_usd)
    Write-Host "Image: $Tag"
    exit 0
  } catch { Start-Sleep 5 }
}
throw "The app did not answer /api/health within a few minutes: check az containerapp logs show -n $App -g $ResourceGroup"
