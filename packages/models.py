from decimal import Decimal, ROUND_DOWN

from django.db import models
from django.utils import timezone

from societe.models import Societe
from produits.models import Produit


def option_principale(package):
    """Première option active non-upgrade d'un package : elle définit le prix HT
    de référence du package (les options d'upgrade servent de « pont » entre deux
    packages et ne sont pas prises en compte)."""
    if not package:
        return None
    return package.options.filter(actif=True, est_upgrade=False).order_by('id').first()


def prix_ht_principal(package):
    """Prix HT de référence d'un package : prix de sa première option active.

    Les options de mise à niveau sont exclues (elles servent de « pont » entre
    deux packages). Cette valeur sert de base aux calculs d'« upgrade » :
    la différence entre le package supérieur (cible) et le package inférieur
    (déjà détenu) détermine le prix HT de l'option particulière.
    """
    option = option_principale(package)
    return option.prix_ht if option else Decimal('0')


class Package(models.Model):
    societe = models.ForeignKey(
        Societe, on_delete=models.CASCADE,
        related_name='packages', verbose_name="Société"
    )
    nom = models.CharField(max_length=200, verbose_name="Nom du package")
    description = models.TextField(blank=True, verbose_name="Description")
    actif = models.BooleanField(default=True, verbose_name="Actif")
    position = models.PositiveSmallIntegerField(
        default=0, verbose_name="Position",
        help_text="Ordre d'affichage (grandeur décroissante : 1 = le plus grand)",
    )
    date_creation = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        verbose_name = "Package"
        verbose_name_plural = "Packages"
        ordering = ['position', 'nom']

    def __str__(self):
        return self.nom


class PackageOption(models.Model):
    package = models.ForeignKey(
        Package, on_delete=models.CASCADE,
        related_name='options', verbose_name="Package"
    )
    libelle = models.CharField(max_length=250, verbose_name="Libellé de l'option")
    prix_ht = models.DecimalField(
        max_digits=14, decimal_places=3,
        verbose_name="Prix HT (prédéfini)"
    )
    actif = models.BooleanField(default=True, verbose_name="Actif")
    est_upgrade = models.BooleanField(
        default=False,
        verbose_name="Option de mise à niveau (upgrade)",
        help_text="Option particulière visible uniquement pour un client qui "
                  "détient déjà le package inférieur de référence.",
    )
    package_reference = models.ForeignKey(
        Package, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='+',
        verbose_name="Package inférieur de référence",
        help_text="Le package déjà acheté par le client (uniquement pour une "
                  "option de mise à niveau).",
    )

    class Meta:
        verbose_name = "Option de package"
        verbose_name_plural = "Options de package"
        ordering = ['package', 'id']

    def __str__(self):
        return f"{self.package.nom} — {self.libelle}"

    def save(self, *args, **kwargs):
        # Le prix HT est enregistré tel quel (comme pour toute autre option) :
        # pour une option d'upgrade il est calculé côté formulaire comme la
        # différence entre le prix du package cible et celui du package inférieur
        # de référence. Aucun recalcul ici, pour ne jamais écraser la valeur
        # envoyée (un recalcul serveur fondé sur l'option principale du package
        # peut retomber à 0 si cette option est marquée « upgrade »).
        super().save(*args, **kwargs)

    @property
    def prix_ht_upgrade(self):
        """Prix HT de l'option d'upgrade = prix HT(cible) − prix HT(référence)."""
        if not self.est_upgrade:
            return None
        cible = prix_ht_principal(self.package)
        reference = prix_ht_principal(self.package_reference)
        # Troncature stricte à 3 décimales (jamais d'arrondi), comme pour les factures.
        return (cible - reference).quantize(Decimal('0.001'), rounding=ROUND_DOWN)

    @property
    def est_disponible_upgrade(self):
        """Vrai si l'option d'upgrade peut être proposée (référence définie)."""
        return self.est_upgrade and self.package_reference_id is not None

    @property
    def catalogue_total(self):
        """Total au prix catalogue HT : Σ (quantité × prix_vente du produit).

        Chaque terme est tronqué à 3 décimales (jamais d'arrondi), comme le
        font les factures : (quantité × prix).quantize(0.001, ROUND_DOWN)."""
        total = Decimal('0')
        for ligne in self.lignes.select_related('produit').all():
            terme = ligne.quantite * ligne.produit.prix_vente
            total += terme.quantize(Decimal('0.001'), rounding=ROUND_DOWN)
        return total

    @property
    def reduction(self):
        return self.catalogue_total - self.prix_ht


class PackageOptionLigne(models.Model):
    option = models.ForeignKey(
        PackageOption, on_delete=models.CASCADE,
        related_name='lignes', verbose_name="Option"
    )
    produit = models.ForeignKey(Produit, on_delete=models.PROTECT, verbose_name="Produit")
    quantite = models.DecimalField(
        max_digits=12, decimal_places=3, default=1,
        verbose_name="Quantité"
    )

    class Meta:
        verbose_name = "Ligne d'option"
        verbose_name_plural = "Lignes d'option"
        ordering = ['id']

    def __str__(self):
        return f"{self.produit.designation} x{self.quantite}"


def maj_package_client(client, options):
    """Met à jour le package actuel du client.

    Le client conserve le package le plus élevé (position la plus petite,
    1 = le plus grand) parmi ceux qu'il vient d'acheter et celui qu'il
    détenait déjà. La mise à niveau consiste donc à « acheter » le package
    supérieur à celui détenu auparavant.
    """
    if not client:
        return
    packages = [o.package for o in options if o.package and o.package.actif]
    packages = list(dict.fromkeys(packages))
    if not packages:
        return

    meilleur = min(packages, key=lambda p: (p.position, p.pk))
    actuel = client.package
    if actuel is None or (meilleur.position, meilleur.pk) < (actuel.position, actuel.pk):
        client.package = meilleur
        client.save(update_fields=['package'])
