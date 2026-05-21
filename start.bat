@echo off
:: DienstplanEdit - Startskript
:: Startet die Anwendung mit vorhandener Python-Installation.

cd /d "%~dp0"

:: Virtuelle Umgebung bevorzugen, falls vorhanden
IF EXIST ".venv\Scripts\python.exe" (
    echo Starte mit virtueller Umgebung ...
    .venv\Scripts\python.exe src\main.py
) ELSE (
    :: Globales Python verwenden
    echo Starte mit globalem Python ...
    python src\main.py
)

IF ERRORLEVEL 1 (
    echo.
    echo Fehler beim Starten. Bitte prüfen:
    echo   1. Python 3.11+ ist installiert
    echo   2. PySide6 ist installiert:  pip install PySide6 openpyxl
    pause
)
