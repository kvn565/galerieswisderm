# seed_packages.py
# Script unique : importe les packages ET les produits de test depuis galeriearcades.xlsx.
# Usage : python seed_packages.py
# Idempotent : relançable sans risque (les données du même nom sont réécrites).

import os
import re
import sys
from decimal import Decimal, InvalidOperation

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'facturation.settings')

import django
django.setup()

from openpyxl import load_workbook
from django.db.models import Max
from societe.models import Societe
from categories.models import Categorie
from taux.models import TauxTVA
from produits.models import Produit
from packages.models import Package, PackageOption, PackageOptionLigne

EXCEL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'galeriearcades.xlsx')

# Corrections de noms (typos de l'Excel)
RENAMES = {
    'PLATMUM VIP':  'platinum VIP',
    'PLATMUM PRO':  'platinum PRO',
}

# Ordre d'affichage par grandeur décroissante (position 1 = le plus grand)
POSITIONS = {
    'SUPREME':       1,
    'PLATINUM VIP':  2,
    'PLATINUM PRO':  3,
    'GOLD':          4,
    'SILVER':        5,
    'BUSINESS':      6,
    'BRONZE':        7,
    'FAST START':    8,
}

# Produits du tableau (dérivés de la note : SFACTOR = 3SXTRACAFFE = HTL = 455 000 ; SHYDRO = 2 400 000)
PRODUCTS = [
    {'code': 'SFACTOR',     'designation': 'SFACTOR',     'prix_vente': '455000'},
    {'code': 'SHYDRO',      'designation': 'SHYDRO',      'prix_vente': '2400000'},
    {'code': '3SXTRACAFFE', 'designation': '3SXTRACAFFE', 'prix_vente': '455000'},
    {'code': 'HTL',         'designation': 'HTL',         'prix_vente': '455000'},
]

# Clés produit reconnues dans les compositions de l'Excel (ordre important)
PRODUCT_KEYWORDS = [
    ('SHYDRO', 'SHYDRO'),
    ('3SXTRACAFFE', '3SXTRACAFFE'),
    ('SXTRACAFFE', '3SXTRACAFFE'),
    ('HTL', 'HTL'),
    ('SFACTOR', 'SFACTOR'),
]


def parse_prix(value):
    """Additionne tous les nombres d'une valeur (ex : '5200000 +130 000' → 5330000)."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        s = str(value)
    else:
        s = str(value).replace('\u00a0', ' ').replace(' ', '')
    total = Decimal('0')
    for m in re.finditer(r'\d+(?:[.,]\d+)?', s):
        try:
            total += Decimal(m.group(0).replace(',', '.'))
        except InvalidOperation:
            continue
    return total if total else None


def parse_composition(text):
    """Retourne [(code_produit, quantite)] depuis un libellé de composition."""
    part = str(text).upper().split('=')[0]
    lignes = []
    for segment in re.split(r'[+]', part):
        segment = segment.strip()
        if not segment:
            continue
        qty = 1
        m = re.match(r'(\d+)', segment)
        if m:
            qty = int(m.group(1))
        for token, key in PRODUCT_KEYWORDS:
            if token in segment:
                if key == '3SXTRACAFFE' and 'DE' not in segment:
                    # Ex : « 198 SXTRACAFFE » = 198 capsules = 66 packs de 3 capsules
                    qty = max(1, round(qty / 3))
                lignes.append((key, qty))
                break
    return lignes


def lire_lignes_excel():
    """Retourne la liste des (package_nom, libelle, prix_ht) du bloc de données."""
    wb = load_workbook(EXCEL_PATH, data_only=True)
    ws = wb['Feuil1']

    lignes = []
    package_courant = None
    for row in ws.iter_rows(min_row=6, max_row=22, values_only=True):
        pkg = row[1]
        if pkg is not None and str(pkg).strip():
            package_courant = str(pkg).strip()
            package_courant = RENAMES.get(package_courant.upper(), package_courant)
        libelle = row[2]
        prix = parse_prix(row[3])
        if not package_courant or not libelle:
            continue
        lignes.append((package_courant, str(libelle).strip(), prix))
    return lignes


def main():
    societe = Societe.objects.first()
    if not societe:
        print("Aucune société trouvée dans la base. Abandon.")
        sys.exit(1)

    lignes = lire_lignes_excel()
    if not lignes:
        print("Aucune ligne lue depuis l'Excel. Abandon.")
        sys.exit(1)

    # ── 1. Catégorie par défaut ──
    categorie, _ = Categorie.objects.get_or_create(
        societe=societe, nom='PACKAGES', obr_mode_envoye=societe.mode_actif,
        defaults={'description': 'Produits des packages par défaut (galeriearcades).'},
    )
    print(f"Catégorie : « {categorie.nom} » (mode {categorie.obr_mode_envoye})")

    # ── 2. Taux TVA par défaut (0% + 18%) ──
    for nom, valeur in (('Exonéré', '0'), ('TVA 18%', '18')):
        TauxTVA.objects.get_or_create(
            societe=societe, nom=nom, obr_mode_envoye=societe.mode_actif,
            defaults={'valeur': valeur},
        )
    print("Taux TVA : « Exonéré » 0% et « TVA 18% » 18%")

    # ── 3. Produits de test (mode hors ligne) ──
    produits = {}
    for p in PRODUCTS:
        produit, _ = Produit.objects.get_or_create(
            societe=societe, code=p['code'], obr_mode_envoye=societe.mode_actif,
            defaults={
                'categorie':  categorie,
                'designation': p['designation'],
                'unite':       'PIECE',
                'prix_vente':  p['prix_vente'],
            },
        )
        produits[p['code']] = produit
        print(f"Produit : « {produit.designation} » prix {produit.prix_vente} — mode {produit.obr_mode_envoye}")

    # ── 4. Packages + options + lignes ──
    ordre = {}
    for nom, libelle, prix in lignes:
        ordre.setdefault(nom, []).append((libelle, prix))

    total_options = 0
    total_lignes = 0
    for nom, options in ordre.items():
        package, _ = Package.objects.get_or_create(societe=societe, nom=nom)
        package.actif = True
        package.description = 'Package par défaut importé depuis galeriearcades.xlsx.'
        position = POSITIONS.get(nom.upper(), 0)
        if not position:
            position = (Package.objects.filter(societe=societe).aggregate(max=Max('position'))['max'] or 0) + 1
        package.position = position
        package.save()

        package.options.all().delete()
        for libelle, prix in options:
            option = PackageOption.objects.create(
                package=package,
                libelle=libelle,
                prix_ht=prix if prix is not None else Decimal('0'),
                actif=True,
            )
            total_options += 1
            for code, qte in parse_composition(libelle):
                PackageOptionLigne.objects.create(
                    option=option, produit=produits[code], quantite=qte,
                )
                total_lignes += 1
        print(f"  Package « {nom} » : {len(options)} option(s)")

    print(f"\nTerminé : {len(ordre)} package(s), {total_options} option(s), {total_lignes} ligne(s) "
          f"pour la société « {societe.nom} » (mode {societe.mode_actif}).")


if __name__ == '__main__':
    main()
