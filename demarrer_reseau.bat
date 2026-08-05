@echo off
chcp 65001 >nul
title Facturation - Serveur Reseau Local

:: ── 1. Auto-elevation administrateur (necessaire pour le pare-feu) ──
net session >nul 2>&1
if %errorlevel% neq 0 (
    echo Demande des droits administrateur...
    powershell -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b
)

:: ── 2. Regle pare-feu port 8000 (si absente) ──
netsh advfirewall firewall show rule name="Django 8000" >nul 2>&1
if errorlevel 1 (
    echo Ajout de la regle pare-feu pour le port 8000...
    netsh advfirewall firewall add rule name="Django 8000" dir=in action=allow protocol=TCP localport=8000
)

:: ── 3. IP locale du PC ──
for /f "tokens=2 delims=:" %%a in ('ipconfig ^| findstr /c:"IPv4"') do set IP_LOCALE=%%a
set IP_LOCALE=%IP_LOCALE: =%
echo ==========================================================
echo   Serveur lance sur le reseau local
echo   Adresse a partager :  http://%IP_LOCALE%:8000
echo   Sur un autre appareil du meme WiFi, ouvrir cette adresse
echo ==========================================================
echo.

:: ── 4. Lancer le serveur sur toutes les interfaces ──
cd /d "%~dp0"
python manage.py runserver 0.0.0.0:8000

pause
