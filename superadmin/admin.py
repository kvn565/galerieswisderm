# superadmin/admin.py — VERSION SINGLE-TENANT
# Supprimé : admin pour CleActivation / AuditCle (licences).

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.utils.html import format_html
from .models import Utilisateur, HistoriqueConnexion, Backup
from societe.models import Societe
from django.urls import reverse_lazy
from django.utils.safestring import mark_safe


admin.site.site_url = reverse_lazy('superadmin:dashboard')
# ═══════════════════════════════════════════════════════════════
#  UTILISATEUR
# ═══════════════════════════════════════════════════════════════
@admin.register(Utilisateur)
class UtilisateurAdmin(UserAdmin):
    list_display    = ('username', 'nom', 'postnom', 'prenom', 'type_poste', 'societe', 'actif', 'is_superuser', 'date_creation')
    list_filter     = ('type_poste', 'actif', 'is_superuser', 'societe')
    search_fields   = ('username', 'nom', 'postnom', 'prenom', 'email')
    ordering        = ('-date_creation',)
    readonly_fields = ('date_creation',)

    fieldsets = (
        ("Informations personnelles", {'fields': ('username', 'password', 'nom', 'postnom', 'prenom', 'email', 'photo')}),
        ("Société & Poste", {'fields': ('societe', 'type_poste', 'actif')}),
        ("Droits Stock", {'fields': ('droit_stock_categorie', 'droit_stock_produit', 'droit_stock_fournisseur', 'droit_stock_entree', 'droit_stock_sortie')}),
        ("Droits Facturation", {'fields': ('droit_facture_pnb', 'droit_facture_fdnb', 'droit_facture_particulier')}),
        ("Autres droits", {'fields': ('droit_devis', 'droit_rapports')}),
        ("Permissions système", {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        ("Dates", {'fields': ('last_login', 'date_creation')}),
    )

    add_fieldsets = (
        (None, {'classes': ('wide',), 'fields': ('username', 'password1', 'password2', 'nom', 'postnom', 'prenom', 'email')}),
        ("Société & Poste", {'classes': ('wide',), 'fields': ('societe', 'type_poste', 'actif')}),
    )


# ═══════════════════════════════════════════════════════════════
#  HISTORIQUE CONNEXION
# ═══════════════════════════════════════════════════════════════
@admin.register(HistoriqueConnexion)
class HistoriqueConnexionAdmin(admin.ModelAdmin):
    list_display    = ('utilisateur', 'date_connexion', 'date_deconnexion', 'duree_formatee', 'adresse_ip')
    list_filter     = ('date_connexion',)
    search_fields   = ('utilisateur__username', 'adresse_ip')
    readonly_fields = ('utilisateur', 'date_connexion', 'date_deconnexion', 'adresse_ip', 'user_agent')
    ordering        = ('-date_connexion',)


# ═══════════════════════════════════════════════════════════════
#  BACKUP
# ═══════════════════════════════════════════════════════════════
@admin.register(Backup)
class BackupAdmin(admin.ModelAdmin):
    list_display    = ('date_backup', 'type_backup', 'effectue_par', 'taille_lisible', 'succes')
    list_filter     = ('type_backup', 'succes', 'date_backup')
    search_fields   = ('effectue_par__username', 'message')
    readonly_fields = ('date_backup', 'effectue_par', 'type_backup', 'fichier', 'taille_fichier', 'message')
    ordering        = ('-date_backup',)


# ═══════════════════════════════════════════════════════════════
#  SOCIÉTÉ
# ═══════════════════════════════════════════════════════════════
@admin.register(Societe)
class SocieteAdmin(admin.ModelAdmin):

    list_display = (
        'nom',
        'nif',
        'forme',
        'secteur',
        'telephone',
        'province',
        'centre_fiscale',
        'assujeti_tva',
        'obr_statut_badge',
        'date_creation',
    )

    list_filter  = ('centre_fiscale', 'assujeti_tva', 'assujeti_tc', 'province', 'obr_actif', 'obr_mode_production')
    search_fields = ('nom', 'nif', 'registre', 'telephone', 'commune', 'quartier')
    ordering = ('-date_creation',)

    readonly_fields = (
        'date_creation',
        'date_modification',
        'adresse_complete',
        'obr_statut_badge',
    )

    fieldsets = (
        ('Identification légale', {
            'fields': ('nom', 'nif', 'forme', 'secteur', 'registre', 'boite_postal', 'telephone')
        }),
        ('Adresse', {
            'fields': ('province', 'commune', 'quartier', 'avenue', 'numero', 'adresse_complete')
        }),
        ('Fiscalité', {
            'fields': ('centre_fiscale', 'assujeti_tva', 'assujeti_tc', 'assujeti_pfl')
        }),

        # ==================== SECTION OBR ====================
        ('🔐 Configuration API OBR (eBMS)', {
            'fields': (
                'obr_actif',
                'obr_mode_production',      # Toggle
                'obr_username',
                'obr_password',
                'obr_system_id',
                'obr_base_url',             # Gardé en lecture seule
                'obr_statut_badge',
            ),
            'description': mark_safe(
                '<strong>Mode de connexion OBR :</strong><br>'
                '• <strong>TEST</strong> (défaut) → Port 9443<br>'
                '• <strong>PRODUCTION</strong> → Port 8443<br><br>'
                'Le champ <code>obr_base_url</code> est mis à jour automatiquement selon le mode.'
            ),
            'classes': ('collapse',),
        }),

        ('Gérant & Paramétrage', {
            'fields': ('nom_complet_gerant', 'numero_depart', 'email_societe'),
            'classes': ('collapse',),
        }),
        ('Traçabilité', {
            'fields': ('date_creation', 'date_modification'),
            'classes': ('collapse',)
        }),
    )

    def save_model(self, request, obj, form, change):
        """Mise à jour automatique de l'URL OBR selon le mode"""
        # Mise à jour automatique de l'URL
        if hasattr(obj, 'obr_mode_production'):
            if obj.obr_mode_production:
                obj.obr_base_url = "https://ebms.obr.gov.bi:8443/ebms_api"
            else:
                obj.obr_base_url = "https://ebms.obr.gov.bi:9443/ebms_api"

        super().save_model(request, obj, form, change)

    # ==================== AFFICHAGES ====================
    def obr_statut_badge(self, obj):
        if not obj.obr_actif:
            return '<span class="badge bg-secondary">⭕ Inactif</span>'

        mode = "🟢 PRODUCTION" if getattr(obj, 'obr_mode_production', False) else "🔵 TEST"
        if obj.obr_configure:
            return format_html('<span class="badge bg-success">✅ Configuré ({})</span>', mode)
        else:
            return '<span class="badge bg-warning">⚠️ Identifiants manquants</span>'

    obr_statut_badge.short_description = "Statut OBR"
    obr_statut_badge.allow_tags = True
