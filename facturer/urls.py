# facturer/urls.py
from django.urls import path
from . import views

app_name = 'facturer'

urlpatterns = [
    # ─── Pages principales ─────────────────────────────────────────────────────
    path('',                              views.facture_liste,          name='liste'),
    path('<int:pk>/',                     views.facture_detail,         name='detail'),

    # ─── Trésorerie ────────────────────────────────────────────────────────────
    path('caisse/',                       views.caisse_list,            name='caisse_list'),
    path('banque/',                       views.banque_list,            name='banque_list'),
    path('dette/',                        views.dette_list,             name='dette_list'),
    path('dette/<int:facture_id>/payer/', views.payer_dette,            name='payer_dette'),

    # ─── Export Excel des journaux ─────────────────────────────────────────────
    path('caisse/export/excel/',          views.export_caisse_excel,    name='export_caisse_excel'),
    path('banque/export/excel/',          views.export_banque_excel,    name='export_banque_excel'),
    path('dette/export/excel/',           views.export_dette_excel,     name='export_dette_excel'),


    # ─── Annulation de facture ────────────────────────────────────────────────
    path('<int:pk>/annuler/',             views.facture_annuler,        name='annuler'),
    path('<int:pk>/renvoyer-annulation/', views.facture_renvoyer_annulation, name='renvoyer-annulation'),

    # ─── Impression et PDF ─────────────────────────────────────────────────────
    path('<int:pk>/imprimer/a4/',         views.facture_imprimer_a4,    name='imprimer-a4'),
    path('<int:pk>/imprimer/pos/',        views.facture_imprimer_pos,   name='imprimer-pos'),
    path('<int:pk>/pdf/',                 views.facture_generer_pdf,    name='generer_pdf'),
    path('<int:pk>/pos-pdf/',             views.facture_generer_pos_pdf, name='generer_pos_pdf'),

    # ─── AJAX — Gestion des lignes (avec trailing slash obligatoire) ───────────
    path('ajax/creer/',                   views.ajax_creer_facture,     name='ajax-creer-facture'),
    path('ajax/ajouter-ligne/',           views.ajax_ajouter_ligne,     name='ajax-ajouter-ligne'),
    path('ajax/modifier-ligne/',          views.ajax_modifier_ligne,    name='ajax-modifier-ligne'),
    path('ajax/supprimer-ligne/',         views.ajax_supprimer_ligne,   name='ajax-supprimer-ligne'),

    # ─── AJAX — Informations produit/service ───────────────────────────────────
    path('ajax/info-produit/<int:pk>/',   views.ajax_info_produit,      name='ajax-info-produit'),
    path('ajax/info-service/<int:pk>/',   views.ajax_info_service,      name='ajax-info-service'),

    # ─── AJAX — Package ─────────────────────────────────────────────────────
    path('ajax/info-package/<int:pk>/',   views.ajax_info_package,      name='ajax-info-package'),
    path('ajax/ajouter-package-options/', views.ajax_ajouter_package_options, name='ajax-ajouter-package-options'),

    # ─── AJAX — Pour les avoirs ────────────────────────────────────────────────
    path('ajax/factures-client/<int:client_id>/', 
         views.ajax_get_factures_client, 
         name='ajax_get_factures_client'),

    path('ajax/produits-facture/<int:facture_id>/', 
         views.ajax_get_produits_facture_originale, 
         name='ajax_get_produits_facture_originale'),

    # ─── Intégration OBR ───────────────────────────────────────────────────────
    path('ajax/envoyer-obr/<int:pk>/',    views.ajax_envoyer_obr,       name='ajax-envoyer-obr'),

     path('ajax/supprimer-facture-en-attente/', 
         views.ajax_supprimer_facture_en_attente, 
         name='ajax-supprimer-facture-en-attente'),   # ← Nom avec tirets
]