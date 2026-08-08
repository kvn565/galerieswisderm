import sqlite3, shutil, os, django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'facturation.settings')
django.setup()
from django.contrib.auth.hashers import make_password
h = make_password('Admin@2026')
conn = sqlite3.connect('dist/db.sqlite3')
cur = conn.cursor()
cur.execute("update superadmin_utilisateur set password=? where username='admin'", (h,))
conn.commit()
row = cur.execute("select username, password from superadmin_utilisateur where username='admin'").fetchone()
conn.close()
print('dist admin hash mis à jour:', row[0], '| prefix:', row[1][:30])
print('ligne modifiée:', cur.rowcount)
