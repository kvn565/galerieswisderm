import os, django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'facturation.settings')
django.setup()
from packages.models import Package
print('=== Options normales actives par package (source = la liste cible doit les refléter) ===')
for p in Package.objects.all().order_by('position'):
    opts = p.options.filter(actif=True, est_upgrade=False).order_by('id')
    upg = p.options.filter(est_upgrade=True).count()
    print(f'pkg {p.pk} {p.nom}: options normales actives = {opts.count()} | upgrade = {upg}')
    for o in opts:
        print('    opt', o.pk, '|', o.libelle, '| lignes:', [(l.produit.code, l.quantite) for l in o.lignes.select_related("produit").all()])
