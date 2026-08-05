# accounts/views.py — VERSION SINGLE-TENANT
# Logique : une seule société, pas de licence, pas d'inscription.
#   - Superadmin → espace administration
#   - Directeur / employés → espace de gestion de la société

from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Sum

from datetime import date, timedelta
from collections import defaultdict

from .forms import ConnexionForm, ProfilForm, MotDePasseForm
from superadmin.models import Utilisateur, HistoriqueConnexion






# ─────────────────────────────────────────────────────────────────
#  HELPERS
# ─────────────────────────────────────────────────────────────────

def _get_ip(request):
    return (
        request.META.get('HTTP_X_FORWARDED_FOR', '').split(',')[0].strip()
        or request.META.get('REMOTE_ADDR', '')
    )


# ─────────────────────────────────────────────────────────────────
#  LOGIN
# ─────────────────────────────────────────────────────────────────

def login_view(request):
    """
    Connexion utilisateur — VERSION SINGLE-TENANT.

    Plus aucune vérification de licence : l'accès est permanent.
    - Compte désactivé → refus d'accès.
    - Superadmin → espace d'administration.
    - Directeur / employés → espace de gestion de la société.
    """
    if request.user.is_authenticated:
        if request.user.is_superuser:
            return redirect('superadmin:dashboard')
        return redirect('accueil')

    form = ConnexionForm(request.POST or None)

    if request.method == 'POST' and form.is_valid():
        username = form.cleaned_data['username']
        password = form.cleaned_data['password']
        remember = form.cleaned_data.get('remember', False)
        ip       = _get_ip(request)

        user = authenticate(request, username=username, password=password)

        if user is not None:

            # ── Compte désactivé ─────────────────────────────────
            if not user.actif:
                form.add_error(None, "Votre compte a été désactivé. Contactez l'administrateur.")
                _log_connexion(user, ip, request)
                return render(request, 'accounts/login.html', {'form': form})

            # ── Superadmin → accès direct ─────────────────────────
            if user.is_superuser:
                login(request, user)
                _log_connexion(user, ip, request)
                _set_session_expiry(request, remember)
                return redirect('superadmin:dashboard')

            # ── Utilisateur normal → société obligatoire ──────────
            if not user.societe:
                form.add_error(None, "Aucune société associée à votre compte.")
                return render(request, 'accounts/login.html', {'form': form})

            login(request, user)
            _log_connexion(user, ip, request)
            _set_session_expiry(request, remember)
            user.save(update_fields=['last_login'])

            # Accès permanent : direction vers l'espace de gestion
            return redirect('accueil')

        else:
            # ── Identifiants incorrects ───────────────────────────
            try:
                user_echec = Utilisateur.objects.get(username=username)
                _log_connexion(user_echec, ip, request)
            except Utilisateur.DoesNotExist:
                pass
            form.add_error(None, "Identifiants incorrects.")

    return render(request, 'accounts/login.html', {'form': form})


def _log_connexion(user, ip, request):
    """Enregistre une tentative de connexion dans l'historique."""
    try:
        HistoriqueConnexion.objects.create(
            utilisateur=user,
            adresse_ip=ip,
            user_agent=request.META.get('HTTP_USER_AGENT', ''),
        )
    except Exception:
        pass


def _set_session_expiry(request, remember):
    """Gère 'Se souvenir de moi' → session longue ou fermeture navigateur."""
    if remember:
        request.session.set_expiry(60 * 60 * 24 * 30)  # 30 jours
    else:
        request.session.set_expiry(0)  # Expire à la fermeture du navigateur


# ─────────────────────────────────────────────────────────────────
#  LOGOUT
# ─────────────────────────────────────────────────────────────────

def logout_view(request):
    """Déconnexion — termine la session et marque la déconnexion dans l'historique."""
    if request.user.is_authenticated:
        try:
            conn = HistoriqueConnexion.objects.filter(
                utilisateur=request.user,
                date_deconnexion__isnull=True,
            ).order_by('-date_connexion').first()
            if conn:
                conn.terminer_session()
        except Exception:
            pass
    logout(request)
    return redirect('accounts:login')


# ─────────────────────────────────────────────────────────────────
#  PROFIL
#  ✅ AJOUTÉ : base.html référence {% url 'accounts:profil' %}
# ─────────────────────────────────────────────────────────────────

@login_required
def profil_view(request):
    """
    Page profil : modifier infos personnelles + changer de mot de passe.
    Deux formulaires indépendants sur la même page.
    """
    profil_form = ProfilForm(instance=request.user)
    mdp_form    = MotDePasseForm(user=request.user)

    if request.method == 'POST':

        if 'changer_profil' in request.POST:
            profil_form = ProfilForm(request.POST, instance=request.user)
            if profil_form.is_valid():
                profil_form.save()
                messages.success(request, "✅ Informations mises à jour avec succès.")
                return redirect('accounts:profil')

        elif 'changer_mdp' in request.POST:
            mdp_form = MotDePasseForm(user=request.user, data=request.POST)
            if mdp_form.is_valid():
                mdp_form.save()
                # Maintenir la session après changement de mot de passe
                update_session_auth_hash(request, request.user)
                messages.success(request, "✅ Mot de passe modifié avec succès.")
                return redirect('accounts:profil')

    return render(request, 'accounts/profil.html', {
        'profil_form': profil_form,
        'mdp_form':    mdp_form,
    })


# ─────────────────────────────────────────────────────────────────
#  ACCUEIL
# ─────────────────────────────────────────────────────────────────

@login_required
def accueil_view(request):
    """Accueil principal après connexion — accès permanent (single-tenant).

    Le superadmin ne voit JAMAIS l'espace de travail de la société :
    il est redirigé vers son tableau de bord d'administration.
    """
    if request.user.is_superuser:
        return redirect('superadmin:dashboard')

    from facturer.models import Facture
    from clients.models import Client
    from produits.models import Produit
    from stock.models import EntreeStock, SortieStock
    from fournisseurs.models import Fournisseur
    from categories.models import Categorie
    from services.models import Service
    from taux.models import TauxTVA

    societe = request.societe or getattr(request.user, 'societe', None)

    compteurs = {}
    labels    = []
    ca_data   = []

    if societe is not None:
        mode_actif = societe.mode_actif

        compteurs = {
            'factures':     Facture.objects.filter(societe=societe, obr_mode_envoye=mode_actif).count(),
            'clients':      Client.objects.filter(societe=societe, obr_mode_envoye=mode_actif).count(),
            'produits':     Produit.objects.filter(societe=societe, obr_mode_envoye=mode_actif).count(),
            'entrees':      EntreeStock.objects.filter(societe=societe, obr_mode_envoye=mode_actif).count(),
            'sorties':      SortieStock.objects.filter(societe=societe, obr_mode_envoye=mode_actif).count(),
            'fournisseurs': Fournisseur.objects.filter(societe=societe, obr_mode_envoye=mode_actif).count(),
            'categories':   Categorie.objects.filter(societe=societe, obr_mode_envoye=mode_actif).count(),
            'services':     Service.objects.filter(societe=societe, obr_mode_envoye=mode_actif).count(),
            'taux':         TauxTVA.objects.filter(societe=societe, obr_mode_envoye=mode_actif).count(),
        }

        # ── Graphique CA 30 jours (factures envoyées OBR) ──
        today = date.today()
        start_date = today - timedelta(days=30)
        factures = Facture.objects.filter(
            societe=societe,
            obr_mode_envoye=mode_actif,
            date_facture__gte=start_date,
            statut_obr='ENVOYE',
        ).values('date_facture').annotate(total_ca=Sum('total_ttc')).order_by('date_facture')

        ca_dict = defaultdict(int)
        for f in factures:
            ca_dict[f['date_facture']] = float(f['total_ca'] or 0)

        for i in range(30, -1, -1):
            current_date = today - timedelta(days=i)
            labels.append(current_date.strftime("%d %b"))
            ca_data.append(ca_dict[current_date])

    return render(request, 'accueil.html', {
        'compteurs': compteurs,
        'labels':    labels,
        'ca_data':   ca_data,
    })


# ─────────────────────────────────────────────────────────────────
#  SUPPRIMÉ (single-tenant)
# ─────────────────────────────────────────────────────────────────
#  - _get_statut_societe : logique licence (clés d'activation)
#  - attente_view / inactif_view / suspendu_view : pages d'état licence
#  - setup_view : inscription du chef d'entreprise
#  - activer_licence_view : réactivation de licence
