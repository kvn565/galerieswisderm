import json, os, django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'facturation.settings')
django.setup()
from societe.models import Societe
from produits.models import Produit
from packages.models import Package, option_principale, prix_ht_principal

soc = Societe.objects.first()
print('societe:', soc.id, soc.nom, 'mode_actif=', soc.mode_actif)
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
gold = Package.objects.get(pk=6)
opts = []
for opt in gold.options.all().order_by('est_upgrade', 'id').prefetch_related('lignes__produit'):
    opts.append({'id': opt.pk, 'libelle': opt.libelle, 'prix_ht': float(opt.prix_ht or 0), 'actif': opt.actif, 'est_upgrade': opt.est_upgrade, 'package_reference_id': opt.package_reference_id, 'lignes': [{'id': l.pk, 'produit_id': l.produit_id, 'code': l.produit.code if l.produit_id else None, 'quantite': float(l.quantite or 1)} for l in opt.lignes.all()]})
print('OPTIONS_JSON=', json.dumps(opts))
print('PKG_ID=6')
