# -*- coding: utf-8 -*-
"""
Réinitialise les données métier avant une nouvelle livraison.

Supprime toutes les données métier mais conserve la société, les
utilisateurs (admin, directeur, ...) et la configuration. Recrée les
taux TVA par défaut (0 %, 10 %, 18 %).

Usage (depuis le dossier projet) :
    python manage.py reinitialiser_donnees
"""
from django.core.management.base import BaseCommand

from superadmin.reinitialisation import reinitialiser


class Command(BaseCommand):
    help = ("Supprime les données métier (clients, factures, devis, stock, ...) "
            "en conservant société, utilisateurs et configuration.")

    def handle(self, *args, **options):
        rapport = reinitialiser()
        self.stdout.write(self.style.SUCCESS(rapport))
        self.stdout.write(self.style.WARNING(
            "Société, utilisateurs (admin, directeur) et configuration conservés : "
            "les comptes par défaut peuvent toujours se connecter."
        ))
