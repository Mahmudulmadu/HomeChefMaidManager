# Deploy the HomeChef web pages to Azure Static Web Apps (Free plan) (Windows PowerShell).
# The pages load at once from static hosting and call the API on Azure Container Apps, which may be asleep
# (scaled to zero): the page then shows "Waking up HomeChef…" until it answers.
# Needs: `az login`, Node.js. The deployment token is read with az and never printed.
# Usage: scripts/deploy-web.ps1            (defaults match docs/prototype/DEPLOY.md, "The live deployment")
param(
  [string]$App = "homechef",
  [string]$ResourceGroup = "rg-homechef",
  [string]$StaticApp = "homechef-web"
)
# "Continue": npm and az write progress to stderr; every native command is checked through $LASTEXITCODE.
$ErrorActionPreference = "Continue"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$ApiFqdn = (az containerapp show -n $App -g $ResourceGroup --query properties.configuration.ingress.fqdn -o tsv).Trim()
if ($LASTEXITCODE -ne 0 -or -not $ApiFqdn) { throw "Could not read the API address (run az login)" }
$WebHost = (az staticwebapp show -n $StaticApp -g $ResourceGroup --query defaultHostname -o tsv).Trim()
if ($LASTEXITCODE -ne 0 -or -not $WebHost) { throw "Static web app $StaticApp not found in $ResourceGroup" }

# The API must allow calls from the pages' address.
$cors = (az containerapp show -n $App -g $ResourceGroup --query "properties.template.containers[0].env[?name=='CORS_ORIGINS'].value | [0]" -o tsv).Trim()
if ($cors -notmatch [regex]::Escape("https://$WebHost")) {
  Write-Warning "The API's CORS_ORIGINS is '$cors'. Set it: az containerapp update -n $App -g $ResourceGroup --set-env-vars CORS_ORIGINS=https://$WebHost"
}

Write-Host "Building the web pages for API https://$ApiFqdn ..."
Push-Location apps\web
$env:NEXT_PUBLIC_API_BASE = "https://$ApiFqdn"
try {
  npm run build 2>&1 | Select-Object -Last 3 | ForEach-Object { "$_" }
  if ($LASTEXITCODE -ne 0) { throw "web build failed" }
} finally {
  Remove-Item Env:NEXT_PUBLIC_API_BASE -ErrorAction SilentlyContinue
  Pop-Location
}

$env:SWA_CLI_DEPLOYMENT_TOKEN = (az staticwebapp secrets list -n $StaticApp -g $ResourceGroup --query properties.apiKey -o tsv).Trim()
try {
  if (-not $env:SWA_CLI_DEPLOYMENT_TOKEN) { throw "Could not read the deployment token" }
  Write-Host "Uploading to https://$WebHost ..."
  npx --yes @azure/static-web-apps-cli@2.1.0 deploy apps/web/out --env production 2>&1 | Select-Object -Last 4 | ForEach-Object { "$_" }
  if ($LASTEXITCODE -ne 0) { throw "upload failed" }
} finally {
  Remove-Item Env:SWA_CLI_DEPLOYMENT_TOKEN -ErrorAction SilentlyContinue
}
# The local build points at the live API: rebuild before serving apps/web/out from the API container locally.
Write-Host "Live pages: https://$WebHost"
