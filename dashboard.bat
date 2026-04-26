@echo off
REM ============================================================
REM Dashboard Launcher - Swiftfox (Litestar + Granian + pywebview)
REM Double-cliquez pour lancer le dashboard en fenetre native
REM ============================================================

setlocal enabledelayedexpansion

set SCRIPT_DIR=%~dp0
cd /d "%SCRIPT_DIR%"

REM Verifier Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python n'est pas installe ou pas dans le PATH
    pause
    exit /b 1
)

REM Verifier les fichiers requis
if not exist "scripts\run_dashboard.py" (
    echo [ERROR] scripts\run_dashboard.py introuvable
    pause
    exit /b 1
)

REM Auto-install des dependances si manquantes
python -c "import litestar" >nul 2>&1
if errorlevel 1 (
    echo   Installation de litestar...
    python -m pip install -q litestar >nul 2>&1
)

python -c "import granian" >nul 2>&1
if errorlevel 1 (
    echo   Installation de granian...
    python -m pip install -q granian >nul 2>&1
)

python -c "import webview" >nul 2>&1
if errorlevel 1 (
    echo   Installation de pywebview...
    python -m pip install -q pywebview >nul 2>&1
)

echo.
echo ============================================================
echo   Swiftfox Dashboard  -  Litestar
echo ============================================================
echo.

python scripts\run_dashboard.py --native

if errorlevel 1 (
    echo.
    echo [ERROR] Erreur lors du lancement du dashboard
    pause
)

endlocal
