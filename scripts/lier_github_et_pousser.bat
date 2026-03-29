@echo off
chcp 65001 >nul
cd /d "%~dp0.."

echo.
echo === Premier envoi sur GitHub ===
echo 1. Sur github.com : cree un depot VIDE (sans README si possible).
echo 2. Copie l'URL HTTPS, ex: https://github.com/TON_PSEUDO/TON_REPO.git
echo.

set /p REPO_URL="Colle l'URL ici puis Entree : "
if "%REPO_URL%"=="" (
  echo Annule : URL vide.
  pause
  exit /b 1
)

git remote remove origin 2>nul
git remote add origin "%REPO_URL%"
echo.
echo Remote ajoute. Envoi en cours...
git push -u origin main
if errorlevel 1 (
  echo.
  echo Echec. Verifie : compte GitHub, token si demande, ou URL du repo.
  pause
  exit /b 1
)

echo.
echo OK — ton code est sur GitHub.
pause
