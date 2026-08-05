# WIBABI — Facturation OBR (Galerie Arcade)

Application de **facturation et de gestion commerciale** pour le Burundi, conforme aux exigences de
l'**OBR (Office Burundais des Recettes)**. Elle permet de gérer les produits, services, clients,
stocks, devis (proforma), factures et rapports, avec envoi automatique des documents à l'API OBR
(eBMS) en mode **TEST** ou **PRODUCTION**.

---

## Sommaire

1. [Présentation](#présentation)
2. [Fonctionnalités principales](#fonctionnalités-principales)
3. [Technologies utilisées](#technologies-utilisées)
4. [Installation et lancement (version source)](#installation-et-lancement-version-source)
5. [Application autonome (.exe)](#application-autonome-exe)
6. [Protection du code par mot de passe](#protection-du-code-par-mot-de-passe)
7. [Construire l'exe](#construire-lexe)
8. [Structure du projet](#structure-du-projet)
9. [Manuel utilisateur](#manuel-utilisateur)
10. [Dépannage](#dépannage)

---

## Présentation

**WIBABI** est une application web locale, mono-société, pensée pour être installée sur un PC et
utilisée depuis le navigateur (éventuellement sur le réseau local). Elle est préconfigurée pour la
société **Galerie Arcade** (NIF 4000000001).

Trois modes de fonctionnement OBR sont gérés, et les données de chaque mode sont **strictement
séparées** :

| Mode | Description |
|------|-------------|
| **HORS_LIGNE** | L'API OBR est désactivée (travail sans connexion). |
| **TEST** | Connexion à l'OBR en environnement de test (port 9443). |
| **PRODUCTION** | Connexion à l'OBR en environnement réel (port 8443). |

---

## Fonctionnalités principales

- **Authentification et rôles** : Superadmin (administration), Directeur (gestion complète),
  employés avec **droits granulaires** (stock, facturation PNB / FDNB / particuliers, devis, rapports).
- **Société** : coordonnées, logo, mentions légales, pied de page des factures, paramètres SMTP Gmail,
  configuration OBR (comptes API, centre fiscal, TVA / Taxe de consommation / PFL).
- **Catalogue** : catégories, taux de TVA, fournisseurs, **produits** (local / importé, référence DMC,
  rubrique tarifaire, prix HT / TTC) et **services**.
- **Stock** : entrées (normale, retour, inventaire, ajustement, transfert…), sorties (vente, perte,
  vol, casse, désuétude…), stock disponible par produit, envoi des mouvements à l'OBR.
- **Clients** : types (Particulier, Société locale, Société étrangère), NIF, adresse complète,
  package détenu, vérification TIN auprès de l'OBR.
- **Packages / forfaits** : packages hiérarchisés (SUPREME → FAST START), options avec prix HT,
  lignes produits, **options d'upgrade** (prix = package cible − package détenu).
- **Devis / Proforma** : numérotation automatique `PROFORMA/n/année`, validité +30 jours, statuts
  (Brouillon, En attente, Validé, Refusé, Expiré, Transformé), PDF imprimable, envoi par e-mail,
  vue publique par lien (UUID), **transformation en facture**.
- **Facturation** : factures normales (**FN**) et avoirs (**FA**), modes de paiement (Caisse, Banque,
  Crédit, Autres), TVA calculée avec troncature à 3 décimales, montant en lettres (français),
  **QR code fiscal**, impression **A4 / POS**, envoi automatique à l'OBR avec file d'attente et
  relances, annulation et restauration du stock.
- **Rapports** : entrées/achats, sorties/ventes, stock actuel, facturation, coût du stock vendu —
  avec exports **PDF** et **Excel**.
- **Administration** : tableau de bord, gestion des utilisateurs, sauvegardes (dumpdata), import de
  factures depuis Excel, suivi du stock global, réinitialisation.

---

## Technologies utilisées

- **Python 3.12**
- **Django 5.1.7** (SQLite, WhiteNoise pour les fichiers statiques)
- **Waitress** — serveur WSGI de production
- **WeasyPrint** — génération de PDF (devis, factures)
- **ReportLab** — exports PDF des rapports
- **OpenPyXL** — exports Excel
- **cryptography** — chiffrement AES-256 (protection du code)
- **qrcode / Pillow** — QR codes fiscaux
- **PyInstaller** — empaquetage en exécutable unique
- **Tkinter** — boîtes de dialogue (mot de passe, fenêtre de contrôle)

---

## Installation et lancement (version source)

### Prérequis

- Python 3.12 installé et accessible (`python --version`).
- (Recommandé) GTK3-Runtime 64 bits pour les PDF WeasyPrint :
  https://github.com/nicmav/gtk3-runtime/releases

### Installation

```powershell
pip install -r requirements.txt
python manage.py migrate
```

### Création des comptes par défaut

Un script de démarrage crée la société, le superadmin et le directeur :

```powershell
python manage.py shell -c "exec(open('seed.py', encoding='utf-8').read())"   # si présent
```

Comptes par défaut (à changer impérativement en production) :

| Rôle | Identifiant | Mot de passe |
|------|-------------|--------------|
| Superadmin | `admin` | `Admin@2026` |
| Directeur | `directeur` | `Directeur@2026` |

### Lancement en développement

```powershell
python manage.py runserver
```

Ouvrir http://127.0.0.1:8000 — redirection vers la page de connexion.

### Lancement en réseau local (sans Python sur le PC cible)

Double-cliquer sur **`demarrer_reseau.bat`** (ou utiliser l'exe autonome, cf. ci-dessous).

---

## Application autonome (.exe)

Le dossier **`dist/`** contient une application autonome : copier **tout le dossier** sur le PC
cible (exe 73 Mo + GTK pour les PDF + base de données).

### Premier démarrage

1. Double-cliquer sur `Facturation.exe` ou sur le raccourci bureau **« Facturation »**.
2. Saisir le **mot de passe de protection du code** (communiqué par le propriétaire).
3. L'application :
   - déchiffre le code en mémoire (dossier temporaire supprimé à la fermeture) ;
   - applique les migrations nécessaires ;
   - démarre le serveur local (port 8000, ou suivant si occupé) ;
   - ouvre le navigateur en **mode application autonome** (`--app`) ;
   - affiche une **fenêtre de contrôle** : adresse « Ce PC », adresse **Réseau** (LAN),
     boutons **Ouvrir**, **Autoriser réseau** (pare-feu Windows), **Quitter**.

> Le **mot de passe n'est jamais stocké** : sans lui, l'application refuse de démarrer et le code
> reste illisible. `db.sqlite3`, `media/` et `logs/` sont créés à côté de l'exe.

### Accès depuis un autre PC du réseau

- Sur le PC serveur, cliquer **« Autoriser réseau »** dans la fenêtre de contrôle.
- Sur l'autre PC, ouvrir le navigateur et saisir `http://<IP-LAN>:8000`
  (ex. `http://192.168.1.97:8000`).

---

## Protection du code par mot de passe

Le code source est chiffré en **AES-256** (Fernet + PBKDF2-HMAC, 400 000 itérations) par
`crypter_code.py` : les fichiers `.py` sont transformés en `.enc` dans `build_code/` avec un
`manifest.json` (sel et itérations). Le mot de passe n'est stocké **nulle part**.

```powershell
python crypter_code.py "TonMotDePasse"
```

En cas de perte du mot de passe, les fichiers chiffrés sont **irrécupérables** — conservez une
copie des sources originales.

---

## Construire l'exe

Le script `construire_exe.ps1` enchaîne : chiffrement du code → packaging PyInstaller onefile →
copie de la base, du GTK et des dossiers media/logs → création du raccourci bureau.

```powershell
powershell -ExecutionPolicy Bypass -File construire_exe.ps1 -MotDePasse "TonVraiMDP"
```

> Le mot de passe passé au script sert à **chiffrer** le code ; c'est celui que l'utilisateur
> devra saisir au premier démarrage de l'exe.

Raccourcis manuels : `creer_raccourci.ps1` (icône bureau), `generer_icone.py` (icône `assets/icone.ico`).

---

## Structure du projet

```
facture_arcadegalerie/
├── manage.py                 # Point d'entrée Django
├── facturation/              # Configuration du projet (settings, urls)
├── accounts/                 # Connexion / déconnexion / profil
├── superadmin/               # Espace admin : utilisateurs, backup, import, OBR, packages
├── equipe/                   # Gestion de l'équipe par le Directeur
├── societe/                  # Société, configuration OBR, SMTP, logo
├── categories/               # Catégories de produits
├── taux/                     # Taux de TVA
├── fournisseurs/             # Fournisseurs
├── produits/                 # Produits (local / importé) + API OBR
├── services/                 # Services
├── stock/                    # Entrées / sorties de stock + API OBR
├── clients/                  # Clients, types de clients, packages détenus
├── devis/                    # Devis / proforma (PDF, e-mail, lien public)
├── facturer/                 # Factures FN/FA, OBR, impression A4/POS
├── rapports/                 # Rapports et exports PDF / Excel
├── packages/                 # Forfaits, options, upgrade
├── templates/                # Gabarits HTML
├── static/                   # CSS / JS
├── build_code/               # Code chiffré (livré dans l'exe)
├── launcher.py               # Lanceur autonome (mot de passe, serveur, navigateur)
├── crypter_code.py           # Chiffrement AES-256 du code
├── construire_exe.ps1        # Construction de l'exe
├── demarrer_reseau.bat       # Lancement réseau local
├── db.sqlite3                # Base de données SQLite
└── dist/                     # Application autonome livrable (exe + GTK + db)
```

---

## Manuel utilisateur

Le manuel complet au format PDF est généré par `generer_manuel.py` :

```powershell
python generer_manuel.py
```

Il produit **`MANUEL_UTILISATEUR.pdf`** (guide pas à pas : connexion, rôles, équipe, société,
catalogue, stock, clients, devis, facturation, rapports, administration, dépannage).

---

## Dépannage

| Problème | Solution |
|----------|----------|
| « AppRegistryNotReady » au démarrage de l'exe | Utiliser une version reconstruite (le fix `django.setup()` est intégré). |
| L'exe ne répond pas | Consulter `logs/erreur.log` à côté de l'exe. |
| Port 8000 occupé | L'application utilise automatiquement le port libre suivant. |
| PDF WeasyPrint absents | Vérifier que le dossier GTK (GTK3-Runtime) est copié à côté de l'exe. |
| Mot de passe oublié | Impossible de déchiffrer `build_code/` — reconstruire depuis les sources. |
| Connexion refusée « compte désactivé » | Demander au Directeur de réactiver le compte. |
