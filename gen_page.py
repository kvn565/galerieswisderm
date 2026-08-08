import os, django, json, re
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'facturation.settings')
django.setup()
from societe.models import Societe
from produits.models import Produit
from packages.models import Package, option_principale, prix_ht_principal

soc = Societe.objects.first()
prods = Produit.objects.filter(societe=soc, obr_mode_envoye=soc.mode_actif).order_by('designation')
prods_json = [{'id': p.pk, 'code': p.code, 'designation': p.designation, 'prix': float(p.prix_vente or 0)} for p in prods]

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

pkg = Package.objects.get(pk=5)
opts = []
for opt in pkg.options.all().order_by('est_upgrade', 'id').prefetch_related('lignes__produit'):
    opts.append({'id': opt.pk, 'libelle': opt.libelle, 'prix_ht': float(opt.prix_ht or 0), 'actif': opt.actif, 'est_upgrade': opt.est_upgrade, 'package_reference_id': opt.package_reference_id, 'lignes': [{'id': l.pk, 'produit_id': l.produit_id, 'code': l.produit.code if l.produit_id else None, 'quantite': float(l.quantite or 1)} for l in opt.lignes.all()]})

html = open('templates/superadmin/package_form.html', encoding='utf-8').read()
m = re.search(r'<script>(.*?)</script>', html, re.S)
js = m.group(1)

prods_block = ''.join('    {id: %s, code: "%s", designation: "%s", prix: %s},\n' % (p['id'], p['code'].replace('"','\\"'), p['designation'].replace('"','\\"'), int(p['prix'])) for p in prods_json)
js = js.replace('{{ options_json|safe }}', json.dumps(opts))
js = js.replace('{{ packages_ref_json|safe }}', json.dumps(pkgs))
js = re.sub(r'{% for p in produits %}\n.*?{% endfor %}', prods_block, js, flags=re.S)
js = js.replace('{% if package %}{{ package.pk }}{% else %}null{% endif %}', '5')
js = js.replace("{% if package %}{% url 'superadmin:package_save_pk' package.pk %}{% else %}{% url 'superadmin:package_save' %}{% endif %}", "'/save/'")
js = js.replace("{% url 'superadmin:packages_liste' %}", "'/liste/'")

body = '''
<div id="options-container"></div>
<div id="options-empty" style="display:none;"></div>
<button id="btn-add-option"></button>
<form id="package-form">
  <input name="csrfmiddlewaretoken" value="x">
  <input id="pkg-nom" value="platinum PRO">
  <textarea id="pkg-desc"></textarea>
  <input type="checkbox" id="pkg-actif" checked>
</form>
'''
open('C:/Users/Alain Kay/AppData/Local/Temp/opencode/page_test.html','w',encoding='utf-8').write(body + '<script>\n' + js + '\n</script>')
print('OK page_test.html, js length', len(js))
