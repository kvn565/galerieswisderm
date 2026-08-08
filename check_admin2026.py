import os, django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'facturation.settings')
django.setup()
from django.contrib.auth import authenticate
from superadmin.models import Utilisateur

pw = 'Admin@2026'
for u in Utilisateur.objects.all():
    print(u.username, '| is_active=', u.is_active, '| actif=', u.actif, '| check Admin@2026 =', u.check_password(pw))
print()
for username in ['admin', 'directeur', 'gerant_test']:
    u = authenticate(username=username, password=pw)
    print('authenticate', username, '->', u.username if u else 'None')
