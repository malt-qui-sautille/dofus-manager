# Pousse n'importe quelle mise a jour sur GitHub (add + commit + push).
# Usage (depuis n'importe ou) :
#   powershell -ExecutionPolicy Bypass -File "chemin\vers\scripts\push-update.ps1" "Ton message de commit"
# Ou depuis la racine du projet :
#   .\scripts\push-update.ps1 "Correction overlay"

param(
    [Parameter(Mandatory = $true, Position = 0)]
    [string]$Message
)

$ErrorActionPreference = "Stop"
$root = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $root

git add -A

$dirty = git status --porcelain
if (-not $dirty) {
    Write-Host "Aucun changement a commiter."
    git push
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    Write-Host "Push OK (branche deja synchronisee ou rien en attente)."
    exit 0
}

git commit -m $Message
if ($LASTEXITCODE -ne 0) {
    Write-Error "Echec du commit. Configure git si besoin: git config user.email / user.name"
    exit $LASTEXITCODE
}

git push
if ($LASTEXITCODE -ne 0) {
    Write-Error "Echec du push. Verifie: git remote -v et la connexion."
    exit $LASTEXITCODE
}

Write-Host "OK — mise a jour envoyee sur GitHub."
