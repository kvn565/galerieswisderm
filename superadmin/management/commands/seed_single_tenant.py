# superadmin/management/commands/seed_single_tenant.py
# VERSION SINGLE-TENANT
# Crée la société unique, le compte superadmin et le compte directeur.

from django.core.management.base import BaseCommand
from django.db import transaction

from societe.models import Societe
from superadmin.models import Utilisateur, AppConfig


class Command(BaseCommand):
    help = "Seed single-tenant : société unique + superadmin + directeur."

    def add_arguments(self, parser):
        parser.add_argument('--societe', type=str, default='Galerie Arcade',
                            help="Nom de la société à créer.")
        parser.add_argument('--nif', type=str, default='4000000001',
                            help="NIF de la société à créer.")
        parser.add_argument('--superuser', type=str, default='admin',
                            help="Nom d'utilisateur du superadmin.")
        parser.add_argument('--superuser-pass', type=str, default='Admin@2026',
                            help="Mot de passe du superadmin.")
        parser.add_argument('--directeur', type=str, default='directeur',
                            help="Nom d'utilisateur du directeur.")
        parser.add_argument('--directeur-pass', type=str, default='Directeur@2026',
                            help="Mot de passe du directeur.")

    @transaction.atomic
    def handle(self, *args, **options):
        nom_societe = options['societe']
        nif = options['nif']
        superuser = options['superuser']
        superuser_pass = options['superuser_pass']
        directeur = options['directeur']
        directeur_pass = options['directeur_pass']

        # ── 1. Société unique ────────────────────────────────────
        societe, created = Societe.objects.get_or_create(
            nif=nif,
            defaults={'nom': nom_societe},
        )
        if created:
            self.stdout.write(self.style.SUCCESS(f"Société créée : {societe.nom} (NIF {nif})"))
        else:
            self.stdout.write(self.style.WARNING(f"Société existante : {societe.nom} (NIF {nif})"))

        # ── 2. Superadmin (de la société unique) ─────────────────
        if not Utilisateur.objects.filter(username=superuser).exists():
            Utilisateur.objects.create_superuser(
                username=superuser,
                password=superuser_pass,
                nom='Administrateur',
                postnom='Système',
                prenom='Super',
                type_poste='AUTRE',
                societe=societe,
                actif=True,
            )
            self.stdout.write(self.style.SUCCESS(f"Superadmin créé : {superuser}"))
        else:
            self.stdout.write(self.style.WARNING(f"Superadmin existant : {superuser}"))

        # ── 3. Directeur (gérant de la société) ──────────────────
        if not Utilisateur.objects.filter(username=directeur).exists():
            Utilisateur.objects.create_user(
                username=directeur,
                password=directeur_pass,
                nom='Gérant',
                postnom='Société',
                prenom='Directeur',
                type_poste='DIRECTEUR',
                societe=societe,
                actif=True,
                droit_stock_categorie=True,
                droit_stock_produit=True,
                droit_stock_fournisseur=True,
                droit_stock_entree=True,
                droit_stock_sortie=True,
                droit_facture_pnb=True,
                droit_facture_fdnb=True,
                droit_facture_particulier=True,
                droit_devis=True,
                droit_rapports=True,
            )
            self.stdout.write(self.style.SUCCESS(f"Directeur créé : {directeur}"))
        else:
            self.stdout.write(self.style.WARNING(f"Directeur existant : {directeur}"))

        # ── 4. Configuration de l'application ────────────────────
        config, _ = AppConfig.objects.get_or_create(
            pk=1,
            defaults={'app_name': 'WIBABI'},
        )
        self.stdout.write(self.style.SUCCESS(f"Configuration de l'application : {config.app_name}"))

        self.stdout.write(self.style.SUCCESS("Seed single-tenant terminé."))
        self.stdout.write(f"   Superadmin : {superuser}")
        self.stdout.write(f"   Directeur  : {directeur} — société {societe.nom}")
