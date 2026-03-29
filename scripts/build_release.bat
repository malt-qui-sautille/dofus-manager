@echo off
setlocal
cd /d "%~dp0.."

echo [1/2] PyInstaller (dossier dist\DofusManager)...
python -m PyInstaller dofus_manager.spec --noconfirm
if errorlevel 1 (
  echo Echec PyInstaller.
  exit /b 1
)

if not exist "dist\DofusManager\DofusManager.exe" (
  echo dist\DofusManager\DofusManager.exe introuvable.
  exit /b 1
)

echo [2/2] Inno Setup ^(installateur Setup.exe^)...
set "ISCC="
if exist "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" set "ISCC=C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
if exist "C:\Program Files\Inno Setup 6\ISCC.exe" set "ISCC=C:\Program Files\Inno Setup 6\ISCC.exe"
if "%ISCC%"=="" (
  echo.
  echo Inno Setup 6 non trouve. Installez-le : https://jrsoftware.org/isdl.php
  echo Puis relancez ce script. En attendant, distribuez le dossier ZIP de dist\DofusManager\
  exit /b 1
)

"%ISCC%" "%~dp0..\installer\dofus_manager.iss"
if errorlevel 1 (
  echo Echec compilation .iss
  exit /b 1
)

echo.
echo OK — installateur : releases\DofusManager_Setup_*.exe
endlocal
exit /b 0
