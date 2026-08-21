from django.urls import path
from . import views

app_name = 'caisse'

urlpatterns = [
    path('',                              views.mouvements_list,     name='mouvements'),
    path('entrees/nouveau/',              views.entree_creer,        name='entree_nouveau'),
    path('sorties/nouveau/',              views.sortie_creer,        name='sortie_nouveau'),
    path('mouvement/<int:pk>/supprimer/', views.supprimer_mouvement, name='supprimer'),
    path('export/depenses/excel/',        views.export_depenses_excel, name='export_depenses_excel'),
]
