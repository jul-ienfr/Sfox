@echo off
REM ============================================================
REM Dashboard Launcher - Camoufox Optimizer
REM Démarre le dashboard directement sans passer par le launcher
REM ============================================================

setlocal enabledelayedexpansion

REM Obtenir le répertoire du script
set SCRIPT_DIR=%~dp0
cd /d "%SCRIPT_DIR%"

REM Vérifier si Python est disponible
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python n'est pas installé ou pas dans le PATH
    echo Veuillez installer Python ou l'ajouter au PATH
    pause
    exit /b 1
)

REM Vérifier que le répertoire scripts existe
if not exist "scripts" (
    echo [ERROR] Le répertoire 'scripts' n'existe pas
    echo Assurez-vous de lancer ce script depuis la racine du projet
    pause
    exit /b 1
)

REM Vérifier que run_dashboard.py existe
if not exist "scripts\run_dashboard.py" (
    echo [ERROR] Le fichier 'scripts\run_dashboard.py' n'existe pas
    pause
    exit /b 1
)

echo.
echo ============================================================
echo  🚀 Démarrage du Dashboard Camoufox Optimizer
echo ============================================================
echo.
echo Le dashboard se lancera à: http://127.0.0.1:8766
echo.
echo Pour arrêter: Appuyez sur Ctrl+C
echo.
echo ============================================================
echo.

REM Lancer le dashboard
python scripts\run_dashboard.py

if errorlevel 1 (
    echo.
    echo [ERROR] Une erreur s'est produite lors du lancement du dashboard
    pause
)

endlocal
