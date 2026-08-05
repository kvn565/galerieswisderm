# -*- coding: utf-8 -*-
# ============================================================
#  CONSTRUCTION DE L'APPLICATION FACTURATION (.exe protégé)
# ------------------------------------------------------------
#  1. Chiffre TOUT ton code avec un MOT DE PASSE (AES-256)
#     -> sans le mot de passe : l'app ne démarre pas, le code est illisible
#  2. PyInstaller  -> fige Python + Django + bundle chiffré en
#                     UN SEUL exe (marche SANS installer Python)
#  3. Copie des données (db, GTK pour les PDF, media, logs)
#  4. Raccourci bureau avec icône
#
#  Usage :
#    powershell -ExecutionPolicy Bypass -File construire_exe.ps1 -MotDePasse "TonMDP"
#    (ou sans argument : il te le demandera)
# ============================================================

param([string]$MotDePasse = "")

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
Set-Location $root

if (-not $MotDePasse) {
    $MotDePasse = Read-Host "Mot de passe de protection du code (connu par toi seul)"
}
if (-not $MotDePasse) {
    Write-Error "Mot de passe vide interdit."
    exit 1
}

Write-Host "==> 1/6 Installation de PyInstaller..." -ForegroundColor Cyan
python -m pip install --upgrade pyinstaller
if ($LASTEXITCODE -ne 0) { throw "pip install pyinstaller a echoue" }

Write-Host "==> 2/6 Chiffrement du code (AES-256)..." -ForegroundColor Cyan
python crypter_code.py $MotDePasse
if ($LASTEXITCODE -ne 0) { throw "crypter_code a echoue" }

Write-Host "==> 3/6 Packaging onefile (patience, quelques minutes)..." -ForegroundColor Cyan
python -m PyInstaller --noconfirm --clean --onefile --windowed `
    --name Facturation `
    --icon assets/icone.ico `
    --add-data "templates;templates" `
    --add-data "static;static" `
    --add-data "build_code;build_code" `
    --add-data "assets/icone.ico;assets" `
    --collect-all weasyprint `
    --collect-all pydyf `
    --collect-all tinycss2 `
    --collect-all cssselect2 `
    --collect-all tinyhtml5 `
    --collect-all Pyphen `
    --collect-all fontTools `
    --collect-all reportlab `
    --collect-all openpyxl `
    --collect-all num2words `
    --collect-all whitenoise `
    --hidden-import qrcode `
    --hidden-import requests `
    --hidden-import urllib3 `
    --hidden-import PIL.Image `
    --hidden-import cryptography `
    --hidden-import cffi `
    launcher.py
if ($LASTEXITCODE -ne 0) { throw "PyInstaller a echoue" }

$exe = Join-Path $root 'dist\Facturation.exe'
if (-not (Test-Path -LiteralPath $exe)) { throw "exe introuvable : $exe" }

Write-Host "==> 4/6 Copie des fichiers necessaires a cote de l'exe..." -ForegroundColor Cyan

# GTK3-Runtime (WeasyPrint -> PDF devis/facture) : obligatoire
$gtk = 'C:\Program Files\GTK3-Runtime Win64\bin'
if (Test-Path $gtk) {
    Copy-Item -Path (Join-Path $gtk '*') -Destination (Join-Path $root 'dist') -Recurse -Force
    Write-Host "    GTK copie (PDF)" -ForegroundColor DarkGray
} else {
    Write-Warning "GTK3-Runtime introuvable ! Les PDF WeasyPrint ne fonctionneront PAS sur le PC cible."
    Write-Warning "Installe-le depuis https://github.com/nicmav/gtk3-runtime/releases puis relance ce script."
}

# Base de donnees (avec les donnees actuelles)
if (Test-Path 'db.sqlite3') {
    Copy-Item 'db.sqlite3' (Join-Path $root 'dist') -Force
    Write-Host "    db.sqlite3 copie" -ForegroundColor DarkGray
}

# Dossiers media / logs
New-Item -ItemType Directory -Force -Path (Join-Path $root 'dist\media') | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $root 'dist\logs') | Out-Null

Write-Host "==> 5/6 Creation du raccourci bureau..." -ForegroundColor Cyan
powershell -ExecutionPolicy Bypass -File (Join-Path $root 'creer_raccourci.ps1') -Exe $exe

Write-Host ""
Write-Host "============================================================" -ForegroundColor Green
Write-Host "  TERMINE !" -ForegroundColor Green
Write-Host "  Exe : $exe" -ForegroundColor Green
Write-Host "  Raccourci 'Facturation' cree sur le bureau." -ForegroundColor Green
Write-Host "  Pour livrer : copie tout le dossier dist/ vers le PC cible." -ForegroundColor Green
Write-Host "  Le mot de passe est requis au demarrage et reste connu de toi seul." -ForegroundColor Green
Write-Host "============================================================" -ForegroundColor Green
