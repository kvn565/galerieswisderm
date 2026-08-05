from django.contrib import admin

from .models import Package, PackageOption, PackageOptionLigne


class PackageOptionLigneInline(admin.TabularInline):
    model = PackageOptionLigne
    extra = 1


class PackageOptionInline(admin.TabularInline):
    model = PackageOption
    fk_name = 'package'
    extra = 1


@admin.register(Package)
class PackageAdmin(admin.ModelAdmin):
    list_display = ('nom', 'societe', 'actif', 'date_creation')
    list_filter = ('actif', 'societe')
    search_fields = ('nom', 'description')
    inlines = [PackageOptionInline]


@admin.register(PackageOption)
class PackageOptionAdmin(admin.ModelAdmin):
    list_display = ('libelle', 'package', 'prix_ht', 'catalogue_total', 'reduction', 'actif')
    list_filter = ('actif', 'package', 'package__societe')
    search_fields = ('libelle', 'package__nom')
    inlines = [PackageOptionLigneInline]


@admin.register(PackageOptionLigne)
class PackageOptionLigneAdmin(admin.ModelAdmin):
    list_display = ('produit', 'option', 'quantite')
    list_filter = ('option__package__societe',)
    search_fields = ('produit__designation',)
