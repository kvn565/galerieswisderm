from django import forms

from clients.models import Client
from .models import MouvementCaisse


class _BaseMouvementForm(forms.ModelForm):
    """Champs communs aux entrées et sorties de caisse."""

    class Meta:
        model = MouvementCaisse
        fields = ['date_mouvement', 'montant', 'motif']
        widgets = {
            'date_mouvement': forms.DateInput(attrs={
                'type': 'date',
                'class': 'form-control',
            }),
            'montant': forms.NumberInput(attrs={
                'class': 'form-control',
                'step': '0.001',
                'min': '0',
                'placeholder': 'Ex : 50000',
            }),
            'motif': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 2,
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['montant'].label = "Montant (BIF)"
        self.fields['date_mouvement'].label = "Date du mouvement"
        self.fields['motif'].label = "Motif / Justification"
        self.fields['motif'].required = False

    def clean_montant(self):
        montant = self.cleaned_data.get('montant')
        if montant is None or montant <= 0:
            raise forms.ValidationError("Le montant doit être supérieur à 0.")
        return montant


class EntreeCaisseForm(_BaseMouvementForm):
    """Formulaire d'entrée d'argent en caisse."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['motif'].widget.attrs['placeholder'] = (
            'Ex : Versement d\'argent, remboursement client, vente en espèces...'
        )


class SortieCaisseForm(_BaseMouvementForm):
    """Formulaire de sortie d'argent (dépense) — possibilité de dette client."""

    client = forms.ModelChoiceField(
        queryset=Client.objects.none(),
        required=False,
        label="Client concerné",
        help_text="Sélectionner un client si cette sortie est une dette (argent prêté) qui lui est accordée.",
        widget=forms.Select(attrs={'class': 'form-select'}),
    )

    class Meta(_BaseMouvementForm.Meta):
        fields = ['date_mouvement', 'montant', 'motif', 'client']

    def __init__(self, societe=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.societe = societe
        self.fields['motif'].widget.attrs['placeholder'] = (
            'Ex : Achat fournitures, salaires, frais de transport...'
        )
        self.fields['client'].empty_label = '-- Aucun client (dépense simple) --'
        if societe:
            mode_actif = getattr(societe, 'mode_actif', 'HORS_LIGNE')
            self.fields['client'].queryset = Client.objects.filter(
                societe=societe, obr_mode_envoye=mode_actif
            ).order_by('nom')
