import json
import logging
import os
from decimal import Decimal, ROUND_DOWN
from io import BytesIO

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.db import transaction
from django.http import JsonResponse, HttpResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.views.decorators.http import require_POST, require_http_methods
from django.utils import timezone
from django.template.loader import render_to_string
from django.conf import settings

from weasyprint import HTML

from produits.models import Produit
from services.models import Service
from packages.models import Package, PackageOption, maj_package_client
from .models import Devis, LigneDevis
from .forms import DevisHeaderForm, LigneDevisForm, EmailDevisForm
from .utils import envoyer_devis_email

logger = logging.getLogger(__name__)


def _check_droit(request):
    if request.user.is_superuser:
        return None, "Superadmin n'a pas de société directe."
    societe = getattr(request.user, 'societe', None)
    if not societe:
        return None, "Aucune société associée à votre compte."
    has_right = request.user.droit_devis or request.user.type_poste == 'DIRECTEUR'
    if not has_right:
        return None, "Vous n'avez pas les droits pour accéder aux proformas."
    return societe, None


@login_required
def devis_liste(request):
    societe, err = _check_droit(request)
    if err:
        messages.error(request, err)
        return redirect('accueil')

    mode_actif = societe.mode_actif
    qs = Devis.objects.filter(societe=societe, obr_mode_envoye=mode_actif).select_related('client').order_by('-date_devis', '-id')
    q = request.GET.get('q', '').strip()
    statut = request.GET.get('statut', '')
    if q:
        qs = qs.filter(Q(numero__icontains=q) | Q(client__nom__icontains=q))
    if statut:
        qs = qs.filter(statut=statut)

    base = Devis.objects.filter(societe=societe, obr_mode_envoye=mode_actif)
    stats = {
        'total': base.count(),
        'brouillons': base.filter(statut='BROUILLON').count(),
        'en_attente': base.filter(statut='EN_ATTENTE').count(),
        'valides': base.filter(statut='VALIDE').count(),
    }

    paginator = Paginator(qs, 10)
    page_number = request.GET.get('page', 1)
    devis_page = paginator.get_page(page_number)

    return render(request, 'devis/liste.html', {
        'devis': devis_page,
        'page_obj': devis_page,
        'stats': stats,
        'header_form': DevisHeaderForm(societe=societe),
        'q': q,
        'statut': statut,
        'statuts': Devis.STATUT_CHOICES,
        'produits_qs': Produit.objects.filter(societe=societe, obr_mode_envoye=mode_actif).order_by('designation'),
        'services_qs': Service.objects.filter(societe=societe, obr_mode_envoye=mode_actif).order_by('designation'),
    })


@login_required
def devis_detail(request, pk):
    societe, err = _check_droit(request)
    if err:
        messages.error(request, err)
        return redirect('accueil')

    mode_actif = societe.mode_actif
    devis = get_object_or_404(Devis.objects.select_related('client'), pk=pk, societe=societe, obr_mode_envoye=mode_actif)

    lignes = devis.lignes_devis.select_related('produit', 'service').all()

    return render(request, 'devis/detail.html', {
        'devis': devis,
        'lignes': lignes,
        'email_form': EmailDevisForm(initial={'email_destinataire': devis.client.email or ''}),
        'produits_qs': Produit.objects.filter(societe=societe, obr_mode_envoye=mode_actif).order_by('designation'),
        'services_qs': Service.objects.filter(societe=societe, obr_mode_envoye=mode_actif).order_by('designation'),
        'packages': Package.objects.filter(societe=societe, actif=True).order_by('position', 'nom'),
    })


@login_required
@require_POST
def devis_supprimer(request, pk):
    societe, err = _check_droit(request)
    if err:
        messages.error(request, err)
        return redirect('accueil')

    mode_actif = societe.mode_actif
    devis = get_object_or_404(Devis, pk=pk, societe=societe, obr_mode_envoye=mode_actif)
    if not devis.peut_etre_supprime:
        messages.error(request, "Impossible de supprimer un proforma validé ou transformé.")
        return redirect('devis:detail', pk=pk)

    num = devis.display_numero
    with transaction.atomic():
        devis.lignes_devis.all().delete()
        devis.delete()
    messages.success(request, f"Proforma {num} supprimé avec succès.")
    return redirect('devis:liste')


@login_required
@require_POST
def ajax_creer_devis(request):
    societe, err = _check_droit(request)
    if err:
        return JsonResponse({'ok': False, 'error': err}, status=403)

    form = DevisHeaderForm(societe=societe, data=request.POST)
    if not form.is_valid():
        return JsonResponse({'ok': False, 'errors': form.errors.get_json_data()}, status=400)

    try:
        with transaction.atomic():
            devis = form.save(commit=False)
            devis.societe = societe
            devis.statut = 'BROUILLON'
            devis.cree_par = request.user
            devis.save()
        return JsonResponse({'ok': True, 'devis_id': devis.pk, 'message': 'Proforma créé'})
    except Exception as e:
        logger.exception("Erreur création devis")
        return JsonResponse({'ok': False, 'error': str(e)}, status=500)


@login_required
@require_POST
def ajax_ajouter_ligne_devis(request):
    societe, err = _check_droit(request)
    if err:
        return JsonResponse({'ok': False, 'error': err}, status=403)

    try:
        payload = json.loads(request.body)
    except (json.JSONDecodeError, TypeError):
        return JsonResponse({'ok': False, 'error': 'JSON invalide'}, status=400)

    devis_id = payload.get('devis_id')
    if not devis_id:
        return JsonResponse({'ok': False, 'error': 'devis_id manquant'}, status=400)

    mode_actif = societe.mode_actif
    devis = get_object_or_404(Devis, pk=devis_id, societe=societe, obr_mode_envoye=mode_actif)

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
            if produit_id:
                produit = get_object_or_404(Produit, pk=produit_id, societe=societe, obr_mode_envoye=mode_actif)
                if devis.lignes_devis.filter(produit_id=produit_id).exists():
                    return JsonResponse({'ok': False, 'error': 'Ce produit est déjà présent dans ce proforma.'}, status=400)
                designation = produit.designation
                prix_ttc = Decimal(str(produit.prix_vente_tvac or 0))
                taux_tva = Decimal(str(produit.taux_tva_valeur or 18))
            else:
                service = get_object_or_404(Service, pk=service_id, societe=societe, obr_mode_envoye=mode_actif)
                designation = service.designation
                prix_ttc = Decimal(str(service.prix or 0))
                taux_tva = Decimal(str(service.taux_tva.valeur if getattr(service.taux_tva, 'valeur', None) else 18))

            reduction = Decimal(str(payload.get('reduction') or '0')).quantize(Decimal('0.01'))
            if reduction < 0 or reduction > 100:
                return JsonResponse({'ok': False, 'error': 'Réduction doit être entre 0 et 100'}, status=400)

            ligne = LigneDevis.objects.create(
                devis=devis, designation=designation,
                prix_vente_tvac=prix_ttc, quantite=quantite,
                produit=produit, service=service,
                reduction=reduction,
            )
            devis.recalculer_totaux()
            devis = Devis.objects.get(pk=devis.pk)
    except ValueError as ve:
        return JsonResponse({'ok': False, 'error': str(ve)}, status=400)
    except Exception as e:
        logger.exception(f"Erreur ajout ligne devis {devis_id}")
        return JsonResponse({'ok': False, 'error': 'Erreur serveur'}, status=500)

    return JsonResponse({
        'ok': True, 'ligne_id': ligne.pk, 'designation': designation,
        'quantite': float(quantite), 'prix_ttc': float(prix_ttc),
        'reduction': float(ligne.reduction),
        'taux_tva': int(taux_tva),
        'total_ht': float(devis.total_ht or 0),
        'total_tva': float(devis.total_tva or 0),
        'total_ttc': float(devis.total_ttc or 0),
        'produit_id': produit.pk if produit else None,
    })


@login_required
@require_POST
def ajax_supprimer_ligne_devis(request):
    societe, err = _check_droit(request)
    if err:
        return JsonResponse({'ok': False, 'error': err}, status=403)

    try:
        data = json.loads(request.body)
        ligne_id = data.get('ligne_id')
    except Exception:
        return JsonResponse({'ok': False, 'error': 'JSON invalide'}, status=400)

    ligne = get_object_or_404(LigneDevis, pk=ligne_id, devis__societe=societe)
    devis = ligne.devis

    try:
        with transaction.atomic():
            ligne.delete()
            devis.recalculer_totaux()
    except Exception as e:
        logger.exception(f"Erreur suppression ligne devis {ligne_id}")
        return JsonResponse({'ok': False, 'error': 'Erreur lors de la suppression'}, status=500)

    return JsonResponse({
        'ok': True,
        'total_ht': float(devis.total_ht),
        'total_tva': float(devis.total_tva),
        'total_ttc': float(devis.total_ttc),
    })


@login_required
@require_POST
def ajax_modifier_ligne_devis(request):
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

    mode_actif = societe.mode_actif
    ligne = get_object_or_404(LigneDevis, pk=ligne_id, devis__societe=societe, devis__obr_mode_envoye=mode_actif)
    devis = ligne.devis

    try:
        nouvelle_qte = Decimal(str(payload.get('quantite') or '0')).quantize(Decimal('0.001'))
    except Exception:
        return JsonResponse({'ok': False, 'error': 'Quantité invalide'}, status=400)

    if nouvelle_qte <= 0:
        return JsonResponse({'ok': False, 'error': 'La quantité doit être supérieure à 0'}, status=400)

    try:
        with transaction.atomic():
            ligne.quantite = nouvelle_qte.quantize(Decimal('0.001'))
            prix_tvac = payload.get('prix_tvac')
            if prix_tvac is not None:
                try:
                    ligne.prix_vente_tvac = Decimal(str(prix_tvac))
                except Exception:
                    pass
            ligne.save()
            devis.recalculer_totaux()
    except Exception as e:
        logger.exception(f"Erreur modification ligne devis {ligne_id}")
        return JsonResponse({'ok': False, 'error': 'Erreur lors de la modification'}, status=500)

    return JsonResponse({
        'ok': True, 'ligne_id': ligne.pk, 'designation': ligne.designation,
        'quantite': float(nouvelle_qte), 'prix_ttc': float(ligne.prix_vente_tvac),
        'total_ht': float(devis.total_ht or 0),
        'total_tva': float(devis.total_tva or 0),
        'total_ttc': float(devis.total_ttc or 0),
        'message': 'Ligne modifiée avec succès',
    })


@login_required
@require_POST
def devis_valider(request, pk):
    societe, err = _check_droit(request)
    if err:
        messages.error(request, err)
        return redirect('accueil')

    mode_actif = societe.mode_actif
    devis = get_object_or_404(Devis, pk=pk, societe=societe, obr_mode_envoye=mode_actif)

    if devis.statut != 'BROUILLON':
        messages.error(request, "Seul un proforma en brouillon peut être validé.")
        return redirect('devis:detail', pk=pk)

    if devis.lignes_devis.count() == 0:
        messages.error(request, "Impossible de valider un proforma vide.")
        return redirect('devis:detail', pk=pk)

    devis.statut = 'EN_ATTENTE'
    devis.save(update_fields=['statut'])
    messages.success(request, f"Proforma {devis.display_numero} validé et envoyé au client.")
    return redirect('devis:detail', pk=pk)


@login_required
@require_POST
def devis_transformer_en_facture(request, pk):
    societe, err = _check_droit(request)
    if err:
        messages.error(request, err)
        return redirect('accueil')

    mode_actif = societe.mode_actif
    devis = get_object_or_404(Devis, pk=pk, societe=societe, obr_mode_envoye=mode_actif)

    if not devis.peut_etre_transformee:
        messages.error(request, "Seul un proforma validé peut être transformé en facture.")
        return redirect('devis:detail', pk=pk)

    try:
        from facturer.models import Facture, LigneFacture
        from stock.models import SortieStock

        with transaction.atomic():
            facture = Facture.objects.create(
                societe=societe, client=devis.client,
                devise=devis.devise, applique_tva=devis.applique_tva,
                type_facture='FN', statut_obr='EN_ATTENTE',
                cree_par=request.user,
            )

            for ligne in devis.lignes_devis.select_related('produit', 'service', 'taux_tva').all():
                lf = LigneFacture.objects.create(
                    facture=facture, produit=ligne.produit, service=ligne.service,
                    designation=ligne.designation, quantite=ligne.quantite,
                    prix_vente_tvac=ligne.prix_vente_tvac, taux_tva=ligne.taux_tva,
                )
                if ligne.produit:
                    ligne.produit.ajuster_stock(quantite=ligne.quantite, type_facture='FN', facture=facture)

            facture.recalculer_totaux()
            devis.statut = 'TRANSFORME'
            devis.save(update_fields=['statut'])

            # L'achat des options de package met à jour le package du client
            # (le client conserve le package le plus élevé acheté).
            options_achetees = list(PackageOption.objects.filter(
                pk__in=devis.lignes_devis.exclude(package_option__isnull=True)
                     .values_list('package_option', flat=True).distinct()
            ))
            maj_package_client(devis.client, options_achetees)

        facture_url = reverse('facturer:detail', args=[facture.pk])
        messages.success(request,
            f"Proforma {devis.display_numero} transformé en facture "
            f"<a href='{facture_url}' class='alert-link'>{facture.display_numero}</a>."
        )
        return redirect('devis:detail', pk=pk)

    except Exception as e:
        logger.exception(f"Erreur transformation devis {pk} en facture")
        messages.error(request, f"Erreur lors de la transformation : {str(e)}")
        return redirect('devis:detail', pk=pk)


@login_required
def devis_imprimer(request, pk):
    societe, err = _check_droit(request)
    if err:
        messages.error(request, err)
        return redirect('accueil')

    mode_actif = societe.mode_actif
    devis = get_object_or_404(Devis.objects.select_related('client', 'societe'), pk=pk, societe=societe, obr_mode_envoye=mode_actif)
    lignes = devis.lignes_devis.select_related('produit', 'service', 'taux_tva').all()

    montant_lettres = ''
    try:
        from num2words import num2words
        montant_lettres = num2words(int(round(devis.total_ttc or 0)), lang='fr').capitalize() + f" {devis.devise.lower()}."
    except Exception:
        montant_lettres = f"{devis.total_ttc or 0} {devis.devise}"

    context = {
        'devis': devis, 'lignes': lignes,
        'societe': societe, 'montant_lettres': montant_lettres,
        'now': timezone.now(),
    }

    html_string = render_to_string('devis/print.html', context)

    try:
        weasy_html = HTML(string=html_string, base_url=request.build_absolute_uri('/'))
        pdf_dir = os.path.join(settings.MEDIA_ROOT, "devis")
        os.makedirs(pdf_dir, exist_ok=True)
        pdf_path = os.path.join(pdf_dir, f"devis_{devis.pk}.pdf")
        weasy_html.write_pdf(target=pdf_path)

        with open(pdf_path, "rb") as f:
            pdf_data = f.read()

        response = HttpResponse(pdf_data, content_type='application/pdf')
        response['Content-Disposition'] = f'inline; filename="devis_{devis.pk}.pdf"'
        return response

    except Exception as e:
        logger.exception(f"Erreur PDF devis {pk}")
        messages.error(request, "Erreur lors de la génération du PDF.")
        return redirect('devis:detail', pk=pk)


@login_required
@require_POST
def devis_envoyer_email(request, pk):
    societe, err = _check_droit(request)
    if err:
        messages.error(request, err)
        return redirect('accueil')

    mode_actif = societe.mode_actif
    devis = get_object_or_404(Devis, pk=pk, societe=societe, obr_mode_envoye=mode_actif)
    form = EmailDevisForm(request.POST)

    if not form.is_valid():
        messages.error(request, "Email invalide.")
        return redirect('devis:detail', pk=pk)

    email_dest = form.cleaned_data['email_destinataire']
    message = form.cleaned_data['message']

    success, error = envoyer_devis_email(devis, email_dest, message, request)

    if success:
        messages.success(request, f"Proforma {devis.display_numero} envoyé à {email_dest}.")
    else:
        messages.error(request, f"Erreur d'envoi : {error}")

    return redirect('devis:detail', pk=pk)


@require_http_methods(["GET"])
def devis_public(request, uuid):
    devis = get_object_or_404(Devis, uuid_public=uuid)
    lignes = devis.lignes_devis.select_related('produit', 'service').all()

    return render(request, 'devis/public.html', {
        'devis': devis,
        'lignes': lignes,
        'societe': devis.societe,
    })


@login_required
@require_http_methods(["GET"])
def ajax_info_produit_devis(request, pk):
    societe, err = _check_droit(request)
    if err:
        return JsonResponse({'ok': False, 'error': err}, status=403)

    mode_actif = societe.mode_actif
    produit = get_object_or_404(Produit, pk=pk, societe=societe, obr_mode_envoye=mode_actif)
    taux_tva = int(produit.taux_tva_valeur) if hasattr(produit, 'taux_tva_valeur') else 18

    return JsonResponse({
        'ok': True,
        'designation': produit.designation or '—',
        'prix_ttc': float(produit.prix_vente_tvac or 0),
        'taux_tva': taux_tva,
    })


@login_required
@require_http_methods(["GET"])
def ajax_info_service_devis(request, pk):
    societe, err = _check_droit(request)
    if err:
        return JsonResponse({'ok': False, 'error': err}, status=403)

    mode_actif = societe.mode_actif
    service = get_object_or_404(Service, pk=pk, societe=societe, obr_mode_envoye=mode_actif)
    taux_tva = int(service.taux_tva.valeur) if service.taux_tva and service.taux_tva.valeur is not None else 18

    return JsonResponse({
        'ok': True,
        'designation': service.designation or '�?"',
        'prix_ttc': float(service.prix or 0),
        'taux_tva': taux_tva,
    })


@login_required
@require_http_methods(["GET"])
def ajax_info_package(request, pk):
    """Retourne les options actives d'un package avec leurs lignes et calculs.

    Les options de mise à niveau (upgrade) ne sont renvoyées que si le client
    du proforma détient déjà le package inférieur de référence.
    """
    societe, err = _check_droit(request)
    if err:
        return JsonResponse({'ok': False, 'error': err}, status=403)

    package = get_object_or_404(Package, pk=pk, societe=societe)

    devis_id = request.GET.get('devis_id')
    client_package = None
    if devis_id:
        devis = Devis.objects.select_related('client__package').filter(pk=devis_id, societe=societe).first()
        if devis and devis.client:
            client_package = devis.client.package

    options = []
    # Options normales d'abord, options d'upgrade à la fin (comme les autres).
    for opt in package.options.filter(actif=True).order_by('est_upgrade', 'id').prefetch_related('lignes__produit'):
        if opt.est_upgrade:
            # Visible uniquement pour un client qui détient déjà le package
            # inférieur de référence de cette option particulière.
            if client_package is None or opt.package_reference_id != client_package.pk:
                continue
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
            'est_upgrade': opt.est_upgrade,
            'package_reference_id': opt.package_reference_id,
            'package_reference_nom': opt.package_reference.nom if opt.package_reference_id else None,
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
    """Ajoute les options cochées d'un package comme lignes du proforma."""
    societe, err = _check_droit(request)
    if err:
        return JsonResponse({'ok': False, 'error': err}, status=403)

    try:
        payload = json.loads(request.body)
    except (json.JSONDecodeError, TypeError):
        return JsonResponse({'ok': False, 'error': 'JSON invalide'}, status=400)

    devis_id = payload.get('devis_id')
    option_ids = payload.get('option_ids') or []

    if not devis_id:
        return JsonResponse({'ok': False, 'error': 'devis_id manquant'}, status=400)
    if not option_ids:
        return JsonResponse({'ok': False, 'error': 'Aucune option sélectionnée'}, status=400)

    mode_actif = societe.mode_actif
    devis = get_object_or_404(Devis, pk=devis_id, societe=societe, obr_mode_envoye=mode_actif)

    unique_ids = list(dict.fromkeys(int(x) for x in option_ids))
    options = list(PackageOption.objects.filter(
        pk__in=unique_ids,
        actif=True,
        package__societe=societe,
    ).select_related('package').prefetch_related('lignes__produit'))

    if len(options) != len(unique_ids):
        return JsonResponse({'ok': False, 'error': 'Option(s) invalide(s) ou inactives'}, status=400)

    try:
        created = []
        with transaction.atomic():
            for opt in options:
                lignes = opt.lignes.select_related('produit', 'produit__taux_tva').all()
                if not lignes:
                    continue
                catalogue = opt.catalogue_total
                if catalogue <= 0:
                    raise ValueError(f"Le catalogue de l'option '{opt.libelle}' est vide ou nul.")

                # % de réduction global de l'option (catalogue_total - prix_ht) / catalogue_total
                reduction_pct = Decimal('0')
                if catalogue > 0:
                    reduction_pct = ((catalogue - (opt.prix_ht or Decimal('0'))) / catalogue * Decimal('100')).quantize(Decimal('1'), rounding=ROUND_DOWN)

                # Montant absolu de la réduction de l'option (catalogue - prix_ht)
                reduction_montant_opt = (catalogue - (opt.prix_ht or Decimal('0'))).quantize(Decimal('0.001'), rounding=ROUND_DOWN)

                for lig in lignes:
                    produit = lig.produit
                    qte = (lig.quantite or Decimal('1')).quantize(Decimal('0.001'))
                    val_ligne = qte * (produit.prix_vente or Decimal('0'))

                    # Répartition proportionnelle du prix HT de l'option (déjà réduit)
                    line_ht = (opt.prix_ht * val_ligne / catalogue).quantize(Decimal('0.001'), rounding=ROUND_DOWN)
                    unit_ht = (line_ht / qte).quantize(Decimal('0.0001'), rounding=ROUND_DOWN)

                    # Répartition proportionnelle du montant de réduction absolu
                    reduction_montant_ligne = (reduction_montant_opt * val_ligne / catalogue).quantize(Decimal('0.001'), rounding=ROUND_DOWN)

                    # Calcul du taux effectif (même logique que LigneDevis._get_taux_effectif)
                    if not getattr(societe, 'assujeti_tva', False) or not devis.applique_tva:
                        taux = Decimal('0')
                    else:
                        taux = getattr(produit.taux_tva, 'valeur', None) if produit.taux_tva_id else None
                        taux = taux if taux is not None else Decimal('0')

                    # Prix TVAC = HT unitaire × (1 + taux/100)
                    prix_tvac = (unit_ht * (Decimal('1') + taux / Decimal('100'))).quantize(
                        Decimal('0.001'), rounding=ROUND_DOWN
                    )

                    # Désignation tronquée à 250 caractères (max_length du modèle)
                    designation = f"{opt.libelle} — {produit.designation}"
                    if len(designation) > 250:
                        designation = designation[:247] + "..."

                    ligne = LigneDevis.objects.create(
                        devis=devis,
                        produit=produit,
                        designation=designation,
                        quantite=qte,
                        prix_vente_tvac=prix_tvac,
                        reduction=reduction_pct,
                        reduction_montant=reduction_montant_ligne,
                        package_option=opt,
                    )
                    # Récupérer les valeurs calculées par le modèle
                    ligne.refresh_from_db()
                    created.append({
                        'ligne_id': ligne.pk,
                        'designation': ligne.designation,
                        'quantite': float(qte),
                        'prix_ttc': float(prix_tvac),
                        'taux_tva': float(taux),
                        'reduction': float(reduction_pct),
                        'reduction_montant': float(reduction_montant_ligne),
                    })
            devis.recalculer_totaux()
            devis = Devis.objects.get(pk=devis.pk)
    except ValueError as ve:
        return JsonResponse({'ok': False, 'error': str(ve)}, status=400)
    except Exception as e:
        logger.exception("Erreur ajout options package au proforma")
        # En développement, retourner l'erreur réelle pour debug
        return JsonResponse({'ok': False, 'error': f'Erreur serveur: {str(e)}'}, status=500)

    return JsonResponse({
        'ok': True,
        'lignes': created,
        'total_ht': float(devis.total_ht or 0),
        'total_tva': float(devis.total_tva or 0),
        'total_ttc': float(devis.total_ttc or 0),
        'message': 'Option(s) ajoutée(s) au proforma',
    })
