# -*- coding: utf-8 -*-
"""
Copie les produits existants de chaque société dans tous les modes OBR
(HORS_LIGNE / TEST / PRODUCTION) s'ils n'y sont pas déjà.

Les produits liés aux packages existent à l'identique dans chaque mode
(même code, prix, désignation) ; seul le stock diffère (issu des entrées
du mode). Cette commande garantit que chaque mode possède le catalogue.
"""
from django.core.management.base import BaseCommand
from produits.models import Produit
from societe.models import Societe


class Command(BaseCommand):
    help = "Recrée les produits par mode OBR (catalogue commun à tous les modes)."

    MODES_CONF = {
        Societe.MODE_HORS_LIGNE:  {'obr_actif': False, 'obr_mode_production': False},
        Societe.MODE_TEST:        {'obr_actif': True,  'obr_mode_production': False},
        Societe.MODE_PRODUCTION:  {'obr_actif': True,  'obr_mode_production': True},
    }

    def handle(self, *args, **options):
        total_crees = 0
        for societe in Societe.objects.all():
            etat_origine = (societe.obr_actif, societe.obr_mode_production)
            sources = list(Produit.objects.filter(societe=societe))
            try:
                for mode, conf in self.MODES_CONF.items():
                    Societe.objects.filter(pk=societe.pk).update(**conf)
                    societe = Societe.objects.get(pk=societe.pk)
                    for source in sources:
                        if source.obr_mode_envoye == mode:
                            continue
                        if Produit.objects.filter(
                            societe=societe, code=source.code, obr_mode_envoye=mode
                        ).exists():
                            continue
                        Produit.objects.create(
                            societe=societe,
                            code=source.code,
                            designation=source.designation,
                            unite=source.unite,
                            prix_vente=source.prix_vente,
                            devise=source.devise,
                            categorie=source.categorie,
                            taux_tva=source.taux_tva,
                            origine=source.origine,
                            statut=source.statut,
                            reference_dmc=source.reference_dmc,
                            rubrique_tarifaire=source.rubrique_tarifaire,
                            nombre_par_paquet=source.nombre_par_paquet,
                            description_paquet=source.description_paquet,
                        )
                        total_crees += 1
            finally:
                Societe.objects.filter(pk=societe.pk).update(
                    obr_actif=etat_origine[0], obr_mode_production=etat_origine[1]
                )
        self.stdout.write(self.style.SUCCESS(f"Produits créés par mode : {total_crees}"))
