import os, django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'facturation.settings')
django.setup()
from superadmin.models import Utilisateur
u = Utilisateur.objects.get(username='admin')
u.set_password('Admin@2026')
u.save()
print('source OK, check Admin@2026 =', u.check_password('Admin@2026'))
