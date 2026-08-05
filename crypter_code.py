# -*- coding: utf-8 -*-
"""
Chiffre tout le code de l'application avec un mot de passe (AES-256).

Usage :
    python crypter_code.py              # demande le mot de passe
    python crypter_code.py MONMOTDEPASSE

Résultat : build_code/  contient les fichiers .enc (illisibles) + manifest.json.
Le mot de passe n'est PAS stocké : à l'exécution, l'application demande le
mot de passe, en dérive la clé et déchiffre en mémoire (dossier temporaire).

SANS le mot de passe : l'application refuse de démarrer et le code est
illisible (AES-256).
"""
import os
import sys
import json
import base64
import shutil
import getpass
import secrets

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.fernet import Fernet

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, 'build_code')
PACKAGES = [
    'accounts', 'categories', 'clients', 'devis', 'equipe', 'facturation',
    'facturer', 'fournisseurs', 'packages', 'produits', 'rapports',
    'services', 'societe', 'stock', 'superadmin', 'taux',
]
SKIP_DIRS = {'__pycache__'}
ITERATIONS = 400000


def collect_files():
    files = []
    for pkg in PACKAGES:
        base = os.path.join(ROOT, pkg)
        if not os.path.isdir(base):
            print('AVERTISSEMENT : package introuvable, ignoré :', pkg)
            continue
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
            for fn in filenames:
                if fn.endswith('.py'):
                    rel = os.path.relpath(os.path.join(dirpath, fn), ROOT)
                    files.append(rel.replace(os.sep, '/'))
    return sorted(files)


def main():
    if len(sys.argv) > 1:
        password = sys.argv[1]
    else:
        password = getpass.getpass('Mot de passe de protection du code : ')
        if not password:
            print('Mot de passe vide interdit.')
            sys.exit(1)
        confirm = getpass.getpass('Confirmation : ')
        if password != confirm:
            print('Les mots de passe ne correspondent pas.')
            sys.exit(1)

    salt = secrets.token_bytes(16)
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32,
                     salt=salt, iterations=ITERATIONS)
    key = base64.urlsafe_b64encode(kdf.derive(password.encode('utf-8')))
    cipher = Fernet(key)

    files = collect_files()
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)

    manifest = {
        'salt': base64.b64encode(salt).decode('ascii'),
        'iterations': ITERATIONS,
        'files': files,
    }

    for rel in files:
        src = os.path.join(ROOT, rel)
        dst = os.path.join(OUT, rel + '.enc')
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(src, 'rb') as fh:
            token = cipher.encrypt(fh.read())
        with open(dst, 'wb') as fh:
            fh.write(token)

    with open(os.path.join(OUT, 'manifest.json'), 'w', encoding='utf-8') as fh:
        json.dump(manifest, fh)

    print('OK : %d fichiers chiffrés (AES-256) dans build_code/' % len(files))
    print('Le mot de passe n\'est stocké nulle part. Garde-le précieusement.')


if __name__ == '__main__':
    main()
