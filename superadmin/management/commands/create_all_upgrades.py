# -*- coding: utf-8 -*-
"""
Crée toutes les options d'upgrade manquantes entre les packages consécutifs.
Les packages sont ordonnés par position (1 = le plus grand).

Hiérarchie actuelle :
  1. supreme (66 SFACTORS) - 22,100,000
  2. platinum VIP (42 SFACTORS) - 14,950,000
  3. platinum PRO (28 SFACTORS) - 9,750,000
  4. gold (14 SFACTORS) - 5,200,000
  5. silver (6 SFACTORS) - 2,275,000
  6. Business (4 SFACTORS) - 1,650,000
  6. BRONZE (2 SFACTORS) - 910,000
  8. Fast start (1 SFACTOR) - 455,000

Upgrades existants :
  - GOLD -> platinum PRO (14 SFACTORS, 4,550,000)
  - BRONZE -> Business (2 SFACTORS, 740,000)

Upgrades à créer :
  - Fast start -> BRONZE (1 SFACTOR, 455,000)
  - BRONZE -> silver (4 SFACTORS, 1,365,000)
  - silver -> gold (8 SFACTORS, 2,925,000)
  - platinum PRO -> platinum VIP (14 SFACTORS, 5,200,000)
  - platinum VIP -> supreme (24 SFACTORS, 7,150,000)
"""
from decimal import Decimal
from django.core.management.base import BaseCommand
from packages.models import Package, PackageOption, PackageOptionLigne, option_principale, prix_ht_principal
from produits.models import Produit
from societe.models import Societe


class Command(BaseCommand):
    help = "Crée toutes les options d'upgrade manquantes entre packages consécutifs."

    def handle(self, *args, **options):
        societe = Societe.objects.first()
        if not societe:
            self.stdout.write(self.style.ERROR("Aucune société trouvée."))
            return

        # Récupérer tous les packages triés par position
        packages = list(Package.objects.filter(societe=societe).order_by('position'))
        
        self.stdout.write("Packages trouvés :")
        for p in packages:
            principale = option_principale(p)
            prix = prix_ht_principal(p)
            lignes = ', '.join([f'{float(l.quantite)}x{l.produit.code}' for l in principale.lignes.select_related('produit').all()]) if principale else '—'
            self.stdout.write(f"  pos={p.position} | {p.nom} | prix_ht={float(prix)} | lignes=[{lignes}]")

        # Produit SFACTOR (base pour les calculs)
        sfactor = Produit.objects.filter(
            societe=societe, code='SFACTOR', obr_mode_envoye=societe.mode_actif
        ).first()
        if not sfactor:
            self.stdout.write(self.style.ERROR("SFACTOR introuvable dans le mode actif."))
            return

        # Définir les upgrades à créer : (package_cible_nom, package_reference_nom, qte_sfactor_diff)
        # Le package_cible est le package supérieur (position plus petit)
        # Le package_reference est le package inférieur (position plus grand)
        upgrades_a_creer = [
            # (cible, référence, quantité SFACTOR différence, libellé)
            ('BRONZE', 'Fast start', Decimal('1'), 'Mise à niveau Fast start -> BRONZE'),
            ('silver', 'BRONZE', Decimal('4'), 'Mise à niveau BRONZE -> silver'),
            ('gold', 'silver', Decimal('8'), 'Mise à niveau silver -> gold'),
            ('platinum VIP', 'platinum PRO', Decimal('14'), 'Mise à niveau platinum PRO -> platinum VIP'),
            ('supreme', 'platinum VIP', Decimal('24'), 'Mise à niveau platinum VIP -> supreme'),
        ]

        for cible_nom, ref_nom, qte_diff, libelle in upgrades_a_creer:
            self.creer_upgrade(societe, packages, cible_nom, ref_nom, qte_diff, libelle, sfactor)

        self.stdout.write("\nTous les upgrades ont été traités.")

    def creer_upgrade(self, societe, packages, cible_nom, ref_nom, qte_diff, libelle, sfactor):
        """Crée ou met à jour une option d'upgrade."""
        # Trouver les packages (recherche insensible à la casse, partielle)
        cible = next((p for p in packages if cible_nom.lower() in p.nom.lower()), None)
        reference = next((p for p in packages if ref_nom.lower() in p.nom.lower()), None)

        if not cible or not reference:
            self.stdout.write(self.style.ERROR(f"  ❌ Package introuvable : cible='{cible_nom}' ref='{ref_nom}'"))
            return

        # Vérifier l'ordre : cible doit avoir une position PLUS PETITE (plus grand package)
        if cible.position >= reference.position:
            self.stdout.write(self.style.ERROR(
                f"  ❌ Ordre invalide : {cible.nom} (pos={cible.position}) doit être supérieur à {reference.nom} (pos={reference.position})"
            ))
            return

        # 1. S'assurer que l'option principale de la cible n'est PAS une option d'upgrade
        principale = option_principale(cible)
        if principale and principale.est_upgrade:
            principale.est_upgrade = False
            principale.package_reference = None
            principale.save()
            self.stdout.write(f"  Option principale de {cible.nom} corrigée (non-upgrade)")

        # 2. Calculer le prix d'upgrade = prix_ht_principal(cible) - prix_ht_principal(reference)
        prix_cible = prix_ht_principal(cible)
        prix_ref = prix_ht_principal(reference)
        prix_upgrade = max(Decimal('0'), prix_cible - prix_ref)

        self.stdout.write(f"\n  Upgrade : {reference.nom} -> {cible.nom}")
        self.stdout.write(f"     Prix : {float(prix_cible):,} - {float(prix_ref):,} = {float(prix_upgrade):,} BIF")
        self.stdout.write(f"     Composition : {qte_diff} x SFACTOR")

        # 3. Créer ou mettre à jour l'option d'upgrade
        upgrade = cible.options.filter(
            est_upgrade=True, package_reference=reference
        ).first()

        if not upgrade:
            upgrade = PackageOption.objects.create(
                package=cible,
                libelle=libelle,
                prix_ht=prix_upgrade,
                actif=True,
                est_upgrade=True,
                package_reference=reference,
            )
            self.stdout.write("[OK] Option créée (id={})".format(upgrade.pk))
        else:
            upgrade.libelle = libelle
            upgrade.prix_ht = prix_upgrade
            upgrade.actif = True
            upgrade.save()
            self.stdout.write("[OK] Option mise à jour (id={})".format(upgrade.pk))

        # 4. Mettre à jour la ligne SFACTOR (quantité = différence)
        ligne = upgrade.lignes.filter(produit=sfactor).first()
        if ligne:
            ligne.quantite = qte_diff
            ligne.save()
        else:
            PackageOptionLigne.objects.create(option=upgrade, produit=sfactor, quantite=qte_diff)
        
        # Supprimer toute autre ligne parasite
        upgrade.lignes.exclude(produit=sfactor).delete()

        # 5. Afficher le récapitulatif
        for opt in cible.options.all().order_by('est_upgrade', 'id'):
            ref = opt.package_reference.nom if opt.package_reference_id else None
            lignes_str = ', '.join(
                f"{float(l.quantite)}x{l.produit.code}" 
                for l in opt.lignes.select_related('produit').all()
            )
            self.stdout.write(
                f"     opt id={opt.pk} '{opt.libelle}' upgrade={opt.est_upgrade} "
                f"ref={ref} prix_ht={float(opt.prix_ht):,} lignes=[{lignes_str}]"
            )