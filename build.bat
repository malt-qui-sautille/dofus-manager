@echo off
setlocal

echo ============================================
echo    Dofus Manager - Build
echo ============================================
echo.

:: Verifie que PyInstaller est installe
where pyinstaller >nul 2>nul
if errorlevel 1 (
    echo [!] PyInstaller non trouve. Installation...
    pip install pyinstaller
    echo.
)

:: Verifie que les dependances sont installees
echo [1/3] Verification des dependances...
pip install PyQt6 pywin32 pynput Pillow pytesseract opencv-python mss numpy cryptography --quiet
echo      OK
echo.

:: Nettoie les anciens builds
echo [2/3] Nettoyage des anciens builds...
if exist "build" rmdir /s /q "build"
if exist "dist\DofusManager" rmdir /s /q "dist\DofusManager"
echo      OK
echo.

:: Build avec le spec
echo [3/3] Compilation avec PyInstaller...
echo      Cela peut prendre 1-2 minutes...
echo.
pyinstaller dofus_manager.spec --noconfirm

if errorlevel 1 (
    echo.
    echo [ERREUR] La compilation a echoue.
    echo Verifiez les erreurs ci-dessus.
    pause
    exit /b 1
)

echo.
echo ============================================
echo    BUILD REUSSI
echo ============================================
echo.
echo Le dossier dist\DofusManager\ contient l'application.
echo.
echo Pour distribuer :
echo   1. Zipper le dossier dist\DofusManager\
echo   2. L'envoyer a l'utilisateur
echo   3. Il dezippe et lance DofusManager.exe
echo.
echo Note : Tesseract-OCR doit etre installe sur le PC
echo        cible pour la detection de carte par OCR.
echo        https://github.com/UB-Mannheim/tesseract/wiki
echo.
pause
