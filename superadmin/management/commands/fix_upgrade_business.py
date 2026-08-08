# -*- coding: utf-8 -*-
"""
Répare / crée l'option d'upgrade BRONZE -> Business :
  - s'assure que l'option principale de Business n'est PAS une option d'upgrade ;
  - crée (ou met à jour) l'option « Mise à niveau BRONZE -> Business »
    = 2 SFACTOR, prix HT 740 000, référence = BRONZE (package inférieur détenu).
"""
from decimal import Decimal
from django.core.management.base import BaseCommand
from packages.models import Package, PackageOption, PackageOptionLigne, option_principale
from produits.models import Produit
from societe.models import Societe


class Command(BaseCommand):
    help = "Répare/crée l'option d'upgrade BRONZE -> Business."

    def handle(self, *args, **options):
        societe = Societe.objects.first()
        business = Package.objects.filter(societe=societe, nom__icontains='Business').order_by('position').first()
        bronze = Package.objects.filter(societe=societe, nom__iexact='BRONZE').first()
        if not business or not bronze:
            self.stdout.write(self.style.ERROR("Business ou BRONZE introuvable"))
            return

        # 1) Option principale de Business : jamais une option d'upgrade.
        principale = option_principale(business)
        for opt in business.options.filter(est_upgrade=True).exclude(package_reference=bronze):
            opt.est_upgrade = False
            opt.package_reference = None
            opt.save()
        if principale and principale.est_upgrade:
            principale.est_upgrade = False
            principale.package_reference = None
            principale.save()

        # 2) Option d'upgrade Business -> BRONZE = 2 SFACTOR, 740 000.
        sfactor = Produit.objects.filter(
            societe=societe, code='SFACTOR', obr_mode_envoye=societe.mode_actif
        ).first()
        if not sfactor:
            self.stdout.write(self.style.ERROR("SFACTOR introuvable dans le mode actif"))
            return

        upgrade = business.options.filter(
            est_upgrade=True, package_reference=bronze
        ).first()
        if not upgrade:
            upgrade = PackageOption.objects.create(
                package=business, libelle='Mise à niveau BRONZE -> Business',
                prix_ht=Decimal('740000'), actif=True,
                est_upgrade=True, package_reference=bronze,
            )
            self.stdout.write(self.style.SUCCESS(f"Option d'upgrade créée (id={upgrade.pk})"))
        else:
            upgrade.libelle = 'Mise à niveau BRONZE -> Business'
            upgrade.prix_ht = Decimal('740000')
            upgrade.actif = True
            upgrade.save()
            self.stdout.write(self.style.SUCCESS(f"Option d'upgrade mise à jour (id={upgrade.pk})"))

        ligne = upgrade.lignes.filter(produit=sfactor).first()
        if ligne:
            ligne.quantite = Decimal('2')
            ligne.save()
        else:
            PackageOptionLigne.objects.create(option=upgrade, produit=sfactor, quantite=Decimal('2'))
        upgrade.lignes.exclude(produit=sfactor).delete()

        for opt in business.options.all().order_by('id'):
            self.stdout.write(
                f"  opt id={opt.pk} '{opt.libelle}' upgrade={opt.est_upgrade} "
                f"ref={opt.package_reference.nom if opt.package_reference_id else None} "
                f"prix_ht={float(opt.prix_ht)}"
            )
