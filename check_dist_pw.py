import sqlite3, hashlib
from django.contrib.auth.hashers import check_password
for path in ['db.sqlite3', 'dist/db.sqlite3']:
    print('====', path, '====')
    c = sqlite3.connect(path)
    rows = c.execute("select id, username, password from superadmin_utilisateur").fetchall()
    for rid, uname, pw in rows:
        # tester quelques mots de passe possibles
        for cand in ['Admin@2026', 'admin', 'test1234', 'test123', '1234', 'Admin2026', 'admin@2026']:
            if check_password(cand, pw):
                print('  ', uname, '<- mot de passe valide:', cand)
    c.close()
