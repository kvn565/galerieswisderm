from decimal import Decimal

from django.db import models
from django.utils import timezone

from societe.models import Societe
from produits.models import Produit


def prix_ht_principal(package):
    """Prix HT de référence d'un package : prix de sa première option active.

    Les options de mise à niveau sont exclues (elles servent de « pont » entre
    deux packages). Cette valeur sert de base aux calculs d'« upgrade » :
    la différence entre le package supérieur (cible) et le package inférieur
    (déjà détenu) détermine le prix HT de l'option particulière.
    """
    if not package:
        return Decimal('0')
    option = package.options.filter(actif=True, est_upgrade=False).order_by('id').first()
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
        # Pour une option d'upgrade, le prix HT est recalculé automatiquement :
        # différence de prix HT entre le package supérieur (cible) et le package
        # inférieur (déjà détenu). La réduction reste calculée par rapport au
        # prix catalogue (catalogue_total - prix_ht).
        if self.est_upgrade and self.package_reference_id:
            self.prix_ht = self.prix_ht_upgrade
        super().save(*args, **kwargs)

    @property
    def prix_ht_upgrade(self):
        """Prix HT de l'option d'upgrade = prix HT(cible) − prix HT(référence)."""
        if not self.est_upgrade:
            return None
        cible = prix_ht_principal(self.package)
        reference = prix_ht_principal(self.package_reference)
        diff = cible - reference
        if diff < 0:
            diff = Decimal('0')
        return diff.quantize(Decimal('0.001'))

    @property
    def est_disponible_upgrade(self):
        """Vrai si l'option d'upgrade peut être proposée (référence définie)."""
        return self.est_upgrade and self.package_reference_id is not None

    @property
    def catalogue_total(self):
        """Total au prix catalogue HT : Σ (quantité × prix_vente du produit)."""
        total = Decimal('0')
        for ligne in self.lignes.select_related('produit').all():
            total += (ligne.quantite or Decimal('1')) * (ligne.produit.prix_vente or Decimal('0'))
        return total

    @property
    def reduction(self):
        return self.catalogue_total - (self.prix_ht or Decimal('0'))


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
