from django.contrib import admin

from .models import MouvementCaisse


@admin.register(MouvementCaisse)
class MouvementCaisseAdmin(admin.ModelAdmin):
    list_display = ('date_mouvement', 'type_mouvement', 'montant', 'motif', 'client', 'cree_par', 'obr_mode_envoye')
    list_filter = ('type_mouvement', 'obr_mode_envoye', 'date_mouvement')
    search_fields = ('motif', 'client__nom', 'client__username')
    readonly_fields = ('obr_mode_envoye', 'cree_par', 'date_creation', 'date_modification')
