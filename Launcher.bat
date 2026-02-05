@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion
cd /d "%~dp0"
title CAMOUFOX - Launcher
color 0B

:: Taille de la console depuis data/settings.json (silencieux)
set "CFG=%~dp0data\settings.json"
set "COLS=79"
set "LINES=28"
if exist "%CFG%" (
    for /f "tokens=1,2 delims= " %%a in ('python -B -c "import json; d=json.load(open(r'%CFG%',encoding='utf-8')); l=d.get('launcher',{}); c=l.get('console_cols',80); c=int(c) if c else 80; n=l.get('console_lines',28); n=int(n) if n else 28; print(c,n)" 2^>nul') do set "COLS=%%a" & set "LINES=%%b"
) 2>nul

:: Position et taille via src\console_window.py
python -B "%~dp0src\console_window.py"

set "OPTIMIZER_SCRIPT=src\dropdown_helper.py"
set "CHECKOUT_SCRIPT=src\checkout_runner.py"
set "PROFILE_SCRIPT=src\profile_manager.py"
set "BASE_DIR=%~dp0"
set "PROFILE_DIR=%BASE_DIR%profiles"
set "SITE_CONFIGS_DIR=%BASE_DIR%site_configs"

:MENU
cls
echo.
echo   ===========================================================================
echo                           CAMOUFOX - MENU PRINCIPAL
echo   ===========================================================================
echo.
echo   PROFILS
echo   ---------------------------------------------------------------------------
echo     [1]  Creer / gerer des profils
echo     [2]  Ouvrir le dossier Profils
echo.
echo   CHECKOUT
echo   ---------------------------------------------------------------------------
echo     [3]  Lancer le checkout (profil + URLs)
echo     [4]  Site Recorder (enregistrer + generer config site)
echo     [4H] Checkout Hybride (achat + apprentissage sur blocage)
echo.
echo   FICHIERS / CONFIG
echo   ---------------------------------------------------------------------------
echo     [5]  Ouvrir le dossier Configs sites (JSON)
echo     [5D] Ouvrir le dossier Data (configs addons, settings)
echo.
echo   MAINTENANCE / TEST
echo   ---------------------------------------------------------------------------
echo     [6]  Installation / reparation des dependances
echo     [7]  Tester le fingerprint d'un profil
echo     [8]  Migrer fingerprints (Chrome + Camoufox)
echo.
echo   OUTILS
echo   ---------------------------------------------------------------------------
echo     [9]  Convertisseur session / config site
echo     [10] Outils config (diff / lint / validate)
echo     [11] Dashboard (interface web addon)
echo     [12] Checkout depuis la file (addon-queue)
echo     [13] Migrer site_configs (defauts)
echo     [14] API serveur (addon-api, port 8765)
echo     [15] Lancer les tests (addons diff/lint/validate)
echo     [16] Afficher le menu (locale i18n : fr/en)
echo     [17] Verifier environnement (data, configs, profils, dependances)
echo.
echo     [0]  Quitter
echo   ===========================================================================
echo.
set "CHOIX="
set /p "CHOIX=   Votre choix : "

if "%CHOIX%"=="1" goto PROFILE_GENERATOR
if "%CHOIX%"=="2" start "" "%PROFILE_DIR%" & goto MENU
if "%CHOIX%"=="3" goto UNIVERSAL_CHECKOUT
if "%CHOIX%"=="4" goto SITE_RECORDER
if "%CHOIX%"=="4H" goto HYBRID_CHECKOUT
if "%CHOIX%"=="4h" goto HYBRID_CHECKOUT
if "%CHOIX%"=="5" start "" "%SITE_CONFIGS_DIR%" & goto MENU
if "%CHOIX%"=="5D" start "" "%~dp0data" & goto MENU
if "%CHOIX%"=="5d" start "" "%~dp0data" & goto MENU
if "%CHOIX%"=="6" goto REPAIR
if "%CHOIX%"=="7" goto FINGERPRINT_TEST
if "%CHOIX%"=="8" goto MIGRATE_FINGERPRINTS
if "%CHOIX%"=="9" goto SESSION_TO_AUTO
if "%CHOIX%"=="10" goto CONFIG_TOOLS
if "%CHOIX%"=="11" goto DASHBOARD
if "%CHOIX%"=="12" goto CHECKOUT_FROM_QUEUE
if "%CHOIX%"=="13" goto MIGRATE_CONFIGS
if "%CHOIX%"=="14" goto API_SERVER
if "%CHOIX%"=="15" goto RUN_TESTS
if "%CHOIX%"=="16" goto MENU_LOCALE
if "%CHOIX%"=="17" goto VERIFY_ENV
if "%CHOIX%"=="0" exit
goto MENU

:PROFILE_GENERATOR
cls
echo.
python -B "%~dp0%PROFILE_SCRIPT%"
if errorlevel 1 (
    echo.
    echo   [!] ERREUR - Le script a rencontre un probleme.
    echo   Verifiez : Python, profile_manager.py, data\test_cards.json
)
echo.
pause
goto MENU

:UNIVERSAL_CHECKOUT
cls
echo.
python -B "%CHECKOUT_SCRIPT%"
if errorlevel 1 (
    echo.
    echo   [!] Erreur detectee lors de l'execution.
)
echo.
pause
goto MENU

:SITE_RECORDER
cls
echo.
python -B "%~dp0src\site_recorder.py"
if errorlevel 1 (
    echo.
    echo   [!] Erreur detectee lors de l'execution.
)
echo.
pause
goto MENU

:HYBRID_CHECKOUT
cls
echo.
python -B "%~dp0src\hybrid_checkout.py"
if errorlevel 1 (
    echo.
    echo   [!] Erreur detectee lors de l'execution.
)
echo.
pause
goto MENU

:CONFIG_TOOLS
cls
echo.
python -B "%~dp0scripts\run_config_tools.py"
echo.
pause
goto MENU

:DASHBOARD
start "Dashboard" python -B "%~dp0scripts\run_dashboard.py"
echo.
echo   Dashboard lance : http://127.0.0.1:8766/
echo   Fenetre separee - fermez-la pour arreter le serveur.
echo.
pause
goto MENU

:CHECKOUT_FROM_QUEUE
cls
echo.
python -B "%~dp0scripts\run_checkout_from_queue.py"
if errorlevel 1 (
    echo.
    echo   [!] Erreur ou echec checkout.
)
echo.
pause
goto MENU

:MIGRATE_CONFIGS
cls
echo.
python -B "%~dp0scripts\run_migrate_configs.py"
echo.
pause
goto MENU

:API_SERVER
start "API" python -B "%~dp0scripts\run_api.py"
echo.
echo   API lance : http://127.0.0.1:8765/health et /status
echo   Fenetre separee - fermez-la pour arreter.
echo.
pause
goto MENU

:RUN_TESTS
cls
echo.
python -m unittest discover -s tests -p "test_*.py" -v
if errorlevel 1 (
    echo.
    echo   [!] Des tests ont echoue.
) else (
    echo.
    echo   Tous les tests sont passes.
)
echo.
pause
goto MENU

:MENU_LOCALE
cls
echo.
python -B "%~dp0scripts\print_launcher_menu.py"
echo.
pause
goto MENU

:VERIFY_ENV
cls
echo.
python -B "%~dp0scripts\verify_environment.py"
echo.
pause
goto MENU

:REPAIR
cls
echo.
echo   ===========================================================================
echo                  INSTALLATION / REPARATION DES DEPENDANCES
echo   ===========================================================================
echo   Detection de ce qui manque, installation uniquement si necessaire.
echo   Pip utilise --user pour eviter "Acces refuse" sans admin.
echo   (Log sauvegarde dans install_log.txt)
echo   ===========================================================================
echo.

:: Variables de chemins
set "INSTALL_LOG=%~dp0install_log.txt"
set "INSTALLERS_DIR=%~dp0installers"
echo === Installation demarree le %date% %time% === > "%INSTALL_LOG%"

:: [0] Winget (optionnel, sinon telechargement direct)
echo   [0/3] Verification Winget (optionnel)...
echo [0/3] Verification Winget... >> "%INSTALL_LOG%"
winget --version >nul 2>&1
if %errorlevel% equ 0 (
    echo   OK Winget deja installe.
    echo OK Winget deja installe >> "%INSTALL_LOG%"
    goto WINGET_OK
)

echo   Winget n'est pas detecte.
echo Winget absent >> "%INSTALL_LOG%"
echo.
echo   Winget non disponible - le script utilisera le telechargement direct
echo   pour Tesseract et FFmpeg (Plan B).
echo.
:WINGET_OK
echo.

:: Verification de Python
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo   [ERREUR] Python n'est pas detecte ! Installez-le et cochez Add to PATH.
    echo.
    pause
    goto MENU
)

echo   [1/3] Python + Playwright + anti-captcha (detection puis install si manquant)...
python -B "%~dp0src\install_dependencies.py"
if %errorlevel% neq 0 (
    echo   [ERREUR] L'installation des dependances Python a echoue.
    echo.
    pause
    goto MENU
)
echo.

echo   [2/3] Tesseract OCR...
if exist "C:\Program Files\Tesseract-OCR\tesseract.exe" goto TESS_FOUND
if exist "%INSTALLERS_DIR%\tesseract.exe" goto TESS_FOUND
goto TESS_INSTALL
:TESS_FOUND
echo   OK Tesseract deja installe
goto TESS_DONE
:TESS_INSTALL
echo   Tesseract non installe - telechargement direct...
if not exist "%INSTALLERS_DIR%" mkdir "%INSTALLERS_DIR%"
if not exist "%INSTALLERS_DIR%\tesseract_setup.exe" (
    echo   Telechargement de Tesseract OCR...
    powershell -Command "Invoke-WebRequest -Uri 'https://digi.bib.uni-mannheim.de/tesseract/tesseract-ocr-w64-setup-5.3.3.20231005.exe' -OutFile '%INSTALLERS_DIR%\tesseract_setup.exe'"
    echo   OK Telecharge
) else (
    echo   Installeur deja present
)
echo   Lancement de l'installeur Tesseract...
start "" "%INSTALLERS_DIR%\tesseract_setup.exe"
echo   Suivez les etapes. Par defaut : C:\Program Files\Tesseract-OCR
pause
:TESS_DONE
echo.

echo   [3/3] FFmpeg (pour recaptcha audio)...
if exist "%INSTALLERS_DIR%\ffmpeg.exe" goto FFMPEG_FOUND
ffmpeg -version >nul 2>&1
if %errorlevel% equ 0 goto FFMPEG_FOUND
goto FFMPEG_INSTALL
:FFMPEG_FOUND
echo   OK FFmpeg deja installe
goto FFMPEG_DONE
:FFMPEG_INSTALL
echo   FFmpeg non installe - telechargement direct...
if not exist "%INSTALLERS_DIR%" mkdir "%INSTALLERS_DIR%"
echo   Telechargement de FFmpeg...
powershell -Command "Invoke-WebRequest -Uri 'https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip' -OutFile '%INSTALLERS_DIR%\ffmpeg.zip'"
echo   Extraction...
powershell -Command "Expand-Archive -Path '%INSTALLERS_DIR%\ffmpeg.zip' -DestinationPath '%INSTALLERS_DIR%\ffmpeg_temp' -Force"
for /d %%D in ("%INSTALLERS_DIR%\ffmpeg_temp\ffmpeg-*") do (
    copy "%%D\bin\ffmpeg.exe" "%INSTALLERS_DIR%\ffmpeg.exe" >nul
    copy "%%D\bin\ffprobe.exe" "%INSTALLERS_DIR%\ffprobe.exe" >nul
)
rd /s /q "%INSTALLERS_DIR%\ffmpeg_temp" 2>nul
del "%INSTALLERS_DIR%\ffmpeg.zip" 2>nul
echo   OK FFmpeg extrait
:FFMPEG_DONE
echo.

echo.
echo   ===========================================================================
echo                           INSTALLATION TERMINEE
echo   ===========================================================================
echo   Si Tesseract non trouve, ajoutez dans le code :
echo   pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'
echo.
echo   En cas de bug : python src\install_dependencies.py --repair
echo   ===========================================================================
echo.
pause
goto MENU

:FINGERPRINT_TEST
cls
echo.
echo   ===========================================================================
echo                              TEST FINGERPRINT
echo   ===========================================================================
echo   Ouvre un profil avec son fingerprint et charge une page de test
echo   (browserscan, pixelscan, etc.) pour verifier l'isolation.
echo   ===========================================================================
echo.
python -B "%CHECKOUT_SCRIPT%" --fingerprint-test
echo.
pause
goto MENU

:MIGRATE_FINGERPRINTS
cls
echo.
echo   ===========================================================================
echo                    MIGRATION FINGERPRINTS (CHROME + CAMOUFOX)
echo   ===========================================================================
echo   Convertit les fingerprints existants vers la nouvelle structure
echo   supportant Chrome et Camoufox avec des User-Agents differents.
echo   ===========================================================================
echo.
echo   [1] Apercu (dry-run) - voir les changements sans modifier
echo   [2] Migrer les profils
echo   [0] Retour
echo.
set "MIGRATE_CHOIX="
set /p "MIGRATE_CHOIX=   Votre choix : "

if "%MIGRATE_CHOIX%"=="1" (
    echo.
    python -B "%~dp0src\migrate_fingerprints.py" --dry-run
    echo.
    pause
    goto MIGRATE_FINGERPRINTS
)
if "%MIGRATE_CHOIX%"=="2" (
    echo.
    python -B "%~dp0src\migrate_fingerprints.py"
    echo.
    pause
    goto MENU
)
if "%MIGRATE_CHOIX%"=="0" goto MENU
goto MIGRATE_FINGERPRINTS

:SESSION_TO_AUTO
cls
echo.
echo   ===========================================================================
echo                    CONVERTISSEUR SESSION - CONFIGS SITES
echo   ===========================================================================
echo.
echo     [1]  Convertir une session en auto.json
echo     [2]  Generer code Playwright depuis auto.json
echo     [3]  Generer config site (JSON checkout) depuis auto.json
echo     [0]  Retour
echo.
set "AUTO_CHOIX="
set /p "AUTO_CHOIX=   Votre choix : "

if "%AUTO_CHOIX%"=="1" (
    cls
    echo.
    python -B "%~dp0src\session_to_auto.py"
    if errorlevel 1 (
        echo.
        echo   [!] Erreur detectee lors de la conversion.
    )
    echo.
    pause
    goto SESSION_TO_AUTO
)
if "%AUTO_CHOIX%"=="2" (
    cls
    echo.
    python -B "%~dp0src\auto_to_playwright.py"
    if errorlevel 1 (
        echo.
        echo   [!] Erreur detectee lors de la generation.
    )
    echo.
    pause
    goto SESSION_TO_AUTO
)
if "%AUTO_CHOIX%"=="3" (
    cls
    echo.
    python -B "%~dp0src\auto_to_site_config.py"
    if errorlevel 1 (
        echo.
        echo   [!] Erreur detectee lors de la generation.
    )
    echo.
    pause
    goto SESSION_TO_AUTO
)
if "%AUTO_CHOIX%"=="0" goto MENU
goto SESSION_TO_AUTO
