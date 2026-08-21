from decimal import Decimal, ROUND_DOWN

from django.db import models
from django.utils import timezone

from societe.models import Societe
from clients.models import Client


class MouvementCaisse(models.Model):
    """
    Mouvement de caisse (entrée / sortie) enregistré par un utilisateur
    connecté. Les données sont strictement séparées par mode OBR actif
    (HORS_LIGNE / TEST / PRODUCTION), comme les autres modules.
    """

    TYPE_CHOICES = [
        ('ENTREE', 'Entrée (argent en caisse)'),
        ('SORTIE', 'Sortie (dépense / dette)'),
    ]

    societe = models.ForeignKey(
        Societe,
        on_delete=models.CASCADE,
        related_name='mouvements_caisse',
        verbose_name="Société",
    )
    type_mouvement = models.CharField(
        max_length=10, choices=TYPE_CHOICES, verbose_name="Type de mouvement"
    )
    date_mouvement = models.DateField(
        default=timezone.now, verbose_name="Date du mouvement"
    )
    montant = models.DecimalField(
        max_digits=14, decimal_places=3, verbose_name="Montant (BIF)"
    )
    motif = models.CharField(
        max_length=250, blank=True, verbose_name="Motif / Justification"
    )

    # ── Dette accordée à un client enregistré (sortie uniquement) ────────
    est_dette = models.BooleanField(
        default=False,
        verbose_name="Dette accordée à un client",
        help_text="Cocher si cette sortie est une dette (argent prêté) à un client.",
    )
    client = models.ForeignKey(
        Client,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='mouvements_caisse',
        verbose_name="Client concerné",
    )

    # ── Traçabilité ──────────────────────────────────────────────────────
    obr_mode_envoye = models.CharField(
        max_length=15, choices=Societe.MODES_OBR, default=Societe.MODE_HORS_LIGNE,
        verbose_name="Mode OBR", editable=False,
    )
    cree_par = models.ForeignKey(
        'superadmin.Utilisateur',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='mouvements_caisse',
        verbose_name="Enregistré par",
    )
    date_creation = models.DateTimeField(auto_now_add=True)
    date_modification = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Mouvement de caisse"
        verbose_name_plural = "Mouvements de caisse"
        ordering = ['-date_mouvement', '-id']
        indexes = [
            models.Index(fields=['societe', 'type_mouvement', 'date_mouvement']),
        ]

    def __str__(self):
        sens = "Entrée" if self.type_mouvement == 'ENTREE' else "Sortie"
        return f"{sens} {self.montant} BIF le {self.date_mouvement.strftime('%d/%m/%Y')}"

    @property
    def montant_absolu(self):
        return (self.montant or Decimal('0.000')).quantize(Decimal('0.001'), rounding=ROUND_DOWN)

    def save(self, *args, **kwargs):
        if not self.pk and getattr(self, 'societe', None):
            self.obr_mode_envoye = self.societe.mode_actif
        super().save(*args, **kwargs)
