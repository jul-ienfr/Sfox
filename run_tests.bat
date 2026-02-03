@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Lancement des tests (59 tests)...
echo.
python -m unittest discover -s tests -p test_*.py -v
echo.
pause
