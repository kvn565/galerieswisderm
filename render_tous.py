import os, django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'facturation.settings')
django.setup()
from django.test import Client
from django.contrib.auth import get_user_model
from packages.models import Package, PackageOption

U = get_user_model()
u = U.objects.filter(is_superuser=True).first()
u.set_password('test1234'); u.save()
c = Client(); c.login(username=u.username, password='test1234')

packages = list(Package.objects.all().order_by('position'))
print('nb packages:', len(packages))
for p in packages:
    upgs = PackageOption.objects.filter(package=p, est_upgrade=True).count()
    print('pkg', p.pk, '|', p.nom, '| options upgrade:', upgs)
    r = c.get('/superadmin/packages/%d/modifier/' % p.pk)
    if r.status_code != 200:
        print('   ERREUR status', r.status_code)
        continue
    open('C:/Users/Alain Kay/AppData/Local/Temp/opencode/page_pkg_%d.html' % p.pk, 'w', encoding='utf-8').write(r.content.decode('utf-8'))
print('pages enregistrées')
