# -*- coding: utf-8 -*-
"""
Cree / repare l'option d'upgrade GOLD -> platinum PRO :
  - s'assure que l'option principale de platinum PRO n'est PAS une option d'upgrade ;
  - cree (ou met a jour) l'option « Mise a niveau GOLD -> platinum PRO »
    = 14 SFACTORS, prix HT 4 550 000 (9 750 000 - 5 200 000),
    reference = GOLD (package inferieur detenu).

Affichage resume :
  28 SFACTORS - 14 SFACTORS = 14 SFACTORS
"""
from decimal import Decimal
from django.core.management.base import BaseCommand
from packages.models import Package, PackageOption, PackageOptionLigne, option_principale, prix_ht_principal
from produits.models import Produit
from societe.models import Societe


class Command(BaseCommand):
    help = "Cree/repare l'option d'upgrade GOLD -> platinum PRO (14 SFACTORS)."

    def handle(self, *args, **options):
        societe = Societe.objects.first()
        if not societe:
            self.stdout.write(self.style.ERROR("Aucune societe trouvee."))
            return

        platinum_pro = Package.objects.filter(
            societe=societe, nom__icontains='platinum pro'
        ).order_by('position').first()
        gold = Package.objects.filter(
            societe=societe, nom__icontains='gold'
        ).order_by('position').first()

        if not platinum_pro or not gold:
            self.stdout.write(self.style.ERROR(
                "platinum PRO ou GOLD introuvable (platinum_pro={}, gold={})".format(
                    platinum_pro, gold)
            ))
            return

        self.stdout.write("Package cible  : {} (pos={}, id={})".format(
            platinum_pro.nom, platinum_pro.position, platinum_pro.pk))
        self.stdout.write("Package ref    : {} (pos={}, id={})".format(
            gold.nom, gold.position, gold.pk))

        # 1. Verifier l'option principale de platinum PRO : elle ne doit pas etre upgrade
        principale = option_principale(platinum_pro)
        for opt in platinum_pro.options.filter(est_upgrade=True).exclude(package_reference=gold):
            opt.est_upgrade = False
            opt.package_reference = None
            opt.save()
            self.stdout.write("  Correction : option id={} marquee non-upgrade (ref invalide)".format(opt.pk))
        if principale and principale.est_upgrade:
            principale.est_upgrade = False
            principale.package_reference = None
            principale.save()
            self.stdout.write("  Correction : option principale id={} marquee non-upgrade".format(principale.pk))

        # 2. Recuperer le produit SFACTOR
        sfactor = Produit.objects.filter(
            societe=societe, code='SFACTOR', obr_mode_envoye=societe.mode_actif
        ).first()
        if not sfactor:
            self.stdout.write(self.style.ERROR("SFACTOR introuvable dans le mode actif."))
            return

        # 3. Calcul du prix d'upgrade : cible - reference
        #   platinum PRO option principale : 28 SFACTORS = 9 750 000
        #   GOLD option principale         : 14 SFACTORS = 5 200 000
        #   Difference                     : 14 SFACTORS = 4 550 000
        prix_cible   = prix_ht_principal(platinum_pro)
        prix_ref     = prix_ht_principal(gold)
        prix_upgrade = max(Decimal('0'), prix_cible - prix_ref)
        qte_diff     = Decimal('14')  # 28 - 14

        self.stdout.write(
            "  Prix upgrade : {} - {} = {} BIF".format(prix_cible, prix_ref, prix_upgrade)
        )
        self.stdout.write(
            "  Composition  : 28 SFACTORS - 14 SFACTORS = {} SFACTORS".format(int(qte_diff))
        )

        # 4. Creer ou mettre a jour l'option d'upgrade
        upgrade = platinum_pro.options.filter(
            est_upgrade=True, package_reference=gold
        ).first()

        libelle = 'Mise a niveau GOLD -> platinum PRO'

        if not upgrade:
            upgrade = PackageOption.objects.create(
                package=platinum_pro,
                libelle=libelle,
                prix_ht=prix_upgrade,
                actif=True,
                est_upgrade=True,
                package_reference=gold,
            )
            self.stdout.write(self.style.SUCCESS(
                "Option d'upgrade creee (id={}) : «{}»".format(upgrade.pk, libelle)
            ))
        else:
            upgrade.libelle = libelle
            upgrade.prix_ht = prix_upgrade
            upgrade.actif = True
            upgrade.save()
            self.stdout.write(self.style.SUCCESS(
                "Option d'upgrade mise a jour (id={}) : «{}»".format(upgrade.pk, libelle)
            ))

        # 5. Mettre a jour la ligne SFACTOR (14 unites = difference 28-14)
        ligne = upgrade.lignes.filter(produit=sfactor).first()
        if ligne:
            ligne.quantite = qte_diff
            ligne.save()
        else:
            PackageOptionLigne.objects.create(
                option=upgrade, produit=sfactor, quantite=qte_diff
            )
        # Supprimer toute autre ligne parasite
        upgrade.lignes.exclude(produit=sfactor).delete()

        # 6. Recapitulatif
        self.stdout.write("\n--- Recapitulatif platinum PRO ---")
        for opt in platinum_pro.options.all().order_by('est_upgrade', 'id'):
            ref_nom = opt.package_reference.nom if opt.package_reference_id else None
            lignes_str = ', '.join(
                "{}x{}".format(float(l.quantite), l.produit.designation)
                for l in opt.lignes.select_related('produit').all()
            )
            self.stdout.write(
                "  opt id={} '{}' upgrade={} ref={} prix_ht={} lignes=[{}]".format(
                    opt.pk, opt.libelle, opt.est_upgrade, ref_nom, float(opt.prix_ht), lignes_str
                )
            )
