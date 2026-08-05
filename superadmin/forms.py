# superadmin/forms.py — VERSION SINGLE-TENANT
# Supprimé : SocieteForm, CleActivationForm, RevoquerCleForm,
#            InscriptionChefForm, ClePayanteForm (licences / inscription chef).

from django import forms
from django.contrib.auth.forms import UserCreationForm
from .models import Utilisateur, AppConfig
from societe.models import Societe


# ──────────────────────────────────────────────
#  Utilisateurs (CRUD)
# ──────────────────────────────────────────────
_DROITS_WIDGETS = {k: forms.CheckboxInput(attrs={'class': 'form-check-input'}) for k in [
    'droit_stock_categorie','droit_stock_produit','droit_stock_fournisseur',
    'droit_stock_entree','droit_stock_sortie','droit_facture_pnb','droit_facture_fdnb',
    'droit_facture_particulier','droit_devis','droit_rapports','is_superuser','actif']}

_CHAMPS_IDENTITE = ['nom','postnom','prenom','username','email','type_poste','photo']
_CHAMPS_DROITS = list(_DROITS_WIDGETS.keys())


class UtilisateurCreationForm(UserCreationForm):
    password1 = forms.CharField(label="Mot de passe", widget=forms.PasswordInput(attrs={'class':'form-control'}))
    password2 = forms.CharField(label="Confirmer", widget=forms.PasswordInput(attrs={'class':'form-control'}))

    class Meta:
        model = Utilisateur
        fields = _CHAMPS_IDENTITE + _CHAMPS_DROITS
        widgets = {**{f: forms.TextInput(attrs={'class':'form-control'}) for f in ['nom','postnom','prenom','username']},
                   'email': forms.EmailInput(attrs={'class':'form-control'}),
                   'type_poste': forms.Select(attrs={'class':'form-control'}),
                   'photo': forms.FileInput(attrs={'class':'form-control'}),
                   **_DROITS_WIDGETS}


class UtilisateurModificationForm(forms.ModelForm):
    class Meta:
        model = Utilisateur
        fields = _CHAMPS_IDENTITE + _CHAMPS_DROITS
        widgets = {**{f: forms.TextInput(attrs={'class':'form-control'}) for f in ['nom','postnom','prenom','username']},
                   'email': forms.EmailInput(attrs={'class':'form-control'}),
                   'type_poste': forms.Select(attrs={'class':'form-control'}),
                   'photo': forms.FileInput(attrs={'class':'form-control'}),
                   **_DROITS_WIDGETS}


class ChangerMotDePasseForm(forms.Form):
    nouveau_mot_de_passe = forms.CharField(label="Nouveau mot de passe", min_length=8,
                                          widget=forms.PasswordInput(attrs={'class': 'form-control'}))
    confirmer_mot_de_passe = forms.CharField(label="Confirmer le mot de passe",
                                             widget=forms.PasswordInput(attrs={'class': 'form-control'}))

    def clean(self):
        cleaned = super().clean()
        password = cleaned.get('nouveau_mot_de_passe')
        confirm = cleaned.get('confirmer_mot_de_passe')
        if password and confirm and password != confirm:
            raise forms.ValidationError("Les deux mots de passe ne correspondent pas.")
        return cleaned


    # ──────────────────────────────────────────────
#  SocieteGeranceForm — Gestion par le superadmin
#  (Nom complet du gérant, Email société, Numéro de départ des factures)
# ──────────────────────────────────────────────
class SocieteGeranceForm(forms.ModelForm):
    """
    Formulaire réservé au superadmin pour gérer les informations de gestion de la société.
    """
    smtp_password = forms.CharField(
        label="Mot de passe d'application SMTP",
        required=False,
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Laisser vide pour ne pas changer',
            'autocomplete': 'off'
        }),
        help_text="Mot de passe d'application Google (16 caractères). Laissez vide pour conserver l'actuel."
    )

    class Meta:
        model = Societe
        fields = [
            'nom_complet_gerant',
            'email_societe',
            'numero_depart',
            'smtp_email',
            'smtp_password',
        ]
        widgets = {
            'nom_complet_gerant': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ex: Jean Claude Nkurunziza'
            }),
            'email_societe': forms.EmailInput(attrs={
                'class': 'form-control',
                'placeholder': 'contact@societe.bi'
            }),
            'numero_depart': forms.NumberInput(attrs={
                'class': 'form-control',
                'placeholder': '1000'
            }),
            'smtp_email': forms.EmailInput(attrs={
                'class': 'form-control',
                'placeholder': 'votre.societe@gmail.com'
            }),
        }
        labels = {
            'nom_complet_gerant': "Nom complet du gérant",
            'email_societe': "Email officiel de la société",
            'numero_depart': "Numéro de départ des factures",
            'smtp_email': "Email SMTP (expéditeur)",
            'smtp_password': "Mot de passe d'application SMTP",
        }
        help_texts = {
            'nom_complet_gerant': "Apparaîtra sur les factures et documents officiels.",
            'email_societe': "Email principal utilisé pour les notifications.",
            'numero_depart': "Valeur de départ pour la numérotation automatique des factures (ex: FN-2026-0001).",
            'smtp_email': "Adresse Gmail utilisée pour envoyer les emails.",
            'smtp_password': "Mot de passe d'application Google (16 caractères). Laissez vide pour conserver l'actuel.",
        }

    def save(self, commit=True):
        instance = super().save(commit=False)
        password = self.cleaned_data.get('smtp_password')
        if not password and self.instance.pk:
            instance.smtp_password = Societe.objects.get(pk=self.instance.pk).smtp_password
        if commit:
            instance.save()
        return instance


# ──────────────────────────────────────────────
#  SocieteAdminConfigForm — Configuration OBR (eBMS)
# ──────────────────────────────────────────────
class SocieteAdminConfigForm(forms.ModelForm):
    obr_password = forms.CharField(
        label="Mot de passe OBR",
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Entrez le nouveau mot de passe OBR',
            'autocomplete': 'off'
        }),
        help_text="Laissez vide si vous ne souhaitez pas changer le mot de passe actuel."
    )

    class Meta:
        model = Societe
        fields = ['obr_username', 'obr_password', 'obr_system_id', 'obr_actif', 'obr_mode_production', 'obr_base_url']
        widgets = {
            'obr_base_url': forms.HiddenInput(),
        }

    def save(self, commit=True):
        instance = super().save(commit=False)
        password = self.cleaned_data.get('obr_password')

        # Si aucun nouveau mot de passe n'est saisi, on garde l'ancien
        if not password and self.instance.pk:
            instance.obr_password = Societe.objects.get(pk=self.instance.pk).obr_password

        if commit:
            instance.save()
        return instance


# ══════════════════════════════════════════════════════════
#  CONFIGURATION GÉNÉRALE DE L'APPLICATION
# ══════════════════════════════════════════════════════════

class AppConfigForm(forms.ModelForm):
    class Meta:
        model = AppConfig
        fields = ['app_name', 'logo']
        widgets = {
            'app_name': forms.TextInput(attrs={
                'class': 'form-control form-control-lg',
                'placeholder': 'Ex: WIBABI',
            }),
        }
        labels = {
            'app_name': "Nom de l'application",
            'logo': "Logo (page d'authentification)",
        }
        help_texts = {
            'logo': 'Format recommandé : PNG, 200x200px max. Laisser vide pour garder l\'icône par défaut.',
        }


# ──────────────────────────────────────────────
#  IMPORT FACTURES EXCEL
# ──────────────────────────────────────────────
class ImportFacturesExcelForm(forms.Form):
    societe = forms.ModelChoiceField(
        queryset=Societe.objects.all().order_by('nom'),
        label="Société",
        empty_label="Sélectionner une société",
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    fichier = forms.FileField(
        label="Fichier Excel (.xlsx)",
        help_text="Colonnes attendues : type, date, client, nif, designation, quantite, prix_unitaire, tva, devise, mode_paiement, ref_facture_originale, motif, prefixe, obr_registered_number, obr_registered_date",
        widget=forms.FileInput(attrs={'class': 'form-control', 'accept': '.xlsx'}),
    )
