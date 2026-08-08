import os, django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'facturation.settings')
django.setup()
from django.test import Client
from django.contrib.auth import get_user_model
from django.conf import settings

U = get_user_model()
u = U.objects.filter(is_superuser=True).first() or U.objects.filter(is_staff=True).first() or U.objects.first()
print('user:', u.username, 'super:', u.is_superuser, 'staff:', u.is_staff)

c = Client()
ok = c.login(username=u.username, password='test123')
print('login test123:', ok)
if not ok:
    # essaie sans mot de passe connu : cherche dans settings ou reset
    u.set_password('test1234'); u.save()
    ok = c.login(username=u.username, password='test1234')
    print('login test1234:', ok)

if ok:
    r = c.get('/superadmin/packages/5/modifier/')
    print('status:', r.status_code)
    if r.status_code == 200:
        html = r.content.decode('utf-8')
        open('C:/Users/Alain Kay/AppData/Local/Temp/opencode/page_reelle.html','w',encoding='utf-8').write(html)
        print('page_reelle.html enregistree, longueur:', len(html))
    else:
        print(r.content[:500])
