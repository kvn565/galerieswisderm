# facturer/views.py — VERSION CORRIGÉE & ALIGNÉE OBR (mars 2025)

import json
import traceback
from decimal import Decimal, ROUND_DOWN
import qrcode
import base64
from io import BytesIO
import logging
import os

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from django.db.models import Q, Sum
from django.db import transaction
from django.http import JsonResponse, HttpResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST, require_http_methods
from django.utils import timezone
from django.template.loader import render_to_string
from django.conf import settings
from django.utils.http import urlencode

from rapports.utils import generer_excel, generer_excel_multi

GTK_BIN_PATH = r"C:\Program Files\GTK3-Runtime Win64\bin"   # ← CHANGEZ CE CHEMIN selon votre installation

if os.path.exists(GTK_BIN_PATH):
    os.add_dll_directory(GTK_BIN_PATH)
else:
    print(f"ATTENTION : Chemin GTK non trouvé : {GTK_BIN_PATH}")

# WeasyPrint pour génération PDF
from weasyprint import HTML

from .models import Facture, LigneFacture, FacturePendingOBR
from .forms import FactureHeaderForm
from .obr_service import envoyer_facture_obr, annuler_facture_obr
from produits.models import Produit
from services.models import Service
from packages.models import Package, PackageOption, maj_package_client
from stock.models import SortieStock, EntreeStock

logger = logging.getLogger(__name__)
# ──────────────────────────────────────────────
#  HELPERS
# ──────────────────────────────────────────────

def _check_droit(request):
    if request.user.is_superuser:
        return None, "Superadmin n'a pas de société directe."

    societe = getattr(request.user, 'societe', None)
    if not societe:
        return None, "Aucune société associée à votre compte."

    has_right = (
        request.user.droit_facture_pnb or
        request.user.droit_facture_fdnb or
        request.user.droit_facture_particulier or
        request.user.type_poste == 'DIRECTEUR'
    )
    if not has_right:
        return None, "Vous n'avez pas les droits pour accéder à la facturation."

    return societe, None


def _get_societe_info(societe):
    return {
        'nom': societe.nom,
        'nif': societe.nif,
        'registre_commerce': getattr(societe, 'registre', ''),
        'telephone': getattr(societe, 'telephone', ''),
        'adresse_complete': getattr(societe, 'adresse_complete', ''),
        'commune': getattr(societe, 'commune', ''),
        'quartier': getattr(societe, 'quartier', ''),
        'avenue': getattr(societe, 'avenue', ''),
        'numero_rue': getattr(societe, 'numero', ''),
        'assujeti_tva': getattr(societe, 'assujeti_tva', False),
        'centre_fiscal': getattr(societe, 'centre_fiscale', ''),
    }



# ──────────────────────────────────────────────
#  LISTE FACTURES — pagination 10 par page (plus pratique)
# ──────────────────────────────────────────────

@login_required
def facture_liste(request):
    societe, err = _check_droit(request)
    if err:
        messages.error(request, err)
        return redirect('accueil')

    qs = Facture.objects.filter(societe=societe).select_related('client').order_by('-date_facture', '-id')

    # Nettoyage : toute facture EN_ATTENTE visible dans la liste est abandonnée → suppression
    Facture.objects.filter(
        societe=societe,
        statut_obr='EN_ATTENTE',
    ).delete()
    if request.session.get('facture_en_cours'):
        del request.session['facture_en_cours']
        request.session.modified = True

    q      = request.GET.get('q', '').strip()
    statut = request.GET.get('statut', '')
    type_f = request.GET.get('type', '')
    mode   = request.GET.get('mode')

    # Par défaut : filtrer selon le mode API actif
    if mode is None:
        mode = societe.mode_actif
    else:
        mode = mode.strip()

    if q:
        qs = qs.filter(
            Q(numero__icontains=q) |
            Q(client__nom__icontains=q) |
            Q(bon_commande__icontains=q)
        )
    if statut:
        qs = qs.filter(statut_obr=statut)
    if type_f:
        qs = qs.filter(type_facture=type_f)
    if mode:
        qs = qs.filter(obr_mode_envoye=mode)

    base = Facture.objects.filter(societe=societe)
    if mode:
        base_filtered = base.filter(obr_mode_envoye=mode)
    else:
        base_filtered = base
    stats = {
        'total':      base_filtered.count(),
        'en_attente': base_filtered.filter(statut_obr='EN_ATTENTE').count(),
        'envoyes':    base_filtered.filter(statut_obr='ENVOYE').count(),
        'echecs':     base_filtered.filter(statut_obr='ECHEC').count(),
        'annulees':   base_filtered.filter(statut_obr='ANNULE').count(),
    }

    paginator = Paginator(qs, 10)  # ← 10 au lieu de 5, plus confortable
    page_number = request.GET.get('page', 1)

    try:
        factures_page = paginator.page(page_number)
    except PageNotAnInteger:
        factures_page = paginator.page(1)
    except EmptyPage:
        factures_page = paginator.page(paginator.num_pages)

    return render(request, 'facturer/liste.html', {
        'factures':    factures_page,
        'page_obj':    factures_page,
        'stats':       stats,
        'header_form': FactureHeaderForm(societe=societe),
        'q':           q,
        'statut':      statut,
        'type_f':      type_f,
        'types':       Facture.TYPE_CHOICES,
        'statuts':     Facture.STATUT_OBR_CHOICES,
        'mode':        mode,
        'mode_actif':  societe.mode_actif,
        'produits_qs': Produit.objects.filter(societe=societe, obr_mode_envoye=societe.mode_actif).order_by('designation'),
        'services_qs': Service.objects.filter(societe=societe, obr_mode_envoye=societe.mode_actif).order_by('designation'),
    })


# ──────────────────────────────────────────────
#  DÉTAIL FACTURE
# ──────────────────────────────────────────────

@login_required
def facture_detail(request, pk):
    societe, err = _check_droit(request)
    if err:
        messages.error(request, err)
        return redirect('accueil')

    # Nettoyage : supprimer les autres factures EN_ATTENTE (une seule à la fois possible)
    Facture.objects.filter(
        societe=societe,
        statut_obr='EN_ATTENTE',
    ).exclude(pk=pk).delete()

    # Correction importante : on cherche la facture sans forcer la société au début
    facture = get_object_or_404(
        Facture.objects.select_related('client', 'facture_originale'),
        pk=pk
    )

    # Sécurité : vérifier que l'utilisateur a accès à cette facture
    if facture.societe != societe and not request.user.is_superuser:
        messages.error(request, "Vous n'avez pas accès à cette facture.")
        return redirect('facturer:liste')

    # Si la facture est EN_ATTENTE, on active le blocage global
    if facture.statut_obr == 'EN_ATTENTE':
        request.session['facture_en_cours'] = facture.pk
        request.session.modified = True

    lignes = facture.lignes.select_related('produit', 'service').all()

    # Produits pour facture d'avoir
    mode_actif = societe.mode_actif
    if facture.type_facture == 'FA' and facture.facture_originale:
        produits = Produit.objects.filter(
            id__in=facture.facture_originale.lignes.values_list('produit_id', flat=True),
            obr_mode_envoye=mode_actif
        ).order_by('designation')
    else:
        produits = Produit.objects.filter(societe=societe, obr_mode_envoye=mode_actif).order_by('designation')

    return render(request, 'facturer/detail.html', {
        'facture': facture,
        'lignes': lignes,
        'produits': produits,
        'services': Service.objects.filter(societe=societe, obr_mode_envoye=mode_actif).order_by('designation'),
        'packages': Package.objects.filter(societe=societe, actif=True).order_by('position', 'nom'),
    })
# ──────────────────────────────────────────────
#  SUPPRIMER FACTURE (seulement si EN_ATTENTE ou ECHEC)
# ──────────────────────────────────────────────

@login_required
@require_POST
def facture_supprimer(request, pk):
    societe, err = _check_droit(request)
    if err:
        messages.error(request, err)
        return redirect('accueil')

    mode_actif = societe.mode_actif
    facture = get_object_or_404(Facture, pk=pk, societe=societe, obr_mode_envoye=mode_actif)

    if facture.statut_obr not in ('EN_ATTENTE', 'ECHEC'):
        messages.error(request, "Impossible de supprimer une facture déjà envoyée ou annulée à l'OBR.")
        return redirect('facturer:detail', pk=pk)

    num = facture.display_numero

    with transaction.atomic():
        facture.lignes.all().delete()
        facture.delete()

    messages.success(request, f"Facture {num} supprimée avec succès.")
    return redirect('facturer:liste')


# ──────────────────────────────────────────────
#  ANNULER FACTURE (conforme OBR + gestion stock)
# ──────────────────────────────────────────────

@login_required
@require_POST
def facture_annuler(request, pk):
    societe, err = _check_droit(request)
    if err:
        return JsonResponse({'ok': False, 'error': err}, status=403)

    mode_actif = societe.mode_actif
    try:
        facture = Facture.objects.get(pk=pk, societe=societe, obr_mode_envoye=mode_actif)
    except Facture.DoesNotExist:
        return JsonResponse({'ok': False, 'error': "Facture introuvable."}, status=404)

    statut = (facture.statut_obr or '').strip().upper()

    if statut == 'ANNULE':
        return JsonResponse({'ok': False, 'error': "Facture déjà annulée."}, status=400)

    motif = request.POST.get('motif', '').strip()

    try:
        if statut == 'ENVOYE':
            if not motif:
                return JsonResponse({'ok': False, 'error': "Le motif d'annulation est obligatoire."}, status=400)

            result = annuler_facture_obr(facture, motif=motif)
            facture.refresh_from_db()

            if request.session.get('facture_en_cours') == pk:
                del request.session['facture_en_cours']
                request.session.modified = True

            obr_msg = facture.message_obr or ""
            return JsonResponse({
                'ok': True,
                'message': f"Facture {facture.display_numero} annulée avec succès.",
                'obr_message': obr_msg
            })

        elif statut in ('EN_ATTENTE', 'ECHEC'):
            if request.session.get('facture_en_cours') == pk:
                del request.session['facture_en_cours']
                request.session.modified = True

            num = facture.display_numero
            facture.delete()

            return JsonResponse({'ok': True, 'message': f"Facture {num} supprimée définitivement."})

        else:
            return JsonResponse({'ok': False, 'error': f"Statut non gérable : {statut}"}, status=400)

    except Exception as e:
        logger.exception(f"Erreur annulation facture {pk}")
        return JsonResponse({'ok': False, 'error': str(e) or "Erreur interne lors de l'annulation."}, status=500)


@login_required
@require_POST
def facture_renvoyer_annulation(request, pk):
    """Réessaie l'annulation OBR pour une facture marquée ANNULE localement mais pas chez OBR"""
    societe, err = _check_droit(request)
    if err:
        return JsonResponse({'ok': False, 'error': err}, status=403)

    mode_actif = societe.mode_actif
    try:
        facture = Facture.objects.get(pk=pk, societe=societe, obr_mode_envoye=mode_actif)
    except Facture.DoesNotExist:
        return JsonResponse({'ok': False, 'error': "Facture introuvable."}, status=404)

    statut = (facture.statut_obr or '').strip().upper()
    if statut != 'ANNULE':
        return JsonResponse({'ok': False, 'error': "Seules les factures annulées localement peuvent être resynchronisées."}, status=400)

    if not facture.invoice_identifier:
        return JsonResponse({'ok': False, 'error': "Identifiant OBR manquant."}, status=400)

    motif = request.POST.get('motif', '').strip()
    if not motif:
        return JsonResponse({'ok': False, 'error': "Le motif d'annulation est obligatoire."}, status=400)

    from django.core.cache import cache
    import requests

    try:
        from .obr_service import get_obr_base_url, get_obr_headers, ENDPOINT_CANCEL_INVOICE, CACHE_TOKEN_KEY_TEMPLATE
        from django.conf import settings

        payload = {
            "invoice_identifier": facture.invoice_identifier,
            "cn_motif": motif
        }
        url = f"{get_obr_base_url(societe)}{ENDPOINT_CANCEL_INVOICE}"

        for attempt in range(1, 3):
            headers = get_obr_headers(societe)
            resp = requests.post(url, json=payload, headers=headers, timeout=45, verify=not settings.DEBUG)

            if resp.status_code in (401, 403):
                cache.delete(CACHE_TOKEN_KEY_TEMPLATE.format(societe_pk=societe.pk))
                if attempt == 2:
                    return JsonResponse({'ok': False, 'error': "Token OBR invalide après rafraîchissement."}, status=400)
                continue
            break

        data = resp.json() if resp.headers.get('content-type', '').startswith('application/json') else {}
        msg_obr = data.get("msg", "") or resp.text[:500]

        # Déjà annulée chez OBR → mise à jour locale
        if resp.status_code == 400 and "déjà annulée" in msg_obr.lower():
            facture.message_obr = "✓ OBR : " + msg_obr
            facture.save(update_fields=['message_obr'])
            return JsonResponse({
                'ok': True,
                'message': "Facture déjà annulée chez OBR. Statut local mis à jour.",
                'obr_message': "✓ OBR : " + msg_obr
            })

        if resp.status_code != 200 or not data.get("success"):
            return JsonResponse({'ok': False, 'error': msg_obr or f"Erreur HTTP {resp.status_code}"}, status=400)

        facture.message_obr = "✓ OBR : " + msg_obr
        facture.save(update_fields=['message_obr'])

        return JsonResponse({
            'ok': True,
            'message': "Annulation synchronisée avec succès.",
            'obr_message': msg_obr
        })

    except requests.RequestException as e:
        return JsonResponse({'ok': False, 'error': f"Erreur réseau: {str(e)}"}, status=500)
    except Exception as e:
        logger.exception(f"Erreur renvoi annulation facture {pk}")
        return JsonResponse({'ok': False, 'error': str(e)}, status=500)


# ──────────────────────────────────────────────
#  AJAX — ENVOYER À OBR (corrigé + logs améliorés)
# ──────────────────────────────────────────────

@login_required
@require_POST
def ajax_creer_facture(request):
    societe, err = _check_droit(request)
    if err:
        return JsonResponse({'ok': False, 'error': err}, status=403)

    # Supprimer automatiquement toute ancienne facture en attente avant d'en créer une nouvelle
    mode_actif = societe.mode_actif
    anciennes = Facture.objects.filter(societe=societe, statut_obr='EN_ATTENTE', obr_mode_envoye=mode_actif)
    if anciennes.exists():
        for f in anciennes:
            f.delete()
        logger.info(f"Création nouvelle facture : {anciennes.count()} ancienne(s) facture(s) en attente supprimée(s)")

    form = FactureHeaderForm(societe=societe, data=request.POST)

    if not form.is_valid():
        return JsonResponse({'ok': False, 'errors': form.errors.get_json_data()}, status=400)

    try:
        with transaction.atomic():
            facture = form.save(commit=False)
            facture.societe = societe
            facture.statut_obr = 'EN_ATTENTE'
            facture.cree_par = request.user
            facture.save()

            # Activation du blocage global
            request.session['facture_en_cours'] = facture.pk
            request.session.modified = True

        return JsonResponse({
            'ok': True,
            'facture_id': facture.pk,
            'message': 'Facture créée en attente'
        })

    except Exception as e:
        logger.exception("Erreur création facture")
        return JsonResponse({'ok': False, 'error': str(e)}, status=500)


# ──────────────────────────────────────────────
#  ENVOI À L'OBR
# ──────────────────────────────────────────────

@login_required
@require_POST
def ajax_envoyer_obr(request, pk):
    societe, err = _check_droit(request)
    if err:
        return JsonResponse({'ok': False, 'error': err}, status=403)

    mode_actif = societe.mode_actif
    facture = get_object_or_404(Facture, pk=pk, societe=societe, obr_mode_envoye=mode_actif)

    if facture.statut_obr != 'EN_ATTENTE':
        return JsonResponse({'ok': False, 'error': f"Statut actuel : {facture.get_statut_obr_display()}"}, status=400)

    if facture.lignes.count() == 0:
        return JsonResponse({'ok': False, 'error': 'Facture vide'}, status=400)

    try:
        result = envoyer_facture_obr(facture)

        if result.get('success'):
            # Nettoyage du blocage après envoi réussi
            if request.session.get('facture_en_cours') == pk:
                del request.session['facture_en_cours']
                request.session.modified = True

            return JsonResponse({
                'ok': True,
                'message': result.get('message', 'Facture envoyée avec succès à l\'OBR'),
                'registered_number': facture.obr_registered_number or '',
                'registered_date': facture.obr_registered_date.isoformat() if facture.obr_registered_date else '',
                'signature': (facture.electronic_signature or '')[:50] + '...' if facture.electronic_signature and len(facture.electronic_signature) > 50 else (facture.electronic_signature or ''),
                'date_envoi': facture.date_envoi_obr.isoformat() if facture.date_envoi_obr else '',
                'simulated': result.get('simulated', False),
            })
        else:
            return JsonResponse({'ok': False, 'error': result.get('message', 'Échec de l\'envoi')}, status=400)

    except Exception as e:
        logger.exception(f"Exception envoi OBR facture {pk}")
        return JsonResponse({'ok': False, 'error': 'Erreur interne serveur'}, status=500)

# ──────────────────────────────────────────────
#  AJAX — RÉCUPÉRER LES FACTURES FN D'UN CLIENT (pour création FA)
# ──────────────────────────────────────────────

@login_required
@require_http_methods(["GET"])
def ajax_get_factures_client(request, client_id):
    """Retourne uniquement les factures normales (FN) d'un client pour créer une facture d'avoir"""
    societe, err = _check_droit(request)
    if err:
        return JsonResponse({'ok': False, 'error': err}, status=403)

    if not client_id:
        return JsonResponse({'ok': True, 'factures': []})

    mode_actif = societe.mode_actif
    factures = Facture.objects.filter(
        societe=societe,
        client_id=client_id,
        type_facture='FN',
        obr_mode_envoye=mode_actif
    ).select_related('client').order_by('-date_facture', '-numero')

    data = [
        {
            'id': f.pk,
            'text': f"{f.display_numero} — {f.date_facture.strftime('%d/%m/%Y')} — {float(f.total_ttc or 0)} {f.devise}"
        }
        for f in factures
    ]

    return JsonResponse({'ok': True, 'factures': data})

# ──────────────────────────────────────────────
#  AJAX — RÉCUPÉRER PRODUITS D'UNE FACTURE ORIGINALE (pour FA)
# ──────────────────────────────────────────────

@login_required
@require_http_methods(["GET"])
def ajax_get_produits_facture_originale(request, facture_id):
    """Retourne les produits présents dans une facture normale (FN) pour créer un avoir"""
    societe, err = _check_droit(request)
    if err:
        return JsonResponse({'ok': False, 'error': err}, status=403)

    mode_actif = societe.mode_actif
    facture_originale = get_object_or_404(Facture, pk=facture_id, societe=societe, type_facture='FN', obr_mode_envoye=mode_actif)

    lignes = facture_originale.lignes.filter(produit__isnull=False).select_related('produit')

    fa_ids_ignore = request.GET.get('exclude_fa_id')
    avoirs = Facture.objects.filter(facture_originale=facture_originale, type_facture='FA', obr_mode_envoye=mode_actif)
    if fa_ids_ignore:
        avoirs = avoirs.exclude(pk=int(fa_ids_ignore))

    avoir_lignes = LigneFacture.objects.filter(
        facture__in=avoirs,
        produit__isnull=False
    ).values('produit_id').annotate(total_retourne=Sum('quantite'))
    retourne_par_produit = {r['produit_id']: float(r['total_retourne'] or 0) for r in avoir_lignes}

    data = []
    for ligne in lignes:
        deja_retourne = retourne_par_produit.get(ligne.produit.pk, 0)
        restant = max(0, float(ligne.quantite or 0) - deja_retourne)

        data.append({
            'id': ligne.produit.pk,
            'designation': ligne.produit.designation or '',
            'quantite_vendue': restant,
            'prix_ttc': float(ligne.prix_vente_tvac or 0),
            'taux_tva': float(ligne.taux_tva_valeur or 0),
        })

    return JsonResponse({'ok': True, 'produits': data})
# ──────────────────────────────────────────────
#  AJAX — INFOS PRODUIT / SERVICE
# ──────────────────────────────────────────────

@require_http_methods(["GET"])
@login_required
def ajax_info_produit(request, pk):
    try:
        societe, err = _check_droit(request)
        if err:
            return JsonResponse({'ok': False, 'error': err}, status=403)

        mode_actif = getattr(societe, 'mode_actif', 'HORS_LIGNE')
        produit = get_object_or_404(Produit, pk=pk, societe=societe, obr_mode_envoye=mode_actif)

        taux_tva = int(produit.taux_tva_valeur) if hasattr(produit, 'taux_tva_valeur') else 18

        return JsonResponse({
            'ok': True,
            'designation': produit.designation or '—',
            'prix_ttc': float(produit.prix_vente_tvac or 0),
            'taux_tva': taux_tva,
            'stock': float(produit.stock_projete),
        })
    except Exception as e:
        logger.exception("Erreur info produit")
        return JsonResponse({'ok': False, 'error': f"Erreur : {str(e)[:200]}"}, status=500)


@require_http_methods(["GET"])
@login_required
def ajax_info_service(request, pk):
    try:
        societe, err = _check_droit(request)
        if err:
            return JsonResponse({'ok': False, 'error': err}, status=403)

        mode_actif = getattr(societe, 'mode_actif', 'HORS_LIGNE')
        service = get_object_or_404(Service, pk=pk, societe=societe, obr_mode_envoye=mode_actif)

        taux_tva = int(service.taux_tva.valeur) if service.taux_tva and service.taux_tva.valeur is not None else 18

        return JsonResponse({
            'ok': True,
            'designation': service.designation or '—',
            'prix_ttc': float(service.prix or 0),
            'taux_tva': taux_tva,
            'stock': '—',
        })
    except Exception as e:
        logger.exception("Erreur info service")
        return JsonResponse({'ok': False, 'error': f"Erreur : {str(e)[:200]}"}, status=500)


# ──────────────────────────────────────────────
#  PACKAGE — Info & Ajout options
# ──────────────────────────────────────────────

@login_required
@require_http_methods(["GET"])
def ajax_info_package(request, pk):
    """Retourne les options actives d'un package avec leurs lignes et calculs.

    Les options de mise à niveau (upgrade) ne sont jamais proposées sur une
    facture : sur la facture n'apparaissent que les produits achetés, comme
    pour les autres packages.
    """
    societe, err = _check_droit(request)
    if err:
        return JsonResponse({'ok': False, 'error': err}, status=403)

    package = get_object_or_404(Package, pk=pk, societe=societe)

    options = []
    for opt in package.options.filter(actif=True, est_upgrade=False).prefetch_related('lignes__produit').all():
        catalogue = opt.catalogue_total
        lignes = []
        for lig in opt.lignes.select_related('produit').all():
            produit = lig.produit
            lignes.append({
                'produit_id': produit.pk,
                'designation': produit.designation,
                'quantite': float(lig.quantite),
                'prix_catalogue': float(produit.prix_vente or 0),
                'taux_tva': float(produit.taux_tva_valeur or 0),
            })
        options.append({
            'option_id': opt.pk,
            'libelle': opt.libelle,
            'prix_ht': float(opt.prix_ht or 0),
            'catalogue_total': float(catalogue),
            'reduction': float(opt.reduction),
            'lignes': lignes,
        })

    return JsonResponse({
        'ok': True,
        'package_id': package.pk,
        'nom': package.nom,
        'options': options,
    })


@login_required
@require_POST
def ajax_ajouter_package_options(request):
    """Ajoute les options cochées d'un package comme lignes de la facture."""
    societe, err = _check_droit(request)
    if err:
        return JsonResponse({'ok': False, 'error': err}, status=403)

    try:
        payload = json.loads(request.body)
    except (json.JSONDecodeError, TypeError):
        return JsonResponse({'ok': False, 'error': 'JSON invalide'}, status=400)

    facture_id = payload.get('facture_id')
    option_ids = payload.get('option_ids') or []

    if not facture_id:
        return JsonResponse({'ok': False, 'error': 'facture_id manquant'}, status=400)
    if not option_ids:
        return JsonResponse({'ok': False, 'error': 'Aucune option sélectionnée'}, status=400)

    mode_actif = societe.mode_actif
    facture = get_object_or_404(Facture, pk=facture_id, societe=societe, obr_mode_envoye=mode_actif)

    unique_ids = list(dict.fromkeys(int(x) for x in option_ids))
    options = list(PackageOption.objects.filter(
        pk__in=unique_ids,
        actif=True,
        est_upgrade=False,  # l'upgrade se joue au proforma, pas à la facture
        package__societe=societe,
    ).select_related('package').prefetch_related('lignes__produit', 'lignes__produit__taux_tva'))

    if len(options) != len(unique_ids):
        return JsonResponse({'ok': False, 'error': 'Option(s) invalide(s) ou inactives'}, status=400)

    try:
        created = []
        with transaction.atomic():
            # ── Phase 1 : préparer toutes les lignes et agréger les quantités ──
            lignes_a_creer    = []          # lignes à créer (dicts)
            quantites_requises = {}         # produit.pk → quantité totale

            for opt in options:
                lignes = opt.lignes.select_related('produit', 'produit__taux_tva').all()
                if not lignes:
                    continue
                catalogue = opt.catalogue_total
                if catalogue <= 0:
                    raise ValueError(f"Le catalogue de l'option '{opt.libelle}' est vide ou nul.")

                for lig in lignes:
                    produit = lig.produit
                    qte = (lig.quantite or Decimal('1')).quantize(Decimal('0.001'))
                    val_ligne = qte * (produit.prix_vente or Decimal('0'))

                    # Répartition proportionnelle du prix HT de l'option
                    line_ht = (opt.prix_ht * val_ligne / catalogue).quantize(Decimal('0.001'), rounding=ROUND_DOWN)
                    unit_ht = (line_ht / qte).quantize(Decimal('0.0001'), rounding=ROUND_DOWN)

                    # Calcul du taux effectif (même logique que LigneFacture._get_taux_effectif)
                    if not getattr(societe, 'assujeti_tva', False) or not facture.applique_tva:
                        taux = Decimal('0')
                    else:
                        taux = getattr(produit.taux_tva, 'valeur', None) if produit.taux_tva_id else None
                        taux = taux if taux is not None else Decimal('0')

                    # Prix TVAC = HT unitaire × (1 + taux/100)
                    prix_tvac = (unit_ht * (Decimal('1') + taux / Decimal('100'))).quantize(
                        Decimal('0.001'), rounding=ROUND_DOWN
                    )

                    # Désignation tronquée à 250 caractères
                    designation = f"{opt.libelle} — {produit.designation}"
                    if len(designation) > 250:
                        designation = designation[:247] + "..."

                    lignes_a_creer.append({
                        'produit': produit,
                        'qte': qte,
                        'prix_tvac': prix_tvac,
                        'designation': designation,
                        'taux': taux,
                    })
                    quantites_requises[produit.pk] = quantites_requises.get(produit.pk, Decimal('0')) + qte

            # ── Phase 2 : contrôle de stock (factures FN uniquement) ──
            if facture.type_facture == 'FN':
                produits_verrouilles = {
                    p.pk: p
                    for p in Produit.objects.select_for_update().filter(pk__in=quantites_requises.keys())
                }
                for produit_id, qte_totale in quantites_requises.items():
                    p = produits_verrouilles.get(produit_id)
                    if p is None:
                        continue
                    dispo = p.stock_disponible
                    if qte_totale > dispo:
                        raise ValueError(
                            f"Stock insuffisant pour « {p.designation} » : requis {qte_totale}, "
                            f"disponible {dispo}."
                        )

            # ── Phase 3 : création des lignes + ajustement du stock ──
            for data in lignes_a_creer:
                ligne = LigneFacture.objects.create(
                    facture=facture,
                    produit=data['produit'],
                    designation=data['designation'],
                    quantite=data['qte'],
                    prix_vente_tvac=data['prix_tvac'],
                )
                created.append({
                    'ligne_id': ligne.pk,
                    'designation': ligne.designation,
                    'quantite': float(data['qte']),
                    'prix_ttc': float(data['prix_tvac']),
                    'taux_tva': float(data['taux']),
                })

                # Ajuster le stock (FN : sortie ; FA : retour en entrée)
                if facture.type_facture in ('FN', 'FA'):
                    data['produit'].ajuster_stock(
                        quantite=data['qte'],
                        type_facture=facture.type_facture,
                        facture=facture,
                    )

            facture.recalculer_totaux()
            facture = Facture.objects.get(pk=facture.pk)
    except ValueError as ve:
        return JsonResponse({'ok': False, 'error': str(ve)}, status=400)
    except Exception as e:
        logger.exception("Erreur ajout options package à la facture")
        return JsonResponse({'ok': False, 'error': f'Erreur serveur: {str(e)}'}, status=500)

    # L'achat des options de package met à jour le package actuel du client.
    maj_package_client(facture.client, options)

    return JsonResponse({
        'ok': True,
        'lignes': created,
        'total_ht': float(facture.total_ht or 0),
        'total_tva': float(facture.total_tva or 0),
        'total_ttc': float(facture.total_ttc or 0),
        'message': 'Option(s) ajoutée(s) à la facture',
    })


# ──────────────────────────────────────────────
#  AJAX AJOUTER LIGNE — PAS de modif stock ici
# ──────────────────────────────────────────────


# ──────────────────────────────────────────────
#  AJAX — AJOUTER LIGNE (AVEC GESTION STOCK CONDITIONNELLE)
# ──────────────────────────────────────────────
@login_required
@require_POST
def ajax_ajouter_ligne(request):
    societe, err = _check_droit(request)
    if err:
        return JsonResponse({'ok': False, 'error': err}, status=403)

    try:
        payload = json.loads(request.body)
    except (json.JSONDecodeError, TypeError):
        return JsonResponse({'ok': False, 'error': 'JSON invalide'}, status=400)

    facture_id = payload.get('facture_id')
    if not facture_id:
        return JsonResponse({'ok': False, 'error': 'facture_id manquant'}, status=400)

    mode_actif = societe.mode_actif
    facture = get_object_or_404(Facture, pk=facture_id, societe=societe, obr_mode_envoye=mode_actif)

    try:
        quantite = Decimal(str(payload.get('quantite') or '0')).quantize(Decimal('0.001'))
    except Exception:
        return JsonResponse({'ok': False, 'error': 'Quantité invalide'}, status=400)

    if quantite <= 0:
        return JsonResponse({'ok': False, 'error': 'La quantité doit être supérieure à 0'}, status=400)

    produit_id = payload.get('produit_id')
    service_id = payload.get('service_id')

    if not (produit_id or service_id):
        return JsonResponse({'ok': False, 'error': 'Produit ou service requis'}, status=400)

    try:
        with transaction.atomic():
            produit = None
            service = None
            stock_avant = Decimal('0')
            stock_apres = Decimal('0')

            mode_actif = getattr(societe, 'mode_actif', 'HORS_LIGNE')
            if produit_id:
                produit = get_object_or_404(
                    Produit.objects.select_for_update(),
                    pk=produit_id,
                    societe=societe,
                    obr_mode_envoye=mode_actif
                )

                stock_avant = produit.stock_projete

                if facture.lignes.filter(produit_id=produit_id).exists():
                    return JsonResponse({
                        'ok': False,
                        'error': 'Ce produit est déjà présent dans cette facture.'
                    }, status=400)

                if facture.type_facture in ['FN', 'FA']:
                    produit.ajuster_stock(quantite=quantite, type_facture=facture.type_facture, facture=facture)

                designation = produit.designation
                prix_ttc = Decimal(str(produit.prix_vente_tvac or 0))
                taux_tva = Decimal(str(produit.taux_tva_valeur or 18))

            else:
                service = get_object_or_404(Service, pk=service_id, societe=societe, obr_mode_envoye=mode_actif)
                designation = service.designation
                prix_ttc = Decimal(str(service.prix or 0))
                taux_tva = Decimal(str(service.taux_tva.valeur if getattr(service.taux_tva, 'valeur', None) else 18))

            ligne = LigneFacture.objects.create(
                facture=facture,
                designation=designation,
                prix_vente_tvac=prix_ttc,
                quantite=quantite,
                produit=produit,
                service=service,
            )

            facture.recalculer_totaux()
            facture = Facture.objects.get(pk=facture.pk)

            if produit:
                produit.refresh_from_db()
                stock_apres = produit.stock_projete

    except ValueError as ve:
        return JsonResponse({'ok': False, 'error': str(ve)}, status=400)
    except Exception as e:
        logger.exception(f"Erreur ajout ligne facture {facture_id}")
        return JsonResponse({'ok': False, 'error': 'Erreur serveur lors de l\'ajout'}, status=500)

    return JsonResponse({
        'ok': True,
        'ligne_id': ligne.pk,
        'designation': designation,
        'quantite': float(quantite),
        'prix_tvac': float(prix_ttc),
        'taux_tva': int(taux_tva),
        'montant_ht': float(ligne.montant_ht),
        'montant_tva': float(ligne.montant_tva),
        'montant_ttc': float(ligne.montant_ttc),
        'total_ht': float(facture.total_ht or 0),
        'total_tva': float(facture.total_tva or 0),
        'total_ttc': float(facture.total_ttc or 0),
        'stock_avant': float(stock_avant),
        'stock_apres': float(stock_apres),
        'produit_id': produit.pk if produit else None,
    })
# ──────────────────────────────────────────────
#  AJAX SUPPRIMER LIGNE — RESTAURER STOCK SI FN
# ──────────────────────────────────────────────

@login_required
@require_POST
def ajax_supprimer_ligne(request):
    societe, err = _check_droit(request)
    if err:
        return JsonResponse({'ok': False, 'error': err}, status=403)

    try:
        data = json.loads(request.body)
        ligne_id = data.get('ligne_id')
    except Exception:
        ligne_id = request.POST.get('ligne_id')
        if not ligne_id:
            return JsonResponse({'ok': False, 'error': 'ligne_id manquant'}, status=400)

    ligne = get_object_or_404(LigneFacture, pk=ligne_id, facture__societe=societe)
    facture = ligne.facture
    produit = ligne.produit

    try:
        with transaction.atomic():
            if produit:
                if facture.type_facture == 'FN':
                    SortieStock.objects.filter(
                        facture=facture,
                        entree_stock__produit=produit,
                        statut_obr='EN_ATTENTE',
                    ).delete()
                elif facture.type_facture == 'FA':
                    EntreeStock.objects.filter(
                        facture=facture,
                        produit=produit,
                        statut_obr='EN_ATTENTE',
                    ).delete()

            ligne.delete()
            facture.recalculer_totaux()

    except Exception as e:
        logger.exception(f"Erreur suppression ligne {ligne_id}")
        return JsonResponse({'ok': False, 'error': 'Erreur lors de la suppression'}, status=500)

    stock_apres = float(produit.stock_projete) if produit else None

    return JsonResponse({
        'ok': True,
        'total_ht': float(facture.total_ht),
        'total_tva': float(facture.total_tva),
        'total_ttc': float(facture.total_ttc),
        'stock_apres': stock_apres,
        'produit_id': produit.pk if produit else None,
    })


# ──────────────────────────────────────────────
#  HELPERS (ajout recommandé)
# ──────────────────────────────────────────────
def _prepare_facture_context(facture, societe, for_pos=False):
    """Prépare le context commun pour A4 et POS - QR Code maintenant disponible pour les deux"""
    # Mise à jour des identifiants si nécessaire
    updated = False
    if not facture.numero:
        facture.generate_numero()
        updated = True
    if not facture.invoice_identifier:
        try:
            facture.generate_invoice_identifier()
            updated = True
        except Exception as e:
            logger.error(f"Erreur génération invoice_identifier pour facture {facture.pk}: {e}")

    if updated:
        facture.save(update_fields=['numero', 'invoice_identifier'])
        facture.refresh_from_db()

    # Montant en lettres
    montant_lettres = ''
    try:
        from num2words import num2words
        montant_lettres = num2words(
            int(round(facture.total_ttc or 0)), 
            lang='fr'
        ).capitalize() + " francs burundais."
    except Exception:
        montant_lettres = f"{facture.total_ttc or 0} francs burundais."

    # Génération QR Code (pour A4 ET POS maintenant)
    qr_code_url = None
    try:
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr.add_data(facture.invoice_identifier)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")

        buffered = BytesIO()
        img.save(buffered, format="PNG")
        img_str = base64.b64encode(buffered.getvalue()).decode('utf-8')
        qr_code_url = f"data:image/png;base64,{img_str}"
    except Exception as e:
        logger.error(f"Erreur QR Code facture {facture.pk}: {e}")

    return {
        'facture': facture,
        'lignes': facture.lignes.select_related('produit', 'service').all(),
        'societe': societe,
        'montant_lettres': montant_lettres,
        'qr_code_url': qr_code_url,          # Disponible pour POS aussi
        'invoice_identifier': facture.invoice_identifier,
        'now': timezone.now(),
    }


# ──────────────────────────────────────────────
#  PDF A4 — facture.pdf 
# ──────────────────────────────────────────────

@login_required
def facture_generer_pdf(request, pk):
    """Génère et sauvegarde media/factures/facturer.pdf + ouvre dans le navigateur"""
    societe, err = _check_droit(request)
    if err:
        messages.error(request, err)
        return redirect('accueil')

    facture = get_object_or_404(
        Facture.objects.select_related('client', 'societe', 'facture_originale'),
        pk=pk, 
        societe=societe
    )

    context = _prepare_facture_context(facture, societe, for_pos=False)

    html_string = render_to_string('facturer/print_a4.html', context)

    try:
        weasy_html = HTML(string=html_string, base_url=request.build_absolute_uri('/'))

        pdf_dir = os.path.join(settings.MEDIA_ROOT, "factures")
        os.makedirs(pdf_dir, exist_ok=True)
        pdf_path = os.path.join(pdf_dir, "facturer.pdf")

        weasy_html.write_pdf(target=pdf_path)

        with open(pdf_path, "rb") as f:
            pdf_data = f.read()

        response = HttpResponse(pdf_data, content_type='application/pdf')
        response['Content-Disposition'] = 'inline; filename="facturer.pdf"'
        
        logger.info(f"PDF A4 sauvegardé : {pdf_path}")
        return response

    except Exception as e:
        logger.exception(f"Erreur PDF A4 facture {pk}")
        messages.error(request, "Erreur lors de la génération du PDF.")
        return redirect('facturer:detail', pk=pk)


# ──────────────────────────────────────────────
#  PDF POS / TICKET — ticket.pdf 
# ──────────────────────────────────────────────

@login_required
def facture_generer_pos_pdf(request, pk):
    """Génère et sauvegarde media/pos_tickets/ticket.pdf + ouvre dans le navigateur"""
    societe, err = _check_droit(request)
    if err:
        messages.error(request, err)
        return redirect('accueil')

    facture = get_object_or_404(
        Facture.objects.select_related('client', 'societe'),
        pk=pk, 
        societe=societe
    )

    context = _prepare_facture_context(facture, societe, for_pos=True)

    html_string = render_to_string('facturer/print_pos.html', context)

    try:
        weasy_html = HTML(string=html_string, base_url=request.build_absolute_uri('/'))

        pdf_dir = os.path.join(settings.MEDIA_ROOT, "pos_tickets")
        os.makedirs(pdf_dir, exist_ok=True)
        pdf_path = os.path.join(pdf_dir, "ticket.pdf")

        weasy_html.write_pdf(target=pdf_path)

        with open(pdf_path, "rb") as f:
            pdf_data = f.read()

        response = HttpResponse(pdf_data, content_type='application/pdf')
        response['Content-Disposition'] = 'inline; filename="ticket.pdf"'
        
        logger.info(f"PDF Ticket POS sauvegardé : {pdf_path}")
        return response

    except Exception as e:
        logger.exception(f"Erreur PDF POS facture {pk}")
        messages.error(request, "Erreur lors de la génération du ticket POS.")
        return redirect('facturer:detail', pk=pk)


# ──────────────────────────────────────────────
#  Anciennes vues (redirigent vers les nouvelles) - conservées
# ──────────────────────────────────────────────

# ──────────────────────────────────────────────
#  AJAX MODIFIER LIGNE — Quantité/Prix
# ──────────────────────────────────────────────

@login_required
@require_POST
def ajax_modifier_ligne(request):
    societe, err = _check_droit(request)
    if err:
        return JsonResponse({'ok': False, 'error': err}, status=403)

    try:
        payload = json.loads(request.body)
    except (json.JSONDecodeError, TypeError):
        return JsonResponse({'ok': False, 'error': 'JSON invalide'}, status=400)

    ligne_id = payload.get('ligne_id')
    if not ligne_id:
        return JsonResponse({'ok': False, 'error': 'ligne_id manquant'}, status=400)

    ligne = get_object_or_404(LigneFacture, pk=ligne_id, facture__societe=societe)
    facture = ligne.facture
    produit = ligne.produit

    try:
        nouvelle_qte = Decimal(str(payload.get('quantite') or '0')).quantize(Decimal('0.001'))
    except Exception:
        return JsonResponse({'ok': False, 'error': 'Quantité invalide'}, status=400)

    if nouvelle_qte <= 0:
        return JsonResponse({'ok': False, 'error': 'La quantité doit être supérieure à 0'}, status=400)

    nouvelle_qte = nouvelle_qte.quantize(Decimal('0.001'))

    try:
        with transaction.atomic():
            ancienne_qte = ligne.quantite
            diff = nouvelle_qte - ancienne_qte

            if produit and facture.type_facture in ['FN', 'FA']:
                if diff > 0:
                    produit.ajuster_stock(quantite=diff, type_facture=facture.type_facture, facture=facture)
                elif diff < 0:
                    inverse_type = 'FA' if facture.type_facture == 'FN' else 'FN'
                    produit.ajuster_stock(quantite=abs(diff), type_facture=inverse_type, facture=facture)

            ligne.quantite = nouvelle_qte

            prix_tvac = payload.get('prix_tvac')
            if prix_tvac is not None:
                try:
                    ligne.prix_vente_tvac = Decimal(str(prix_tvac))
                except Exception:
                    pass

            ligne.save()
            facture.recalculer_totaux()

    except ValueError as ve:
        return JsonResponse({'ok': False, 'error': str(ve)}, status=400)
    except Exception as e:
        logger.exception(f"Erreur modification ligne {ligne_id}")
        return JsonResponse({'ok': False, 'error': 'Erreur lors de la modification'}, status=500)

    if produit:
        produit.refresh_from_db()
        stock_dispo = float(produit.stock_projete)
    else:
        stock_dispo = None

    return JsonResponse({
        'ok': True,
        'ligne_id': ligne.pk,
        'designation': ligne.designation,
        'quantite': float(nouvelle_qte),
        'prix_tvac': float(ligne.prix_vente_tvac),
        'taux_tva': int(ligne.taux_tva_valeur) if ligne.taux_tva else 0,
        'montant_ht': float(ligne.montant_ht),
        'montant_tva': float(ligne.montant_tva),
        'montant_ttc': float(ligne.montant_ttc),
        'total_ht': float(facture.total_ht or 0),
        'total_tva': float(facture.total_tva or 0),
        'total_ttc': float(facture.total_ttc or 0),
        'stock_apres': stock_dispo,
        'produit_id': produit.pk if produit else None,
        'message': 'Ligne modifiée avec succès',
    })


# ──────────────────────────────────────────────
#  AJAX SUPPRIMER FACTURE EN ATTENTE (sendBeacon)
# ──────────────────────────────────────────────

@login_required
@require_POST
def ajax_supprimer_facture_en_attente(request):
    societe, err = _check_droit(request)
    if err:
        return JsonResponse({'ok': False, 'error': err}, status=403)

    facture_id = request.POST.get('facture_id') or request.GET.get('facture_id')
    if not facture_id:
        return JsonResponse({'ok': False, 'error': 'facture_id manquant'}, status=400)

    try:
        facture = Facture.objects.filter(
            pk=facture_id,
            societe=societe,
            statut_obr='EN_ATTENTE'
        ).first()

        if not facture:
            FacturePendingOBR.objects.filter(
                facture_id=facture_id,
                facture__societe=societe,
            ).delete()
            return JsonResponse({'ok': True})

        with transaction.atomic():
            facture.delete()

            FacturePendingOBR.objects.filter(
                facture_id=facture_id,
            ).delete()

        if request.session.get('facture_en_cours') == int(facture_id):
            del request.session['facture_en_cours']
            request.session.modified = True

    except Exception as e:
        logger.exception(f"Erreur suppression facture en attente {facture_id}")

    return JsonResponse({'ok': True})


@login_required
def facture_imprimer_a4(request, pk):
    """Redirige vers la nouvelle génération PDF A4"""
    return redirect('facturer:generer_pdf', pk=pk)


@login_required
def facture_imprimer_pos(request, pk):
    """Redirige vers la nouvelle génération PDF POS"""
    return redirect('facturer:generer_pos_pdf', pk=pk)

# ──────────────────────────────────────────────
#  TRÉSORERIE
# ──────────────────────────────────────────────
from .models import PaiementFacture

@login_required
def _get_periode_filtres(request):
    """Extrait les filtres de période depuis la requête (date début / fin / année)."""
    return {
        'date_debut': request.GET.get('date_debut', ''),
        'date_fin':   request.GET.get('date_fin', ''),
        'annee':      request.GET.get('annee', ''),
    }


def _filtrer_par_periode(qs, champ_date, periode, datetime_field=False):
    """Applique le filtre de période sur un queryset.

    Si une année est choisie, elle prime sur les dates début/fin.
    champ_date : nom du champ de date ('date_facture' ou 'date_paiement').
    datetime_field : True si le champ est un DateTimeField (ex: date_paiement).
    """
    annee = periode.get('annee') or ''
    date_debut = periode.get('date_debut') or ''
    date_fin = periode.get('date_fin') or ''

    if annee:
        return qs.filter(**{f'{champ_date}__year': annee})

    lookup_gte = f'{champ_date}__date__gte' if datetime_field else f'{champ_date}__gte'
    lookup_lte = f'{champ_date}__date__lte' if datetime_field else f'{champ_date}__lte'

    if date_debut:
        qs = qs.filter(**{lookup_gte: date_debut})
    if date_fin:
        qs = qs.filter(**{lookup_lte: date_fin})
    return qs


def _filtre_qs(request):
    """Query-string de filtre conservé entre pages (sans pagination ni période)."""
    params = {k: v for k, v in request.GET.items() if k not in ('page', 'page_paiements')}
    return urlencode(params)


def _annees_disponibles(societe):
    """Années distinctes des factures de la société (pour le filtre par année)."""
    return sorted(
        Facture.objects.filter(
            societe=societe, date_facture__isnull=False
        ).values_list('date_facture__year', flat=True).distinct(),
        reverse=True,
    )


def _periode_export(periode):
    """Borne effective de période pour l'en-tête d'un fichier Excel."""
    if periode.get('annee'):
        return f"{periode['annee']}-01-01", f"{periode['annee']}-12-31"
    return periode.get('date_debut') or None, periode.get('date_fin') or None


def _mode_actif(societe):
    """Mode OBR actif de la société (TEST / PRODUCTION / HORS_LIGNE)."""
    return getattr(societe, 'mode_actif', 'HORS_LIGNE') or 'HORS_LIGNE'


def caisse_list(request):
    societe, err = _check_droit(request)
    if err:
        messages.error(request, err)
        return redirect('accueil')

    periode = _get_periode_filtres(request)
    mode = _mode_actif(societe)

    factures = Facture.objects.filter(
        societe=societe,
        mode_paiement='CAISSE',
        obr_mode_envoye=mode,
    ).exclude(statut_obr='ANNULE').order_by('-date_facture', '-id')
    factures = _filtrer_par_periode(factures, 'date_facture', periode)

    paiements = PaiementFacture.objects.filter(
        facture__societe=societe,
        facture__obr_mode_envoye=mode,
        mode_paiement='CAISSE'
    ).exclude(facture__statut_obr='ANNULE').order_by('-date_paiement')
    paiements = _filtrer_par_periode(paiements, 'date_paiement', periode, datetime_field=True)

    total_factures = factures.aggregate(t=Sum('total_ttc'))['t'] or Decimal('0.000')
    total_paiements = paiements.aggregate(t=Sum('montant'))['t'] or Decimal('0.000')
    total_caisse = total_factures + total_paiements

    page = request.GET.get('page', 1)
    paginator = Paginator(factures, 10)
    try:
        factures_page = paginator.page(page)
    except PageNotAnInteger:
        factures_page = paginator.page(1)
    except EmptyPage:
        factures_page = paginator.page(paginator.num_pages)

    page_paiements = request.GET.get('page_paiements', 1)
    paginator_paiements = Paginator(paiements, 10)
    try:
        paiements_page = paginator_paiements.page(page_paiements)
    except PageNotAnInteger:
        paiements_page = paginator_paiements.page(1)
    except EmptyPage:
        paiements_page = paginator_paiements.page(paginator_paiements.num_pages)

    return render(request, 'facturer/caisse_list.html', {
        'factures': factures_page,
        'paiements': paiements_page,
        'total_caisse': total_caisse,
        'total_factures': total_factures,
        'total_paiements': total_paiements,
        'periode': periode,
        'annees': _annees_disponibles(societe),
        'filtre_qs': _filtre_qs(request),
    })


@login_required
def banque_list(request):
    societe, err = _check_droit(request)
    if err:
        messages.error(request, err)
        return redirect('accueil')

    periode = _get_periode_filtres(request)
    mode = _mode_actif(societe)

    factures = Facture.objects.filter(
        societe=societe,
        mode_paiement='BANQUE',
        obr_mode_envoye=mode,
    ).exclude(statut_obr='ANNULE').order_by('-date_facture', '-id')
    factures = _filtrer_par_periode(factures, 'date_facture', periode)

    total_banque = factures.aggregate(t=Sum('total_ttc'))['t'] or Decimal('0.000')

    page = request.GET.get('page', 1)
    paginator = Paginator(factures, 10)
    try:
        factures_page = paginator.page(page)
    except PageNotAnInteger:
        factures_page = paginator.page(1)
    except EmptyPage:
        factures_page = paginator.page(paginator.num_pages)

    return render(request, 'facturer/banque_list.html', {
        'factures': factures_page,
        'total_banque': total_banque,
        'periode': periode,
        'annees': _annees_disponibles(societe),
        'filtre_qs': _filtre_qs(request),
    })


@login_required
def dette_list(request):
    societe, err = _check_droit(request)
    if err:
        messages.error(request, err)
        return redirect('accueil')

    periode = _get_periode_filtres(request)
    mode = _mode_actif(societe)

    factures_credit = Facture.objects.filter(
        societe=societe,
        mode_paiement='CREDIT',
        obr_mode_envoye=mode,
    ).exclude(statut_obr='ANNULE').order_by('-date_facture', '-id')
    factures_credit = _filtrer_par_periode(factures_credit, 'date_facture', periode)

    # Filtrer uniquement celles dont le reste à payer est > 0
    factures_dette = [f for f in factures_credit if f.reste_a_payer > Decimal('0.000')]

    total_reste = sum([f.reste_a_payer for f in factures_dette])

    page = request.GET.get('page', 1)
    paginator = Paginator(factures_dette, 10)
    try:
        factures_page = paginator.page(page)
    except PageNotAnInteger:
        factures_page = paginator.page(1)
    except EmptyPage:
        factures_page = paginator.page(paginator.num_pages)

    return render(request, 'facturer/dette_list.html', {
        'factures': factures_page,
        'total_reste': total_reste,
        'periode': periode,
        'annees': _annees_disponibles(societe),
        'filtre_qs': _filtre_qs(request),
    })


# ══════════════════════════════════════════════
#  EXPORT EXCEL — CAISSE / BANQUE / DETTES
# ══════════════════════════════════════════════
@login_required
def export_caisse_excel(request):
    societe, err = _check_droit(request)
    if err:
        messages.error(request, err)
        return redirect('facturer:caisse_list')

    periode = _get_periode_filtres(request)
    mode = _mode_actif(societe)

    factures = Facture.objects.filter(
        societe=societe,
        mode_paiement='CAISSE',
        obr_mode_envoye=mode,
    ).exclude(statut_obr='ANNULE').order_by('-date_facture', '-id')
    factures = _filtrer_par_periode(factures, 'date_facture', periode)

    paiements = PaiementFacture.objects.filter(
        facture__societe=societe,
        facture__obr_mode_envoye=mode,
        mode_paiement='CAISSE'
    ).exclude(facture__statut_obr='ANNULE').order_by('-date_paiement')
    paiements = _filtrer_par_periode(paiements, 'date_paiement', periode, datetime_field=True)

    colonnes_factures = ['N° Facture', 'Date', 'Client', 'Montant (BIF)']
    lignes_factures = []
    total_factures = Decimal('0.000')
    for f in factures:
        total_factures += f.total_ttc
        lignes_factures.append([
            f.display_numero,
            f.date_facture.strftime('%d/%m/%Y') if f.date_facture else '—',
            getattr(f.client, 'nom', '—'),
            float(f.total_ttc),
        ])
    lignes_factures.append(['', '', 'TOTAL FACTURES', float(total_factures)])

    colonnes_paiements = ['Date de paiement', 'Facture concernée', 'Enregistré par', 'Montant versé (BIF)']
    lignes_paiements = []
    total_paiements = Decimal('0.000')
    for p in paiements:
        total_paiements += p.montant
        lignes_paiements.append([
            p.date_paiement.strftime('%d/%m/%Y %H:%M') if p.date_paiement else '—',
            p.facture.display_numero,
            getattr(getattr(p, 'cree_par', None), 'nom_complet', '—') or '—',
            float(p.montant),
        ])
    lignes_paiements.append(['', '', 'TOTAL PAIEMENTS', float(total_paiements)])

    feuilles = [
        {'nom': 'Factures',      'colonnes': colonnes_factures,   'lignes': lignes_factures},
        {'nom': 'Paiements',     'colonnes': colonnes_paiements,  'lignes': lignes_paiements},
    ]

    eff_debut, eff_fin = _periode_export(periode)
    chemin = generer_excel_multi(
        "Journal de Caisse", feuilles, "caisse",
        date_debut=eff_debut,
        date_fin=eff_fin,
    )
    return redirect(f"/media/{chemin}")


@login_required
def export_banque_excel(request):
    societe, err = _check_droit(request)
    if err:
        messages.error(request, err)
        return redirect('facturer:banque_list')

    periode = _get_periode_filtres(request)
    mode = _mode_actif(societe)

    factures = Facture.objects.filter(
        societe=societe,
        mode_paiement='BANQUE',
        obr_mode_envoye=mode,
    ).exclude(statut_obr='ANNULE').order_by('-date_facture', '-id')
    factures = _filtrer_par_periode(factures, 'date_facture', periode)

    colonnes = ['N° Facture', 'Date', 'Client', 'Nom de la banque', 'Compte Bancaire', 'Montant (BIF)']
    lignes = []
    total_banque = Decimal('0.000')
    for f in factures:
        total_banque += f.total_ttc
        lignes.append([
            f.display_numero,
            f.date_facture.strftime('%d/%m/%Y') if f.date_facture else '—',
            getattr(f.client, 'nom', '—'),
            f.nom_banque or '—',
            f.compte_bancaire or '—',
            float(f.total_ttc),
        ])
    lignes.append(['', '', '', '', 'TOTAL', float(total_banque)])

    eff_debut, eff_fin = _periode_export(periode)
    chemin = generer_excel(
        "Journal de Banque", colonnes, lignes, "banque",
        date_debut=eff_debut,
        date_fin=eff_fin,
    )
    return redirect(f"/media/{chemin}")


@login_required
def export_dette_excel(request):
    societe, err = _check_droit(request)
    if err:
        messages.error(request, err)
        return redirect('facturer:dette_list')

    periode = _get_periode_filtres(request)
    mode = _mode_actif(societe)

    factures_credit = Facture.objects.filter(
        societe=societe,
        mode_paiement='CREDIT',
        obr_mode_envoye=mode,
    ).exclude(statut_obr='ANNULE').order_by('-date_facture', '-id')
    factures_credit = _filtrer_par_periode(factures_credit, 'date_facture', periode)

    factures_dette = [f for f in factures_credit if f.reste_a_payer > Decimal('0.000')]

    colonnes = ['N° Facture', 'Client', 'Date', 'Total TTC (BIF)', 'Déjà payé (BIF)', 'Reste à payer (BIF)']
    lignes = []
    total_ttc = total_paye = total_reste = Decimal('0.000')
    for f in factures_dette:
        total_ttc += f.total_ttc
        total_paye += f.montant_paye
        total_reste += f.reste_a_payer
        lignes.append([
            f.display_numero,
            getattr(f.client, 'nom', '—'),
            f.date_facture.strftime('%d/%m/%Y') if f.date_facture else '—',
            float(f.total_ttc),
            float(f.montant_paye),
            float(f.reste_a_payer),
        ])
    lignes.append(['', '', 'TOTAUX', float(total_ttc), float(total_paye), float(total_reste)])

    eff_debut, eff_fin = _periode_export(periode)
    chemin = generer_excel(
        "Dettes Clients", colonnes, lignes, "dettes",
        date_debut=eff_debut,
        date_fin=eff_fin,
    )
    return redirect(f"/media/{chemin}")


@require_POST
@login_required
def payer_dette(request, facture_id):
    societe, err = _check_droit(request)
    if err:
        messages.error(request, err)
        return redirect('facturer:dette_list')

    facture = get_object_or_404(Facture, pk=facture_id, societe=societe, mode_paiement='CREDIT')
    
    montant_str = request.POST.get('montant', '0')
    mode_paiement = request.POST.get('mode_paiement', 'CAISSE')
    compte_bancaire = request.POST.get('compte_bancaire', '').strip()
    nom_banque = request.POST.get('nom_banque', '').strip()

    if mode_paiement == 'BANQUE' and not compte_bancaire:
        messages.error(request, "Le compte bancaire est obligatoire pour un paiement par banque.")
        return redirect('facturer:dette_list')

    if mode_paiement == 'BANQUE' and not nom_banque:
        messages.error(request, "Le nom de la banque est obligatoire pour un paiement par banque.")
        return redirect('facturer:dette_list')

    try:
        montant = Decimal(montant_str)
        if montant <= 0:
            messages.error(request, "Le montant doit être supérieur à 0.")
            return redirect('facturer:dette_list')
        
        if montant > facture.reste_a_payer:
            messages.error(request, f"Le montant saisi ({montant}) est supérieur au reste à payer ({facture.reste_a_payer}).")
            return redirect('facturer:dette_list')

        PaiementFacture.objects.create(
            facture=facture,
            montant=montant,
            mode_paiement=mode_paiement,
            compte_bancaire=compte_bancaire if mode_paiement == 'BANQUE' else None,
            nom_banque=nom_banque if mode_paiement == 'BANQUE' else None,
            cree_par=request.user
        )
        messages.success(request, f"Paiement de {montant} enregistré avec succès.")
    except Exception as e:
        messages.error(request, f"Erreur lors de l'enregistrement du paiement : {e}")

    return redirect('facturer:dette_list')