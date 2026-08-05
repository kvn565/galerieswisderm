# superadmin/models.py — VERSION SINGLE-TENANT
# Supprimé : CleActivation et AuditCle (système de licences).

from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone

from societe.models import Societe


# ═══════════════════════════════════════════════════════════════
#  UTILISATEUR
# ═══════════════════════════════════════════════════════════════

class Utilisateur(AbstractUser):
    nom     = models.CharField("Nom",      max_length=100)
    postnom = models.CharField("Post-nom", max_length=100)
    prenom  = models.CharField("Prénom",   max_length=100)

    TYPES_POSTE = [
        ('DIRECTEUR',  'Directeur Général'),
        ('COMPTABLE',  'Comptable'),
        ('VENDEUR',    'Vendeur'),
        ('MAGASINIER', 'Magasinier'),
        ('ASSISTANT',  'Assistant'),
        ('AUTRE',      'Autre'),
    ]
    type_poste = models.CharField("Type de poste", max_length=20,
                                  choices=TYPES_POSTE, default='VENDEUR')
    photo = models.ImageField("Photo de profil", upload_to='users/', null=True, blank=True)

    societe = models.ForeignKey(
        Societe, on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='utilisateurs',
        verbose_name="Société",
    )

    # Droits — Stock
    droit_stock_categorie   = models.BooleanField("Droit : Catégories",    default=False)
    droit_stock_produit     = models.BooleanField("Droit : Produits",      default=False)
    droit_stock_fournisseur = models.BooleanField("Droit : Fournisseurs",  default=False)
    droit_stock_entree      = models.BooleanField("Droit : Entrées stock", default=False)
    droit_stock_sortie      = models.BooleanField("Droit : Sorties stock", default=False)

    # Droits — Facturation
    droit_facture_pnb         = models.BooleanField("Droit : PNB",          default=False)
    droit_facture_fdnb        = models.BooleanField("Droit : FDNB",         default=False)
    droit_facture_particulier = models.BooleanField("Droit : Particuliers", default=False)

    # Autres droits
    droit_devis    = models.BooleanField("Droit : Devis",    default=False)
    droit_rapports = models.BooleanField("Droit : Rapports", default=True)

    date_creation = models.DateTimeField("Date de création", auto_now_add=True)
    actif         = models.BooleanField("Compte actif", default=True)

    class Meta:
        verbose_name        = "Utilisateur"
        verbose_name_plural = "Utilisateurs"
        ordering            = ['nom', 'prenom']

    def __str__(self):
        return f"{self.nom} {self.postnom} {self.prenom} ({self.username})"

    @property
    def nom_complet(self):
        return f"{self.nom} {self.postnom} {self.prenom}"

    @property
    def initiales(self):
        if self.nom and self.prenom:
            return f"{self.nom[0]}{self.prenom[0]}".upper()
        return "??"

    def a_droit_stock_complet(self):
        return all([self.droit_stock_categorie, self.droit_stock_produit,
                    self.droit_stock_fournisseur, self.droit_stock_entree,
                    self.droit_stock_sortie])

    def a_droit_facture_complet(self):
        return all([self.droit_facture_pnb, self.droit_facture_fdnb,
                    self.droit_facture_particulier])


# ═══════════════════════════════════════════════════════════════
#  HISTORIQUE CONNEXION
# ═══════════════════════════════════════════════════════════════

class HistoriqueConnexion(models.Model):
    utilisateur      = models.ForeignKey(Utilisateur, on_delete=models.CASCADE, related_name='connexions')
    date_connexion   = models.DateTimeField("Date de connexion",   auto_now_add=True)
    date_deconnexion = models.DateTimeField("Date de déconnexion", null=True, blank=True)
    adresse_ip       = models.GenericIPAddressField("Adresse IP",  null=True, blank=True)
    user_agent       = models.TextField("User Agent", blank=True)

    class Meta:
        verbose_name        = "Historique de connexion"
        verbose_name_plural = "Historiques de connexion"
        ordering            = ['-date_connexion']

    def __str__(self):
        return f"{self.utilisateur.username} - {self.date_connexion}"

    @property
    def duree_session(self):
        if self.date_deconnexion:
            return self.date_deconnexion - self.date_connexion
        return None

    @property
    def duree_formatee(self):
        duree = self.duree_session
        if not duree:
            return "En cours"
        total = int(duree.total_seconds())
        h, m  = total // 3600, (total % 3600) // 60
        return f"{h}h {m}min" if h > 0 else f"{m}min"

    def terminer_session(self):
        if not self.date_deconnexion:
            self.date_deconnexion = timezone.now()
            self.save()


# ═══════════════════════════════════════════════════════════════
#  BACKUP
# ═══════════════════════════════════════════════════════════════

class Backup(models.Model):
    TYPE_BACKUP    = [('COMPLET', 'Backup Complet'), ('PARTIEL', 'Backup Partiel')]
    date_backup    = models.DateTimeField("Date de backup", auto_now_add=True)
    effectue_par   = models.ForeignKey(Utilisateur, on_delete=models.SET_NULL, null=True)
    type_backup    = models.CharField("Type", max_length=20, choices=TYPE_BACKUP, default='COMPLET')
    fichier        = models.FileField("Fichier", upload_to='backups/', null=True, blank=True)
    taille_fichier = models.BigIntegerField("Taille (octets)", null=True, blank=True)
    succes         = models.BooleanField("Succès", default=True)
    message        = models.TextField("Message/Erreur", blank=True)

    class Meta:
        verbose_name        = "Backup"
        verbose_name_plural = "Backups"
        ordering            = ['-date_backup']

    def __str__(self):
        return f"Backup {self.type_backup} - {self.date_backup.strftime('%Y-%m-%d %H:%M')}"

    @property
    def taille_lisible(self):
        if not self.taille_fichier:
            return "—"
        size = self.taille_fichier
        for unit in ['o', 'Ko', 'Mo', 'Go']:
            if size < 1024.0:
                return f"{size:.1f} {unit}"
            size /= 1024.0
        return f"{size:.1f} To"


# ═══════════════════════════════════════════════════════════════
#  CONFIGURATION GÉNÉRALE DE L'APPLICATION
# ═══════════════════════════════════════════════════════════════

class AppConfig(models.Model):
    app_name = models.CharField(
        "Nom de l'application", max_length=100, default='WIBABI'
    )
    logo = models.ImageField(
        "Logo page d'authentification",
        upload_to='config/',
        blank=True, null=True,
    )
    date_modification = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Configuration générale"
        verbose_name_plural = "Configuration générale"

    def __str__(self):
        return self.app_name
