# accounts/urls.py — VERSION SINGLE-TENANT

from django.urls import path
from . import views

app_name = 'accounts'

urlpatterns = [
    # ── Authentification ──────────────────────────────────────────
    path('login/',    views.login_view,   name='login'),
    path('logout/',   views.logout_view,  name='logout'),

    # ── Profil ────────────────────────────────────────────────────
    path('profil/',   views.profil_view,  name='profil'),

    # ── SUPPRIMÉ (single-tenant) ──────────────────────────────────
    # attente/ inactif/ suspendu/ : pages liées à l'état des licences.
    # setup/ : inscription du chef d'entreprise.
    # activer/ : réactivation de licence.
]
