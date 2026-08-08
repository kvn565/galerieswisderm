# -*- coding: utf-8 -*-
"""
Réinitialisation des données de l'application.

Supprime les données métier « transactionnelles » (clients, factures,
devis, stock, fournisseurs, services, rapports, sauvegardes, historique
de connexion) mais CONSERVÉ :
  - la société,
  - les utilisateurs (admin, directeur, ...) pour pouvoir se connecter,
  - la configuration de l'application (AppConfig),
  - le catalogue par défaut : packages (avec leurs options et lignes),
    produits et catégories (afin que les packages restent valides),
  - les taux TVA (pour que les produits conservent leur taux).

Utilisé par :
  - la page « Réinitialisation » du superadmin (superadmin/views.py),
  - la commande  python manage.py reinitialiser_donnees
    (préparer une livraison « à zéro »).
"""
from django.db import transaction


@transaction.atomic
def reinitialiser():
    """Exécute la remise à zéro. Retourne un rapport descriptif (str)."""
    from clients.models import Client, TypeClient
    from devis.models import Devis, LigneDevis
    from facturer.models import Facture, LigneFacture, FacturePendingOBR
    from fournisseurs.models import Fournisseur
    from rapports.models import Rapport
    from services.models import Service
    from stock.models import EntreeStock, SortieStock
    from superadmin.models import HistoriqueConnexion, Backup
    from taux.models import TauxTVA

    # ── Comptage avant suppression ─────────────────────────────────
    nb = {
        'lignes_facture': LigneFacture.objects.count(),
        'lignes_devis':   LigneDevis.objects.count(),
        'pending_obr':    FacturePendingOBR.objects.count(),
        'facture':        Facture.objects.count(),
        'devis':          Devis.objects.count(),
        'rapport':        Rapport.objects.count(),
        'client':         Client.objects.count(),
        'type_client':    TypeClient.objects.count(),
        'sortie':         SortieStock.objects.count(),
        'entree':         EntreeStock.objects.count(),
        'fournisseur':    Fournisseur.objects.count(),
        'service':        Service.objects.count(),
        'historique':     HistoriqueConnexion.objects.count(),
        'backup':         Backup.objects.count(),
    }

    # ── Suppression (enfants avant parents : contraintes PROTECT) ──
    # Le catalogue (packages, produits, catégories) est CONSERVÉ pour
    # que les packages par défaut restent disponibles après réinitialisation.
    LigneFacture.objects.all().delete()
    LigneDevis.objects.all().delete()
    FacturePendingOBR.objects.all().delete()
    Facture.objects.all().delete()
    Devis.objects.all().delete()
    Rapport.objects.all().delete()
    Client.objects.all().delete()
    TypeClient.objects.all().delete()
    SortieStock.objects.all().delete()
    EntreeStock.objects.all().delete()
    Fournisseur.objects.all().delete()
    Service.objects.all().delete()
    HistoriqueConnexion.objects.all().delete()
    Backup.objects.all().delete()

    # ── Taux TVA : conservés (les produits du catalogue pointent dessus)
    nb['taux'] = TauxTVA.objects.count()

    return (
        "Données supprimées : %(facture)d factures, %(devis)d devis, "
        "%(client)d clients, %(entree)d entrées, "
        "%(sortie)d sorties, %(fournisseur)d fournisseurs, "
        "%(service)d services, %(rapport)d rapports. "
        "Catalogue conservé (packages, produits, catégories). "
        "Taux TVA conservés : %(taux)d. "
        "Société, utilisateurs et configuration conservés."
        % dict(nb, taux=nb['taux'])
    )
