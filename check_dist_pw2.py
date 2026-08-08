import os, django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'facturation.settings')
django.setup()
import sqlite3
from django.contrib.auth.hashers import check_password
for path in ['db.sqlite3', 'dist/db.sqlite3']:
    print('====', path, '====')
    c = sqlite3.connect(path)
    rows = c.execute("select id, username, password from superadmin_utilisateur").fetchall()
    for rid, uname, pw in rows:
        found = []
        for cand in ['Admin@2026', 'admin', 'test1234', 'test123', '1234', 'Admin2026', 'admin@2026', 'jobs_test_1234']:
            try:
                if check_password(cand, pw):
                    found.append(cand)
            except Exception as e:
                found.append('ERR:' + str(e))
        print('  ', uname, '->', found)
    c.close()
