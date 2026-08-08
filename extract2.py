import os, django, json
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'facturation.settings')
django.setup()
from packages.models import Package, PackageOption, option_principale, prix_ht_principal
from societe.models import Societe
from produits.models import Produit
soc = Societe.objects.first()
prods = Produit.objects.filter(societe=soc, obr_mode_envoye=soc.mode_actif).order_by('designation')
prods_json = [{'id': p.pk, 'code': p.code, 'designation': p.designation, 'prix': float(p.prix_vente or 0)} for p in prods]
print('PRODUITS=', json.dumps(prods_json))
packages = Package.objects.filter(societe=soc).order_by('position', 'nom')
pkgs = []
for p in packages:
    principale = option_principale(p)
    pkgs.append({
        'id': p.pk, 'nom': p.nom, 'position': p.position,
        'prix': float(prix_ht_principal(p) or 0),
        'lignes': [{'produit_id': l.produit_id, 'code': l.produit.code if l.produit_id else None, 'designation': l.produit.designation, 'quantite': float(l.quantite or 1)} for l in principale.lignes.select_related('produit').all()] if principale else [],
        'options': [{'id': o.pk, 'libelle': o.libelle, 'prix': float(o.prix_ht or 0), 'lignes': [{'produit_id': l.produit_id, 'code': l.produit.code if l.produit_id else None, 'designation': l.produit.designation, 'quantite': float(l.quantite or 1)} for l in o.lignes.select_related('produit').all()]} for o in p.options.filter(actif=True, est_upgrade=False).order_by('id').prefetch_related('lignes__produit')],
    })
print('PACKAGES_REF=', json.dumps(pkgs))
print('--- upgrade options ---')
for o in PackageOption.objects.filter(est_upgrade=True).select_related('package', 'package_reference'):
    print(o.pk, '| pkg=', o.package.pk, o.package.nom, '| ref=', o.package_reference_id, '| libelle=', o.libelle, '| prix=', o.prix_ht, '| lignes=', [(l.produit.code, l.quantite) for l in o.lignes.select_related('produit').all()])
print('--- OPTIONS platinum PRO (pk=5) ---')
for opt in Package.objects.get(pk=5).options.all().order_by('est_upgrade','id').prefetch_related('lignes__produit'):
    print(opt.pk, '| upg=', opt.est_upgrade, '| ref=', opt.package_reference_id, '| libelle=', opt.libelle, '| prix=', opt.prix_ht, '| lignes=', [(l.produit_id, l.produit.code, l.quantite) for l in opt.lignes.select_related('produit').all()])
