# superadmin/urls.py — VERSION SINGLE-TENANT
# LOGIQUE : une seule société, pas de licence, pas d'inscription chef.
# Le superadmin gère : utilisateurs, configuration de la société (OBR), backups, etc.

from django.urls import path
from . import views
from django.contrib.auth import views as auth_views

app_name = 'superadmin'

urlpatterns = [

    # ── Dashboard ─────────────────────────────────────────────────
    path('', views.dashboard, name='dashboard'),

    # ── Utilisateurs ──────────────────────────────────────────────
    path('utilisateurs/',                       views.utilisateurs_liste,         name='utilisateurs'),
    path('utilisateurs/creer/',                 views.ajax_creer_utilisateur,     name='user_creer'),
    path('utilisateurs/<int:pk>/modifier/',     views.ajax_modifier_utilisateur,  name='user_modifier'),
    path('utilisateurs/<int:pk>/supprimer/',    views.ajax_supprimer_utilisateur, name='user_supprimer'),
    path('utilisateurs/<int:pk>/mdp/',          views.ajax_changer_mot_de_passe,  name='user_mdp'),
    path('utilisateurs/<int:pk>/info/',         views.ajax_info_utilisateur,      name='user_info'),
    path('societes/gestion/', views.societe_gestion_liste, name='societe_gestion_liste'),
    path('societes/gestion/<int:pk>/edit/', views.societe_gestion_modifier, name='societe_gestion_modifier'),
    path('login/', auth_views.LoginView.as_view(template_name='superadmin/login.html'), name='login'),

    # ── Backup ────────────────────────────────────────────────────
    path('backup/',                             views.backup_page,        name='backup'),
    path('backup/creer/',                       views.backup_creer,       name='backup_creer'),
    path('backup/<int:pk>/telecharger/',        views.backup_telecharger, name='backup_telecharger'),

    # ── Configuration générale ────────────────────────────────────
    path('configuration/',                      views.app_config,                name='app_config'),

    # ── Réinitialisation ──────────────────────────────────────────
    path('reinitialisation/',                   views.reinitialisation_page,      name='reinitialisation'),
    path('reinitialisation/confirmer/',         views.reinitialisation_confirmer, name='reinitialisation_confirmer'),

    # ── Suivi Stock Global ────────────────────────────────────────
    path('transactions/entrees/',               views.stock_entrees,      name='stock_entrees'),
    path('transactions/sorties/',               views.stock_sorties,      name='stock_sorties'),

    # ── Import Factures ───────────────────────────────────────────
    path('import-factures/',                  views.import_factures,              name='import_factures'),
    path('import-factures/liste/',            views.liste_factures_importees,     name='liste_factures_importees'),
    path('import-factures/<int:pk>/supprimer/', views.supprimer_facture_importee, name='supprimer_facture_importee'),
    path('import-factures/vider/',            views.vider_factures_importees,     name='vider_factures_importees'),

    # ── Packages (forfaits avec options) ─────────────────────────
    path('packages/',                         views.packages_liste,      name='packages_liste'),
    path('packages/creer/',                   views.package_form,        name='package_creer'),
    path('packages/<int:pk>/modifier/',       views.package_form,        name='package_modifier'),
    path('packages/enregistrer/',             views.package_save,        name='package_save'),
    path('packages/<int:pk>/enregistrer/',    views.package_save,        name='package_save_pk'),
    path('packages/<int:pk>/supprimer/',      views.package_supprimer,   name='package_supprimer'),

    # ── Export des données (Excel) ───────────────────────────────
    path('export-donnees/',                   views.export_donnees,      name='export_donnees'),
    path('export-donnees/<str:entite>/',      views.export_excel,        name='export_excel'),
]
