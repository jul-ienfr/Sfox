@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Lancement des tests avec couverture (67 tests)...
echo.
pip install -q -r requirements-dev.txt 2>nul
python -m coverage run -m unittest discover -s tests -p test_*.py -v
echo.
echo --- Rapport de couverture ---
python -m coverage report -m
echo.
pause
