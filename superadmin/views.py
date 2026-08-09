# superadmin/views.py — VERSION SINGLE-TENANT
# LOGIQUE :
#   Une seule société (seedée), pas d'inscription chef, pas de licences.
#   Le superadmin gère : utilisateurs, configuration de la société (OBR), backups.
#   L'envoi des factures à l'OBR est intégralement conservé.

import os
import json
from decimal import Decimal, ROUND_DOWN

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db import transaction
from django.db.models import Q, Sum, Max
from django.http import JsonResponse, FileResponse
from django.views.decorators.http import require_POST
from django.core import management
from django.conf import settings
from django.utils import timezone
from django.core.paginator import Paginator
from datetime import date, timedelta
from collections import defaultdict


from .models import Utilisateur, HistoriqueConnexion, Backup, AppConfig
from societe.models import Societe
from stock.models import EntreeStock, SortieStock
from produits.models import Produit
from packages.models import Package, PackageOption, PackageOptionLigne, option_principale, prix_ht_principal
from rapports.utils import generer_excel
from .export_utils import (
    EXPORT_ENTITES, EXPORT_CARTES, EXPORT_GROUPES, MODES_OBR,
)
from .forms import (
    UtilisateurCreationForm, UtilisateurModificationForm, ChangerMotDePasseForm,
    SocieteGeranceForm,
    SocieteAdminConfigForm,
    AppConfigForm,
    ImportFacturesExcelForm,
)


# ═══════════════════════════════════════════════════════════════
#  DÉCORATEURS
# ═══════════════════════════════════════════════════════════════

def superadmin_required(view_func):
    @login_required
    def wrapper(request, *args, **kwargs):
        if not request.user.is_superuser:
            messages.error(request, "Accès réservé à l'administrateur.")
            return redirect('accounts:login')
        return view_func(request, *args, **kwargs)
    return wrapper

def est_superadmin(user):
    return user.is_superuser


# ═══════════════════════════════════════════════════════════════
#  DASHBOARD (single-tenant)
#  Statistiques de la société unique + envoi OBR conservé.
# ═══════════════════════════════════════════════════════════════

@superadmin_required
def dashboard(request):
    today = date.today()

    # Société unique (single-tenant)
    societe = request.societe or Societe.objects.first()
    if not societe:
        return render(request, 'superadmin/dashboard.html', {'societe': None})

    from facturer.models import Facture

    # Partition de données selon le mode OBR actif (HORS_LIGNE/TEST/PRODUCTION)
    mode_actif = societe.mode_actif

    # ==================== STATISTIQUES ====================
    factures_totales    = Facture.objects.filter(societe=societe, obr_mode_envoye=mode_actif).count()
    factures_obr        = Facture.objects.filter(societe=societe, obr_mode_envoye=mode_actif, statut_obr='ENVOYE').count()
    factures_attente    = Facture.objects.filter(societe=societe, obr_mode_envoye=mode_actif, statut_obr='EN_ATTENTE').count()
    factures_erreur     = Facture.objects.filter(societe=societe, obr_mode_envoye=mode_actif, statut_obr='ECHEC').count()
    ca_total            = Facture.objects.filter(societe=societe, obr_mode_envoye=mode_actif, statut_obr='ENVOYE').aggregate(t=Sum('total_ttc'))['t'] or 0

    debut_mois = today.replace(day=1)
    ca_mois    = Facture.objects.filter(
        societe=societe, obr_mode_envoye=mode_actif, statut_obr='ENVOYE', date_facture__gte=debut_mois
    ).aggregate(t=Sum('total_ttc'))['t'] or 0

    stats = {
        'total_utilisateurs': Utilisateur.objects.filter(societe=societe).count(),
        'total_factures':     factures_totales,
        'factures_obr':       factures_obr,
        'factures_attente':   factures_attente,
        'factures_erreur':    factures_erreur,
        'ca_total':           ca_total,
        'ca_mois':            ca_mois,
    }

    # ==================== DERNIÈRES FACTURES ====================
    dernieres_factures = Facture.objects.filter(societe=societe, obr_mode_envoye=mode_actif).order_by('-date_creation')[:10]

    # ==================== GRAPHIQUE 30 JOURS (CA envoyé OBR) ====================
    labels  = []
    ca_data = []

    start_date = today - timedelta(days=30)
    factures = Facture.objects.filter(
        societe=societe,
        obr_mode_envoye=mode_actif,
        date_facture__gte=start_date,
        statut_obr='ENVOYE'
    ).values('date_facture').annotate(total_ca=Sum('total_ttc')).order_by('date_facture')

    ca_dict = defaultdict(int)
    for f in factures:
        ca_dict[f['date_facture']] = float(f['total_ca'] or 0)

    for i in range(30, -1, -1):
        current_date = today - timedelta(days=i)
        labels.append(current_date.strftime("%d %b"))
        ca_data.append(ca_dict[current_date])

    context = {
        'societe': societe,
        'stats': stats,
        'mode_actif': mode_actif,
        'mode_actif_label': societe.mode_actif_label,
        'dernieres_factures': dernieres_factures,

        # Graphique
        'labels': labels,
        'ca_data': ca_data,
    }

    return render(request, 'superadmin/dashboard.html', context)
# ═══════════════════════════════════════════════════════════════
#  GESTION DES UTILISATEURS
# ═══════════════════════════════════════════════════════════════

@superadmin_required
def utilisateurs_liste(request):
    q = request.GET.get('q', '')
    poste = request.GET.get('poste', '')
    statut = request.GET.get('statut', '')

    utilisateurs = Utilisateur.objects.all().order_by('-date_creation')

    if q:
        utilisateurs = utilisateurs.filter(
            Q(nom__icontains=q) | Q(prenom__icontains=q) |
            Q(postnom__icontains=q) | Q(username__icontains=q)
        )
    if poste:
        utilisateurs = utilisateurs.filter(type_poste=poste)
    if statut == 'actif':
        utilisateurs = utilisateurs.filter(actif=True)
    elif statut == 'inactif':
        utilisateurs = utilisateurs.filter(actif=False)

    # Pagination 10 par page
    paginator = Paginator(utilisateurs, 10)
    page_number = request.GET.get('page')
    users_page = paginator.get_page(page_number)

    stats = {
        'total': Utilisateur.objects.count(),
        'actifs': Utilisateur.objects.filter(actif=True).count(),
        'inactifs': Utilisateur.objects.filter(actif=False).count(),
        'superadmins': Utilisateur.objects.filter(is_superuser=True).count(),
    }

    return render(request, 'superadmin/utilisateurs.html', {
        'utilisateurs': users_page,
        'stats': stats,
        'q': q,
        'poste': poste,
        'statut': statut,
        'types_poste': Utilisateur.TYPES_POSTE,
        'paginator': paginator,
    })

@login_required
@require_POST
def ajax_creer_utilisateur(request):
    if not request.user.is_superuser:
        return JsonResponse({'success': False, 'error': 'Permission refusée'}, status=403)
    form = UtilisateurCreationForm(request.POST, request.FILES)
    if form.is_valid():
        utilisateur = form.save(commit=False)
        # Single-tenant : le superadmin n'a pas de société ; on attache
        # automatiquement la société unique du système.
        from societe.models import Societe
        societe_unique = Societe.objects.first()
        if not utilisateur.is_superuser and societe_unique:
            utilisateur.societe = societe_unique
        utilisateur.save()
        return JsonResponse({'success': True, 'message': f"Utilisateur {utilisateur.username} créé."})
    return JsonResponse({'success': False, 'errors': {f: e[0] for f, e in form.errors.items()}}, status=400)


@login_required
@require_POST
def ajax_modifier_utilisateur(request, pk):
    if not request.user.is_superuser:
        return JsonResponse({'success': False, 'error': 'Permission refusée'}, status=403)
    utilisateur = get_object_or_404(Utilisateur, pk=pk)
    etait_superuser = utilisateur.is_superuser
    etait_actif = utilisateur.actif
    form = UtilisateurModificationForm(request.POST, request.FILES, instance=utilisateur)
    if form.is_valid():
        # Garde-fou d'auto-protection : le superadmin ne peut ni se
        # rétrograder ni se désactiver lui-même (risque de verrouillage).
        if utilisateur.pk == request.user.pk:
            if etait_superuser and not form.cleaned_data.get('is_superuser'):
                return JsonResponse({
                    'success': False,
                    'error': 'Impossible de retirer le statut super administrateur à votre propre compte.'
                }, status=400)
            if etait_actif and not form.cleaned_data.get('actif'):
                return JsonResponse({
                    'success': False,
                    'error': 'Impossible de désactiver votre propre compte.'
                }, status=400)
        form.save()
        return JsonResponse({'success': True, 'message': f"{utilisateur.username} modifié."})
    return JsonResponse({'success': False, 'errors': {f: e[0] for f, e in form.errors.items()}}, status=400)


@login_required
@require_POST
def ajax_supprimer_utilisateur(request, pk):
    if not request.user.is_superuser:
        return JsonResponse({'success': False, 'error': 'Permission refusée'}, status=403)
    utilisateur = get_object_or_404(Utilisateur, pk=pk)
    if utilisateur.pk == request.user.pk:
        return JsonResponse({'success': False, 'error': 'Impossible de supprimer votre propre compte.'}, status=400)
    username = utilisateur.username
    utilisateur.delete()
    return JsonResponse({'success': True, 'message': f"{username} supprimé."})


@login_required
@require_POST
def ajax_changer_mot_de_passe(request, pk):
    if not request.user.is_superuser:
        return JsonResponse({'success': False, 'error': 'Permission refusée'}, status=403)
    utilisateur = get_object_or_404(Utilisateur, pk=pk)
    form = ChangerMotDePasseForm(request.POST)
    if form.is_valid():
        utilisateur.set_password(form.cleaned_data['nouveau_mot_de_passe'])
        utilisateur.save()
        return JsonResponse({'success': True, 'message': f"Mot de passe de {utilisateur.username} changé."})
    return JsonResponse({'success': False, 'errors': {f: e[0] for f, e in form.errors.items()}}, status=400)


@login_required
def ajax_info_utilisateur(request, pk):
    u = get_object_or_404(Utilisateur, pk=pk)
    return JsonResponse({
        'id': u.pk, 'nom': u.nom, 'postnom': u.postnom, 'prenom': u.prenom,
        'username': u.username, 'email': u.email or '', 'type_poste': u.type_poste,
        'actif': u.actif, 'is_superuser': u.is_superuser,
        'droit_stock_categorie': u.droit_stock_categorie,
        'droit_stock_produit': u.droit_stock_produit,
        'droit_stock_fournisseur': u.droit_stock_fournisseur,
        'droit_stock_entree': u.droit_stock_entree,
        'droit_stock_sortie': u.droit_stock_sortie,
        'droit_facture_pnb': u.droit_facture_pnb,
        'droit_facture_fdnb': u.droit_facture_fdnb,
        'droit_facture_particulier': u.droit_facture_particulier,
        'droit_devis': u.droit_devis,
        'droit_rapports': u.droit_rapports,
    })


# ————————————————————————————————————————————————————————————————————————————————————————————————————
#  BACKUP & RÉINITIALISATION
# ————————————————————————————————————————————————————————————————————————————————————————————————————

@login_required
@user_passes_test(est_superadmin)
def backup_page(request):
    backups = Backup.objects.all().order_by('-date_backup')[:20]
    return render(request, 'superadmin/backup.html', {'backups': backups})


@login_required
@user_passes_test(est_superadmin)
@require_POST
def backup_creer(request):
    try:
        backup_dir = os.path.join(settings.MEDIA_ROOT, 'backups')
        os.makedirs(backup_dir, exist_ok=True)
        timestamp = timezone.now().strftime('%Y%m%d_%H%M%S')
        filename  = f'backup_{timestamp}.json'
        filepath  = os.path.join(backup_dir, filename)
        with open(filepath, 'w', encoding='utf-8') as f:
            management.call_command('dumpdata', '--indent', '2', stdout=f,
                                    exclude=['contenttypes', 'auth.permission'])
        file_size = os.path.getsize(filepath)
        backup = Backup.objects.create(
            effectue_par=request.user, type_backup='COMPLET',
            fichier=f'backups/{filename}', taille_fichier=file_size,
            succes=True, message=f"Backup créé : {file_size} octets"
        )
        messages.success(request, f"✅ Backup créé ({backup.taille_lisible})")
    except Exception as e:
        Backup.objects.create(effectue_par=request.user, type_backup='COMPLET', succes=False, message=str(e))
        messages.error(request, f"❌ Erreur : {e}")
    return redirect('superadmin:backup')


@login_required
@user_passes_test(est_superadmin)
def backup_telecharger(request, pk):
    backup = get_object_or_404(Backup, pk=pk)
    if not backup.fichier or not os.path.exists(backup.fichier.path):
        messages.error(request, "Fichier introuvable.")
        return redirect('superadmin:backup')
    return FileResponse(open(backup.fichier.path, 'rb'), as_attachment=True,
                        filename=os.path.basename(backup.fichier.path))


# ═══════════════════════════════════════════════════════════════
#  CONFIGURATION GÉNÉRALE DE L'APPLICATION
# ═══════════════════════════════════════════════════════════════

@login_required
@user_passes_test(est_superadmin)
def app_config(request):
    config = AppConfig.objects.first()
    if not config:
        config = AppConfig.objects.create(app_name='WIBABI')

    if request.method == 'POST':
        form = AppConfigForm(request.POST, request.FILES, instance=config)
        if form.is_valid():
            form.save()
            messages.success(request, "Configuration mise à jour.")
            return redirect('superadmin:app_config')
    else:
        form = AppConfigForm(instance=config)

    return render(request, 'superadmin/app_config.html', {
        'form': form,
        'config': config,
    })


@login_required
@user_passes_test(est_superadmin)
def reinitialisation_page(request):
    return render(request, 'superadmin/reinitialisation.html')


@login_required
@user_passes_test(est_superadmin)
@require_POST
def reinitialisation_confirmer(request):
    if request.POST.get('confirmation', '') != 'REINITIALISER':
        messages.error(request, "Confirmation incorrecte.")
        return redirect('superadmin:reinitialisation')
    from .reinitialisation import reinitialiser
    try:
        rapport = reinitialiser()
        messages.success(request, "✅ Système réinitialisé : %s" % rapport)
        return redirect('superadmin:dashboard')
    except Exception as e:
        messages.error(request, f"❌ Erreur : {e}")
        return redirect('superadmin:reinitialisation')

#  GESTION DES SOCIÉTÉS (Superadmin) — Nouveau menu regroupé
# ═══════════════════════════════════════════════════════════════



@superadmin_required
def societe_gestion_liste(request):
    """
    Liste paginée des sociétés (10 par page).
    """
    societes_list = Societe.objects.all().order_by('nom')

    # Pagination : 10 sociétés par page
    paginator = Paginator(societes_list, 10)
    page_number = request.GET.get('page')
    societes = paginator.get_page(page_number)

    return render(request, 'superadmin/societe_gestion_liste.html', {
        'societes': societes,
        'page_title': 'Gestion des Sociétés',
        'paginator': paginator,   # pour afficher les numéros de pages
    })


@superadmin_required
def societe_gestion_modifier(request, pk):
    societe = get_object_or_404(Societe, pk=pk)

    if request.method == 'POST':
        print("=== POST brut ===")
        print("obr_password reçu:", repr(request.POST.get('obr_password')))

        form     = SocieteGeranceForm(request.POST, instance=societe)
        obr_form = SocieteAdminConfigForm(request.POST, instance=societe)

        print("obr_form valid:", obr_form.is_valid())
        print("obr_form errors:", obr_form.errors)
        if obr_form.is_valid():
            print("obr_password cleaned:", repr(obr_form.cleaned_data.get('obr_password')))

        if form.is_valid() and obr_form.is_valid():
            with transaction.atomic():
                gerance = form.save(commit=False)
                obr     = obr_form.save(commit=False)

                societe.nom_complet_gerant = gerance.nom_complet_gerant
                societe.email_societe      = gerance.email_societe
                societe.numero_depart      = gerance.numero_depart
                societe.smtp_email         = gerance.smtp_email
                societe.smtp_password      = gerance.smtp_password
                societe.obr_actif          = obr.obr_actif
                societe.obr_username       = obr.obr_username
                societe.obr_system_id      = obr.obr_system_id
                societe.obr_mode_production = obr.obr_mode_production
                societe.obr_base_url       = obr.obr_base_url
                societe.obr_password       = obr.obr_password

                print("=== AVANT SAVE ===")
                print("societe.obr_password:", repr(societe.obr_password))

                societe.save()

                print("=== APRÈS SAVE ===")
                societe.refresh_from_db()
                print("obr_password en base:", repr(societe.obr_password))

            messages.success(request, f"✅ Paramètres de « {societe.nom} » mis à jour.")
            return redirect('superadmin:societe_gestion_liste')
        else:
            messages.error(request, "Veuillez corriger les erreurs ci-dessous.")

    else:
        form     = SocieteGeranceForm(instance=societe)
        obr_form = SocieteAdminConfigForm(instance=societe)
    return render(request, 'superadmin/societe_gestion_form.html', {
        'form': form,
        'obr_form': obr_form,
        'societe': societe,
        'page_title': f"Modifier les paramètres de {societe.nom}",
    })


# ═══════════════════════════════════════════════════════════════
#  SUIVI GLOBAL DES STOCKS (Transactions)
# ═══════════════════════════════════════════════════════════════

@superadmin_required
def stock_entrees(request):
    """Liste globale des entrées stock, groupée par société."""
    q        = request.GET.get('q', '')
    statut   = request.GET.get('statut', '')
    type_mvt = request.GET.get('type', '')
    societe_id = request.GET.get('societe', '')
    page_num = request.GET.get('page', 1)

    societe = request.societe or Societe.objects.first()
    mode_actif = societe.mode_actif if societe else None

    entrees_all = EntreeStock.objects.all().select_related('produit', 'societe')
    if mode_actif:
        entrees_all = entrees_all.filter(obr_mode_envoye=mode_actif)

    if q:
        entrees_all = entrees_all.filter(
            Q(produit__designation__icontains=q) |
            Q(produit__code__icontains=q) |
            Q(numero_ref__icontains=q)
        )
    if statut:
        entrees_all = entrees_all.filter(statut_obr=statut)
    if type_mvt:
        entrees_all = entrees_all.filter(type_entree=type_mvt)
    if societe_id:
        entrees_all = entrees_all.filter(societe_id=societe_id)

    stats = {
        'total': entrees_all.count(),
        'en_attente': entrees_all.filter(statut_obr='EN_ATTENTE').count(),
        'envoyes': entrees_all.filter(statut_obr='ENVOYE').count(),
    }

    societes_list = Societe.objects.filter(entrees_stock__in=entrees_all).distinct().order_by('nom')
    paginator = Paginator(societes_list, 10)
    page_obj = paginator.get_page(page_num)

    grouped_data = []
    for s in page_obj:
        grouped_data.append({
            'societe': s,
            'entrees': entrees_all.filter(societe=s).order_by('-date_creation')
        })

    return render(request, 'superadmin/stock_entrees.html', {
        'grouped_data': grouped_data,
        'page_obj': page_obj,
        'stats': stats,
        'q': q,
        'statut': statut,
        'type_mvt': type_mvt,
        'societe_id': societe_id,
        'societes': Societe.objects.all().order_by('nom'),
        'types': EntreeStock.TYPE_ENTREE_CHOICES,
        'statuts': EntreeStock.STATUT_OBR_CHOICES,
        'mode_actif': mode_actif,
        'mode_actif_label': societe.mode_actif_label if societe else '',
    })


@superadmin_required
def stock_sorties(request):
    """Liste globale des sorties stock, groupée par société."""
    q        = request.GET.get('q', '')
    statut   = request.GET.get('statut', '')
    type_mvt = request.GET.get('type', '')
    societe_id = request.GET.get('societe', '')
    page_num = request.GET.get('page', 1)

    societe = request.societe or Societe.objects.first()
    mode_actif = societe.mode_actif if societe else None

    sorties_all = SortieStock.objects.all().select_related('entree_stock__produit', 'societe')
    if mode_actif:
        sorties_all = sorties_all.filter(obr_mode_envoye=mode_actif)

    if q:
        sorties_all = sorties_all.filter(
            Q(entree_stock__produit__designation__icontains=q) |
            Q(entree_stock__produit__code__icontains=q) |
            Q(code__icontains=q)
        )
    if statut:
        sorties_all = sorties_all.filter(statut_obr=statut)
    if type_mvt:
        sorties_all = sorties_all.filter(type_sortie=type_mvt)
    if societe_id:
        sorties_all = sorties_all.filter(societe_id=societe_id)

    stats = {
        'total': sorties_all.count(),
        'en_attente': sorties_all.filter(statut_obr='EN_ATTENTE').count(),
        'envoyes': sorties_all.filter(statut_obr='ENVOYE').count(),
    }

    societes_list = Societe.objects.filter(sorties_stock__in=sorties_all).distinct().order_by('nom')
    paginator = Paginator(societes_list, 10)
    page_obj = paginator.get_page(page_num)

    grouped_data = []
    for s in page_obj:
        grouped_data.append({
            'societe': s,
            'sorties': sorties_all.filter(societe=s).order_by('-date_creation')
        })

    return render(request, 'superadmin/stock_sorties.html', {
        'grouped_data': grouped_data,
        'page_obj': page_obj,
        'stats': stats,
        'q': q,
        'statut': statut,
        'type_mvt': type_mvt,
        'societe_id': societe_id,
        'societes': Societe.objects.all().order_by('nom'),
        'types': SortieStock.TYPE_SORTIE_CHOICES,
        'statuts': SortieStock.STATUT_OBR_CHOICES,
        'mode_actif': mode_actif,
        'mode_actif_label': societe.mode_actif_label if societe else '',
    })


# ═══════════════════════════════════════════════════════════════
#  IMPORT FACTURES EXCEL
# ═══════════════════════════════════════════════════════════════

@superadmin_required
def import_factures(request):
    from decimal import Decimal
    from datetime import datetime
    from openpyxl import load_workbook
    from clients.models import Client
    from produits.models import Produit
    from services.models import Service
    from taux.models import TauxTVA
    from facturer.models import Facture, LigneFacture

    resultats = None

    if request.method == 'POST':
        form = ImportFacturesExcelForm(request.POST, request.FILES)
        if form.is_valid():
            societe = form.cleaned_data['societe']
            fichier = form.cleaned_data['fichier']

            try:
                wb = load_workbook(fichier, read_only=True)
                ws = wb.active
                rows = list(ws.iter_rows(min_row=2, values_only=True))
                headers = [cell.value for cell in next(ws.iter_rows(min_row=1, max_row=1))]

                col_map = {str(h).strip().lower(): i for i, h in enumerate(headers) if h}

                required = ['type', 'date', 'client', 'designation', 'quantite', 'prix_unitaire', 'tva']
                missing = [c for c in required if c not in col_map]
                if missing:
                    form.add_error('fichier', f"Colonnes manquantes : {', '.join(missing)}")
                else:
                    resultats = _traiter_import(societe, rows, col_map, request)
                    wb.close()

            except Exception as e:
                form.add_error('fichier', f"Erreur de lecture : {e}")
    else:
        form = ImportFacturesExcelForm()

    return render(request, 'superadmin/import_factures.html', {
        'form': form,
        'resultats': resultats,
    })


def _traiter_import(societe, rows, col_map, request):
    from decimal import Decimal
    from datetime import datetime, date
    from collections import defaultdict
    from django.db import transaction
    from clients.models import Client, TypeClient
    from produits.models import Produit
    from services.models import Service
    from taux.models import TauxTVA
    from facturer.models import Facture, LigneFacture

    mode_actif = societe.mode_actif

    def g(key):
        return col_map.get(key)

    type_client_defaut = TypeClient.objects.filter(societe=societe, est_defaut=True).first()
    if not type_client_defaut:
        type_client_defaut = TypeClient.objects.filter(societe=societe).first()

    groupes = defaultdict(list)
    for r_idx, row in enumerate(rows, start=2):
        if not row or all(v is None for v in row):
            continue
        raw_type = str(row[g('type')] or 'FN').strip().upper()
        if raw_type not in ['FN', 'FA']:
            raw_type = 'FN'
        raw_date = row[g('date')]
        if isinstance(raw_date, datetime):
            parsed_date = raw_date.date()
        elif isinstance(raw_date, date):
            parsed_date = raw_date
        else:
            try:
                parsed_date = datetime.strptime(str(raw_date).strip(), '%d/%m/%Y').date()
            except ValueError:
                parsed_date = date.today()
        raw_client = str(row[g('client')] or '').strip()
        if not raw_client:
            continue
        cle = (raw_type, parsed_date.isoformat(), raw_client)
        groupes[cle].append((r_idx, row))

    total_factures = 0
    total_envoyes = 0
    total_lignes = 0
    erreurs = []

    for cle, lignes in groupes.items():
        raw_type, _, _ = cle
        try:
            with transaction.atomic():
                row0 = lignes[0][1]
                client_nom = str(row0[g('client')] or '').strip()
                client_nif = str(row0[g('nif')] or '').strip() if g('nif') is not None else ''
                client = Client.objects.filter(societe=societe, nom=client_nom).first()
                if not client and client_nif:
                    client = Client.objects.filter(societe=societe, nif=client_nif).first()
                if not client:
                    client = Client.objects.create(
                        societe=societe,
                        nom=client_nom,
                        nif=client_nif or '',
                        type_client=type_client_defaut,
                        assujeti_tva=True,
                    )

                raw_date_row = row0[g('date')]
                if isinstance(raw_date_row, datetime):
                    d = raw_date_row.date()
                elif isinstance(raw_date_row, date):
                    d = raw_date_row
                else:
                    d = date.today()

                devise = 'BIF'
                if g('devise') is not None and row0[g('devise')]:
                    devise = str(row0[g('devise')]).strip().upper()

                mode_raw = 'CAISSE'
                if g('mode_paiement') is not None and row0[g('mode_paiement')]:
                    mp = str(row0[g('mode_paiement')]).strip().upper()
                    if mp in ['CAISSE', 'BANQUE', 'CREDIT', 'AUTRES']:
                        mode_raw = mp

                ref_originale = ''
                if g('ref_facture_originale') is not None and row0[g('ref_facture_originale')]:
                    ref_originale = str(row0[g('ref_facture_originale')]).strip()
                motif = ''
                if g('motif') is not None and row0[g('motif')]:
                    motif = str(row0[g('motif')]).strip()

                prefixe = ''
                if g('prefixe') is not None and row0[g('prefixe')]:
                    prefixe = str(row0[g('prefixe')]).strip().upper()
                obr_reg_number = ''
                obr_reg_date = None
                if g('obr_registered_number') is not None and row0[g('obr_registered_number')]:
                    obr_reg_number = str(row0[g('obr_registered_number')]).strip()
                if g('obr_registered_date') is not None and row0[g('obr_registered_date')]:
                    try:
                        dt_naive = datetime.strptime(str(row0[g('obr_registered_date')]).strip(), '%d/%m/%Y %H:%M')
                    except ValueError:
                        try:
                            dt_naive = datetime.strptime(str(row0[g('obr_registered_date')]).strip(), '%d/%m/%Y')
                        except ValueError:
                            dt_naive = None
                    if dt_naive:
                        try:
                            obr_reg_date = timezone.make_aware(dt_naive)
                        except Exception:
                            obr_reg_date = dt_naive

                facture = Facture(
                    societe=societe,
                    type_facture=raw_type,
                    date_facture=d,
                    client=client,
                    devise=devise,
                    mode_paiement=mode_raw,
                    bon_commande=ref_originale if raw_type == 'FA' and ref_originale else '',
                    motif_avoir=motif if raw_type == 'FA' else '',
                    statut_obr='ENVOYE',
                    obr_registered_number=obr_reg_number or None,
                    obr_registered_date=obr_reg_date,
                    cree_par=request.user if request.user.is_authenticated else None,
                )
                if raw_type == 'FA' and ref_originale:
                    originale = Facture.objects.filter(societe=societe, numero=ref_originale).first()
                    if originale:
                        facture.facture_originale = originale
                facture.save()
                final_numero = f"{prefixe}-{facture.numero}" if prefixe else facture.numero
                if Facture.objects.filter(
                    societe=societe, numero=final_numero, obr_mode_envoye=facture.obr_mode_envoye
                ).exclude(pk=facture.pk).exists():
                    raise ValueError(f"Facture {final_numero} existe déjà (doublon ignoré)")
                if prefixe and final_numero != facture.numero:
                    facture.numero = final_numero
                    facture.save(update_fields=['numero'])

                for _, row_data in lignes:
                    designation = str(row_data[g('designation')] or '').strip()
                    if not designation:
                        continue
                    try:
                        quantite = Decimal(str(row_data[g('quantite')] or '1'))
                    except Exception:
                        quantite = Decimal('1')
                    try:
                        pu = Decimal(str(row_data[g('prix_unitaire')] or '0'))
                    except Exception:
                        pu = Decimal('0')
                    try:
                        tva_val = int(float(str(row_data[g('tva')] or '0')))
                    except Exception:
                        tva_val = 0

                    taux = (TauxTVA.objects.filter(societe=societe, valeur=Decimal(str(tva_val)), obr_mode_envoye=mode_actif).first()
                            or TauxTVA.objects.filter(societe=societe, valeur=Decimal(str(tva_val))).first()
                            or TauxTVA.objects.filter(societe=societe, valeur=Decimal('0'), obr_mode_envoye=mode_actif).first())

                    produit = Produit.objects.filter(societe=societe, designation=designation).first()
                    service = None
                    if not produit:
                        service = Service.objects.filter(societe=societe, designation=designation).first()
                        if not service:
                            service = Service.objects.create(
                                societe=societe, designation=designation, prix_vente=pu, taux_tva=taux,
                            )
                        elif not service.taux_tva:
                            service.taux_tva = taux
                            service.save(update_fields=['taux_tva'])

                    LigneFacture.objects.create(
                        facture=facture,
                        produit=produit,
                        service=service if not produit else None,
                        designation=designation,
                        quantite=quantite,
                        prix_vente_tvac=pu,
                        taux_tva=taux,
                    )
                    total_lignes += 1

                facture.recalculer_totaux()
                total_factures += 1
                total_envoyes += 1

        except Exception as e:
            erreurs.append(f"Ligne {lignes[0][0]} : {e}")

    return {'total_factures': total_factures, 'total_envoyes': total_envoyes, 'total_lignes': total_lignes, 'erreurs': erreurs}


# ═══════════════════════════════════════════════════════════════
#  GESTION FACTURES IMPORTÉES (suppression)
# ═══════════════════════════════════════════════════════════════

@superadmin_required
def liste_factures_importees(request):
    from facturer.models import Facture, LigneFacture
    prefixe = request.GET.get('prefixe', '').strip().upper() or None
    societe_id = request.GET.get('societe', '').strip()

    societe = request.societe or Societe.objects.first()
    mode_actif = societe.mode_actif if societe else None

    qs = Facture.objects.filter(numero__startswith='IMP-', obr_mode_envoye=mode_actif).select_related('societe', 'client')
    if prefixe:
        qs = qs.filter(numero__startswith=f'{prefixe}-')
    if societe_id and societe_id.isdigit():
        qs = qs.filter(societe_id=int(societe_id))

    societes = Societe.objects.all().order_by('nom')
    paginator = Paginator(qs.order_by('-date_creation'), 10)
    page = paginator.get_page(request.GET.get('page', 1))

    return render(request, 'superadmin/liste_importees.html', {
        'factures': page,
        'societes': societes,
        'prefixe_courant': prefixe or '',
        'societe_id_courant': societe_id,
        'mode_actif': mode_actif,
        'mode_actif_label': societe.mode_actif_label if societe else '',
    })


@superadmin_required
@require_POST
def supprimer_facture_importee(request, pk):
    from facturer.models import Facture
    facture = get_object_or_404(Facture, pk=pk, numero__startswith='IMP-')
    facture.delete()
    messages.success(request, f"Facture {facture.numero} supprimée.")
    return redirect('superadmin:liste_factures_importees')


@superadmin_required
@require_POST
def vider_factures_importees(request):
    from facturer.models import Facture
    societe_id = request.POST.get('societe', '').strip()
    qs = Facture.objects.filter(numero__startswith='IMP-')
    if societe_id and societe_id.isdigit():
        qs = qs.filter(societe_id=int(societe_id))
    count = qs.count()
    qs.delete()
    messages.success(request, f"{count} facture(s) importée(s) supprimée(s).")
    return redirect('superadmin:liste_factures_importees')

# =====================================================================
#  PACKAGES (forfaits avec options)
# =====================================================================

@superadmin_required
def packages_liste(request):
    societe = request.societe or Societe.objects.first()
    if societe:
        packages = Package.objects.filter(societe=societe).select_related('societe').prefetch_related('options').order_by('position', 'nom')
    else:
        packages = Package.objects.all().prefetch_related('options').order_by('position', 'nom')

    paginator = Paginator(packages, 10)
    page_num = request.GET.get('page', 1)
    packages_page = paginator.get_page(page_num)

    return render(request, 'superadmin/packages_liste.html', {
        'packages': packages_page,
        'page_title': 'Gestion des Packages',
    })


@superadmin_required
def package_form(request, pk=None):
    societe = request.societe or Societe.objects.first()
    package = get_object_or_404(Package, pk=pk) if pk else None

    produits = Produit.objects.none()
    if societe:
        produits = Produit.objects.filter(
            societe=societe,
            obr_mode_envoye=societe.mode_actif,
        ).order_by('designation')

    options_data = []
    if package:
        # Options normales d'abord (par id), options d'upgrade à la fin.
        for opt in package.options.all().order_by('est_upgrade', 'id').prefetch_related('lignes__produit'):
            options_data.append({
                'id': opt.pk,
                'libelle': opt.libelle,
                'prix_ht': float(opt.prix_ht or 0),
                'actif': opt.actif,
                'est_upgrade': opt.est_upgrade,
                'package_reference_id': opt.package_reference_id,
                'lignes': [
                    {
                        'id': lig.pk,
                        'produit_id': lig.produit_id,
                        'code': lig.produit.code if lig.produit_id else None,
                        'quantite': float(lig.quantite or 1),
                    }
                    for lig in opt.lignes.all()
                ],
            })

    packages_ref = Package.objects.filter(societe=societe).order_by('position', 'nom') if societe else Package.objects.none()
    packages_ref_json = []
    for p in packages_ref:
        principale = option_principale(p)
        packages_ref_json.append({
            'id': p.pk,
            'nom': p.nom,
            'position': p.position,
            'prix': float(prix_ht_principal(p) or 0),
            'lignes': [
                {
                    'produit_id': lig.produit_id,
                    'code': lig.produit.code if lig.produit_id else None,
                    'designation': lig.produit.designation,
                    'quantite': float(lig.quantite or 1),
                }
                for lig in principale.lignes.select_related('produit').all()
            ] if principale else [],
            # Toutes les compositions (options normales actives) du package :
            # l'utilisateur choisit la composition à comparer pour la différence.
            'options': [
                {
                    'id': opt.pk,
                    'libelle': opt.libelle,
                    'prix': float(opt.prix_ht or 0),
                    'lignes': [
                        {
                            'produit_id': lig.produit_id,
                            'code': lig.produit.code if lig.produit_id else None,
                            'designation': lig.produit.designation,
                            'quantite': float(lig.quantite or 1),
                        }
                        for lig in opt.lignes.select_related('produit').all()
                    ],
                }
                for opt in p.options.filter(actif=True, est_upgrade=False)
                    .order_by('id').prefetch_related('lignes__produit')
            ],
        })

    return render(request, 'superadmin/package_form.html', {
        'package': package,
        'produits': produits,
        'packages_ref_json': json.dumps(packages_ref_json),
        'options_json': json.dumps(options_data),
        'page_title': 'Créer un package' if not package else f'Modifier {package.nom}',
    })


class PackageSaveError(Exception):
    """Erreur de validation levée pendant l'enregistrement d'un package.
    Levée À L'INTÉRIEUR du bloc transaction.atomic() pour que le rollback
    soit réellement déclenché (un `return` n'annule pas la transaction)."""
    def __init__(self, message, status=400):
        self.message = message
        self.status = status
        super().__init__(message)


@superadmin_required
@require_POST
def package_save(request, pk=None):
    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, TypeError):
        return JsonResponse({'ok': False, 'error': 'JSON invalide'}, status=400)

    societe = request.societe or Societe.objects.first()
    nom = (data.get('nom') or '').strip()
    if not nom:
        return JsonResponse({'ok': False, 'error': 'Le nom du package est obligatoire'}, status=400)

    description = (data.get('description') or '').strip()
    actif = bool(data.get('actif'))

    try:
        with transaction.atomic():
            if pk:
                package = get_object_or_404(Package, pk=pk, societe=societe)
                package.nom = nom
                package.description = description
                package.actif = actif
                package.save()
            else:
                derniere_position = Package.objects.filter(societe=societe).aggregate(max=Max('position'))['max'] or 0
                package = Package.objects.create(societe=societe, nom=nom, description=description, actif=actif, position=derniere_position + 1)

            seen_option_ids = []
            for opt_data in data.get('options') or []:
                libelle = (opt_data.get('libelle') or '').strip()
                if not libelle:
                    continue
                if opt_data.get('prix_ht') is None or str(opt_data.get('prix_ht')).strip() == '':
                    raise PackageSaveError(f"L'option « {libelle} » doit avoir un prix HT.")
                try:
                    prix_ht = Decimal(str(opt_data.get('prix_ht')))
                except Exception:
                    raise PackageSaveError(f"Prix HT invalide pour « {libelle} »")
                if prix_ht <= 0:
                    raise PackageSaveError(f"Le prix HT de « {libelle} » doit être supérieur à 0")
                # Troncature stricte à 3 décimales (jamais d'arrondi), comme pour les factures.
                prix_ht = prix_ht.quantize(Decimal('0.001'), rounding=ROUND_DOWN)

                opt_actif = bool(opt_data.get('actif'))
                opt_id = opt_data.get('id')
                est_upgrade = bool(opt_data.get('est_upgrade'))
                package_reference_id = opt_data.get('package_reference_id')

                if est_upgrade:
                    # Option particulière de mise à niveau : le prix HT est
                    # recalculé automatiquement (différence cible − référence).
                    if not package_reference_id:
                        raise PackageSaveError(
                            f"L'option d'upgrade « {libelle} » doit avoir un package inférieur de référence."
                        )
                    if pk and int(package_reference_id) == int(pk):
                        raise PackageSaveError(
                            f"L'option d'upgrade « {libelle} » ne peut pas référencer le package lui-même."
                        )
                    if not Package.objects.filter(pk=package_reference_id, societe=societe).exists():
                        raise PackageSaveError('Package inférieur de référence introuvable')

                if opt_id:
                    option = PackageOption.objects.filter(pk=opt_id, package=package).first()
                    if not option:
                        continue
                    option.libelle = libelle
                    option.actif = opt_actif
                    option.est_upgrade = est_upgrade
                    option.package_reference_id = package_reference_id or None
                    option.prix_ht = prix_ht
                    option.save()
                else:
                    option = PackageOption.objects.create(
                        package=package, libelle=libelle,
                        prix_ht=prix_ht, actif=opt_actif,
                        est_upgrade=est_upgrade,
                        package_reference_id=package_reference_id or None,
                    )
                seen_option_ids.append(option.pk)

                seen_line_ids = []
                for line_data in opt_data.get('lignes') or []:
                    produit_id = line_data.get('produit_id')
                    if not produit_id:
                        continue
                    if line_data.get('quantite') is None or str(line_data.get('quantite')).strip() == '':
                        raise PackageSaveError(f"Quantité manquante pour une ligne de « {libelle} »")
                    try:
                        qte = Decimal(str(line_data.get('quantite')))
                    except Exception:
                        raise PackageSaveError('Quantité invalide')
                    if qte <= 0:
                        raise PackageSaveError('Quantité doit être > 0')
                    # Troncature stricte à 3 décimales (jamais d'arrondi), comme pour les factures.
                    qte = qte.quantize(Decimal('0.001'), rounding=ROUND_DOWN)

                    line_id = line_data.get('id')
                    if line_id:
                        line = PackageOptionLigne.objects.filter(pk=line_id, option=option).first()
                        if not line:
                            continue
                        line.produit_id = produit_id
                        line.quantite = qte
                        line.save()
                    else:
                        line = PackageOptionLigne.objects.create(option=option, produit_id=produit_id, quantite=qte)
                    seen_line_ids.append(line.pk)

                option.lignes.exclude(pk__in=seen_line_ids).delete()

            package.options.exclude(pk__in=seen_option_ids).delete()
    except PackageSaveError as e:
        return JsonResponse({'ok': False, 'error': e.message}, status=e.status)
    except Package.DoesNotExist:
        return JsonResponse({'ok': False, 'error': 'Package introuvable'}, status=404)
    except Exception:
        return JsonResponse({'ok': False, 'error': 'Erreur serveur'}, status=500)

    return JsonResponse({'ok': True, 'package_id': package.pk, 'message': 'Package enregistré avec succès'})


@superadmin_required
@require_POST
def package_supprimer(request, pk):
    societe = request.societe or Societe.objects.first()
    package = get_object_or_404(Package, pk=pk, societe=societe)
    nom = package.nom
    package.delete()
    messages.success(request, f"Package « {nom} » supprimé.")
    return redirect('superadmin:packages_liste')


# ═══════════════════════════════════════════════════════════════
#  EXPORT DES DONNÉES (EXCEL)
# ═══════════════════════════════════════════════════════════════

@superadmin_required
def export_donnees(request):
    """Page centrale : liste toutes les données exportables en Excel."""
    societe = request.societe or Societe.objects.first()
    mode = request.GET.get('mode') or (societe.mode_actif if societe else 'HORS_LIGNE')

    cartes = {cle: {'cle': cle, 'titre': titre, 'icone': icone, 'description': desc}
              for cle, titre, icone, desc in EXPORT_CARTES}
    groupes = []
    for g in EXPORT_GROUPES:
        groupes.append({
            'titre': g['titre'],
            'icone': g['icone'],
            'cartes': [cartes[cle] for cle in g['cles']],
        })

    return render(request, 'superadmin/export_donnees.html', {
        'societe': societe,
        'mode': mode,
        'modes': MODES_OBR,
        'groupes': groupes,
        'nb_exports': len(EXPORT_ENTITES),
    })


@superadmin_required
def export_excel(request, entite):
    """Génère le fichier Excel d'une entité puis redirige vers son téléchargement."""
    societe = request.societe or Societe.objects.first()
    if not societe:
        messages.error(request, "Aucune société trouvée.")
        return redirect('superadmin:export_donnees')

    mode = request.GET.get('mode') or societe.mode_actif
    builder = EXPORT_ENTITES.get(entite)
    if not builder:
        messages.error(request, "Export inconnu.")
        return redirect('superadmin:export_donnees')

    try:
        titre, colonnes, lignes = builder(societe, mode)
    except Exception as e:
        messages.error(request, f"Erreur pendant la génération de l'export : {e}")
        return redirect('superadmin:export_donnees')

    type_rapport = f"export_{entite}_{mode.lower()}"
    chemin = generer_excel(titre, colonnes, lignes, type_rapport)
    messages.success(request, f"Export « {titre} » généré avec succès.")
    return redirect(f"/media/{chemin}")
