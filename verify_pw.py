import os, django, sqlite3
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'facturation.settings')
django.setup()
from django.contrib.auth.hashers import check_password
for path in ['db.sqlite3', 'dist/db.sqlite3']:
    c = sqlite3.connect(path)
    pw = c.execute("select password from superadmin_utilisateur where username='admin'").fetchone()[0]
    c.close()
    print(path, '-> Admin@2026 valide:', check_password('Admin@2026', pw))
