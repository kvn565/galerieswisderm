import os, django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'facturation.settings')
django.setup()
from django.contrib.auth import authenticate
from superadmin.models import Utilisateur
for u in Utilisateur.objects.all():
    pw = u.password or ''
    print(u.username, '| hash prefix:', pw[:30], '| check "admin":', u.check_password('admin'), '| check "test1234":', u.check_password('test1234'), '| check "jobs_test_1234":', u.check_password('jobs_test_1234'))
# Test avec la base dist (copie)
from django.conf import settings
import django.db
# Test d'authentification complète
for username in ['admin', 'directeur', 'gerant_test']:
    u = authenticate(username=username, password='test1234')
    print('authenticate', username, 'test1234 ->', u)
