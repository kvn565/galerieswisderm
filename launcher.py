# -*- coding: utf-8 -*-
"""
Lanceur de l'application Facturation (version protégée par mot de passe).

- Développement :  python launcher.py   (sans build_code : lance directement)
- Exe figé (PyInstaller onefile) :
    1. Demande le mot de passe de protection (connu du propriétaire)
    2. Déchiffre le code AES-256 dans un dossier temporaire
    3. Lance le serveur + ouvre le navigateur en mode application autonome
       (Chrome/Edge --app) + petite fenêtre de contrôle (URL, réseau, arrêt)

SANS le bon mot de passe : l'application refuse de démarrer.
La base (db.sqlite3), media/ et logs/ vivent DANS le dossier de l'exe.
"""
import os
import sys
import json
import base64
import shutil
import socket
import subprocess
import threading
import tempfile
import time
import urllib.request

FROZEN = getattr(sys, 'frozen', False)

DEFAULT_PORT = 8000
MAX_PORT_ATTEMPTS = 10


def app_dir():
    if FROZEN:
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def bundle_dir():
    return os.path.join(getattr(sys, '_MEIPASS', app_dir()), 'build_code')


def lan_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(1)
        s.connect(('8.8.8.8', 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return '127.0.0.1'


def find_browser():
    candidates = []
    for env in ('PROGRAMFILES', 'PROGRAMFILES(X86)', 'LOCALAPPDATA'):
        root = os.environ.get(env)
        if not root:
            continue
        candidates.append(os.path.join(root, r'Google\Chrome\Application\chrome.exe'))
        candidates.append(os.path.join(root, r'Microsoft\Edge\Application\msedge.exe'))
        candidates.append(os.path.join(root, r'Google\Application\chrome.exe'))
    for c in candidates:
        if os.path.exists(c):
            return c
    return None


def open_app_window(url):
    browser = find_browser()
    if browser:
        try:
            subprocess.Popen([browser, '--app=' + url])
            return
        except Exception:
            pass
    import webbrowser
    webbrowser.open(url)


# ─────────────────────────────────────────────────────────────────
#  PROTECTION PAR MOT DE PASSE (code chiffré AES-256)
# ─────────────────────────────────────────────────────────────────

def ask_password():
    """Demande le mot de passe (console en dev, boîte de dialogue en exe).

    Si la variable d'environnement FACTURATION_PASSWORD est définie, elle est
    utilisée automatiquement (utile pour l'automatisation ; il faut quand même
    connaître le bon mot de passe pour que le déchiffrement réussisse).
    """
    auto = os.environ.get('FACTURATION_PASSWORD')
    if auto:
        return auto
    if not FROZEN:
        import getpass
        return getpass.getpass('Mot de passe de protection du code : ')
    try:
        import tkinter as tk
    except Exception:
        return None
    result = {'value': None}

    def on_ok(event=None):
        result['value'] = entry.get()
        root.destroy()

    root = tk.Tk()
    root.title('Facturation — Mot de passe')
    root.geometry('340x150')
    root.resizable(False, False)
    tk.Label(root, text='Entrez le mot de passe de protection :',
             font=('Segoe UI', 11)).pack(pady=(24, 8))
    entry = tk.Entry(root, show='*', font=('Segoe UI', 12), width=28)
    entry.pack(pady=(0, 12))
    entry.focus_set()
    entry.bind('<Return>', on_ok)
    tk.Button(root, text='Démarrer', command=on_ok, width=14,
              bg='#0d3c8a', fg='white', relief='flat').pack()
    root.mainloop()
    return result['value']


def show_error(message):
    if not FROZEN:
        print(message)
        return
    try:
        import tkinter as tk
        from tkinter import messagebox
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror('Facturation', message)
        root.destroy()
    except Exception:
        pass


def decrypt_bundle(bundle, manifest_path, password):
    """Déchiffre tout le code dans un dossier temporaire. None si mauvais mot de passe."""
    try:
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
        from cryptography.fernet import Fernet
    except Exception as e:
        show_error('Bibliothèque de chiffrement introuvable : %s' % e)
        return None

    tmp = None
    try:
        with open(manifest_path, 'r', encoding='utf-8') as fh:
            manifest = json.load(fh)
        salt = base64.b64decode(manifest['salt'])
        kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32,
                         salt=salt, iterations=manifest['iterations'])
        key = base64.urlsafe_b64encode(kdf.derive(password.encode('utf-8')))
        cipher = Fernet(key)

        tmp = tempfile.mkdtemp(prefix='facturation_')
        for rel in manifest['files']:
            enc_path = os.path.join(bundle, rel + '.enc')
            with open(enc_path, 'rb') as fh:
                token = fh.read()
            data = cipher.decrypt(token)
            out = os.path.join(tmp, rel)
            os.makedirs(os.path.dirname(out), exist_ok=True)
            with open(out, 'wb') as fh:
                fh.write(data)
        return tmp
    except Exception:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)
        return None


def prepare_code():
    """Déchiffre le code si le bundle existe. Retourne le dossier déchiffré ou None."""
    bundle = bundle_dir()
    manifest_path = os.path.join(bundle, 'manifest.json')
    if not os.path.exists(manifest_path):
        if FROZEN:
            show_error('Fichiers de code introuvables (build_code manquant).')
            sys.exit(1)
        return None  # dev : exécution depuis les sources

    password = ask_password()
    if not password:
        show_error('Aucun mot de passe saisi. Application arrêtée.')
        sys.exit(1)
    code_dir = decrypt_bundle(bundle, manifest_path, password)
    if code_dir is None:
        show_error('Mot de passe incorrect. Application arrêtée.')
        sys.exit(1)
    sys.path.insert(0, code_dir)
    return code_dir


def wait_http(url, timeout=30):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2):
                return True
        except Exception:
            time.sleep(0.5)
    return False


def run_migrations():
    import django
    django.setup()
    from django.core.management import call_command
    call_command('migrate', '--noinput', verbosity=0)


def start_server(port):
    from waitress import create_server
    from django.core.wsgi import get_wsgi_application

    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'facturation.settings')
    application = get_wsgi_application()
    server = create_server(application, host='0.0.0.0', port=port, threads=8)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    return server


def add_firewall_rule(port):
    rule = 'Facturation App %s' % port
    try:
        existing = subprocess.run(
            ['netsh', 'advfirewall', 'firewall', 'show', 'rule', 'name=%s' % rule],
            capture_output=True, text=True, creationflags=0x08000000,
        )
        if 'No rules match' in existing.stdout:
            subprocess.run(
                ['netsh', 'advfirewall', 'firewall', 'add', 'rule',
                 'name=%s' % rule, 'dir=in', 'action=allow', 'protocol=TCP',
                 'localport=%d' % port],
                capture_output=True, text=True, creationflags=0x08000000,
            )
        return True
    except Exception:
        return False


def main():
    base = app_dir()
    os.environ['FACTURATION_RUN_DIR'] = base
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'facturation.settings')
    for folder in ('logs', 'media'):
        os.makedirs(os.path.join(base, folder), exist_ok=True)

    code_dir = None
    try:
        code_dir = prepare_code()
        run_migrations()

        port = DEFAULT_PORT
        server = None
        for attempt in range(MAX_PORT_ATTEMPTS):
            try:
                server = start_server(port)
                break
            except OSError:
                port += 1
        if server is None:
            print('Aucun port disponible')
            sys.exit(1)

        local_url = 'http://127.0.0.1:%d' % port
        if wait_http(local_url):
            open_app_window(local_url)

        if FROZEN:
            show_control_window(server, port, local_url)
        else:
            print('App lancée : %s' % local_url)
            print('Réseau local : http://%s:%d  (Ctrl+C pour arrêter)' % (lan_ip(), port))
            try:
                while True:
                    time.sleep(1)
            except KeyboardInterrupt:
                server.close()
    except SystemExit:
        raise
    except Exception as exc:
        import traceback
        tb = traceback.format_exc()
        try:
            with open(os.path.join(base, 'logs', 'erreur.log'), 'a', encoding='utf-8') as fh:
                fh.write('\n==== %s ====\n%s\n' % (time.strftime('%Y-%m-%d %H:%M:%S'), tb))
        except Exception:
            pass
        show_error('Erreur au démarrage :\n%s\n\nDétails : logs/erreur.log' % exc)
        sys.exit(1)
    finally:
        if code_dir:
            shutil.rmtree(code_dir, ignore_errors=True)


def show_control_window(server, port, local_url):
    try:
        import tkinter as tk
        from tkinter import font as tkfont
    except Exception:
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            server.close()
        return

    ip = lan_ip()

    def reopen():
        open_app_window(local_url)

    def stop():
        server.close()
        root.after(50, root.destroy)

    def firewall():
        if add_firewall_rule(port):
            lbl_reseau.config(text='Réseau autorisé (http://%s:%d)' % (ip, port), fg='#1a6b3a')
        else:
            lbl_reseau.config(text='Cliquer sur "Autoriser" dans la fenêtre Windows', fg='#b71c1c')

    root = tk.Tk()
    root.title('Facturation — Application')
    root.geometry('360x230')
    root.resizable(False, False)
    for candidate in (
        os.path.join(app_dir(), 'icone.ico'),
        os.path.join(getattr(sys, '_MEIPASS', app_dir()), 'assets', 'icone.ico'),
        os.path.join(app_dir(), 'assets', 'icone.ico'),
    ):
        if os.path.exists(candidate):
            try:
                root.iconbitmap(candidate)
            except Exception:
                pass
            break

    title_font = tkfont.Font(family='Segoe UI', size=13, weight='bold')
    lbl_font = tkfont.Font(family='Segoe UI', size=10)
    small_font = tkfont.Font(family='Segoe UI', size=9)

    tk.Label(root, text='Facturation', font=title_font, fg='#0d3c8a').pack(pady=(16, 2))
    tk.Label(root, text='Application lancée en arrière-plan.', font=small_font, fg='#8a9aaa').pack()

    row1 = tk.Frame(root)
    row1.pack(pady=(12, 0))
    tk.Label(row1, text='Ce PC : ', font=lbl_font).pack(side='left')
    tk.Label(row1, text=local_url, font=lbl_font, fg='#0d3c8a', cursor='hand2').pack(side='left')

    row2 = tk.Frame(root)
    row2.pack(pady=(4, 0))
    tk.Label(row2, text='Réseau : ', font=lbl_font).pack(side='left')
    lbl_reseau = tk.Label(row2, text='http://%s:%d' % (ip, port), font=lbl_font, fg='#0d3c8a')
    lbl_reseau.pack(side='left')

    btns = tk.Frame(root)
    btns.pack(pady=12)
    tk.Button(btns, text='Ouvrir', command=reopen, width=12,
              bg='#0d3c8a', fg='white', relief='flat', font=lbl_font).pack(side='left', padx=4)
    tk.Button(btns, text='Autoriser réseau', command=firewall, width=16,
              bg='#e8f1ff', fg='#0d3c8a', relief='flat', font=lbl_font).pack(side='left', padx=4)
    tk.Button(btns, text='Quitter', command=stop, width=10,
              bg='#fdecea', fg='#b71c1c', relief='flat', font=lbl_font).pack(side='left', padx=4)

    root.protocol('WM_DELETE_WINDOW', stop)
    root.mainloop()


if __name__ == '__main__':
    main()
