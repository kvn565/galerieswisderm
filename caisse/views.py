from decimal import Decimal, ROUND_DOWN

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from django.db.models import Sum
from django.shortcuts import render, redirect, get_object_or_404
from django.utils.http import urlencode

from rapports.utils import generer_excel

from .models import MouvementCaisse
from .forms import EntreeCaisseForm, SortieCaisseForm


def _check_droit(request):
    """Droits d'accès au module caisse (même logique que la facturation)."""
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
        return None, "Vous n'avez pas les droits pour gérer la caisse."

    return societe, None


def _mode_actif(societe):
    """Mode OBR actif de la société (TEST / PRODUCTION / HORS_LIGNE)."""
    return getattr(societe, 'mode_actif', 'HORS_LIGNE') or 'HORS_LIGNE'


def _periode(request):
    return {
        'date_debut': request.GET.get('date_debut', ''),
        'date_fin':   request.GET.get('date_fin', ''),
        'annee':      request.GET.get('annee', ''),
    }


def _filtrer(qs, periode):
    """Applique le filtre de période (année prioritaire sur dates début/fin)."""
    annee = periode.get('annee') or ''
    date_debut = periode.get('date_debut') or ''
    date_fin = periode.get('date_fin') or ''

    if annee:
        return qs.filter(date_mouvement__year=annee)
    if date_debut:
        qs = qs.filter(date_mouvement__gte=date_debut)
    if date_fin:
        qs = qs.filter(date_mouvement__lte=date_fin)
    return qs


def _annees_disponibles(societe):
    return sorted(
        MouvementCaisse.objects.filter(societe=societe)
        .values_list('date_mouvement__year', flat=True).distinct(),
        reverse=True,
    )


def _filtre_qs(request):
    """Query-string de filtre conservé entre les pages."""
    params = {k: v for k, v in request.GET.items() if k not in ('page_entrees', 'page_sorties')}
    return urlencode(params)


def _somme(qs):
    return qs.aggregate(t=Sum('montant'))['t'] or Decimal('0.000')


@login_required
def mouvements_list(request):
    societe, err = _check_droit(request)
    if err:
        messages.error(request, err)
        return redirect('accueil')

    periode = _periode(request)
    mode = _mode_actif(societe)

    entrees = MouvementCaisse.objects.filter(
        societe=societe, type_mouvement='ENTREE', obr_mode_envoye=mode
    ).select_related('cree_par')
    sorties = MouvementCaisse.objects.filter(
        societe=societe, type_mouvement='SORTIE', obr_mode_envoye=mode
    ).select_related('cree_par', 'client')

    entrees_filt = _filtrer(entrees, periode)
    sorties_filt = _filtrer(sorties, periode)

    total_entrees = _somme(entrees_filt)
    total_sorties = _somme(sorties_filt)
    total_caisse = (total_entrees - total_sorties).quantize(Decimal('0.001'), rounding=ROUND_DOWN)

    nb_dettes = sorties_filt.filter(est_dette=True).count()
    total_dettes = _somme(sorties_filt.filter(est_dette=True))

    def _pager(qs, param, per_page=10):
        paginator = Paginator(qs, per_page)
        num = request.GET.get(param, 1)
        try:
            return paginator.page(num)
        except (PageNotAnInteger, EmptyPage):
            return paginator.page(1)

    return render(request, 'caisse/mouvements.html', {
        'entrees': _pager(entrees_filt, 'page_entrees'),
        'sorties': _pager(sorties_filt, 'page_sorties'),
        'total_entrees': total_entrees,
        'total_sorties': total_sorties,
        'total_caisse': total_caisse,
        'nb_dettes': nb_dettes,
        'total_dettes': total_dettes,
        'periode': periode,
        'annees': _annees_disponibles(societe),
        'filtre_qs': _filtre_qs(request),
    })


@login_required
def entree_creer(request):
    societe, err = _check_droit(request)
    if err:
        messages.error(request, err)
        return redirect('caisse:mouvements')

    if request.method == 'POST':
        form = EntreeCaisseForm(data=request.POST)
        if form.is_valid():
            mvt = form.save(commit=False)
            mvt.societe = societe
            mvt.type_mouvement = 'ENTREE'
            mvt.cree_par = request.user
            mvt.save()
            messages.success(
                request,
                f"✅ Entrée en caisse de {mvt.montant_absolu} BIF enregistrée avec succès."
            )
            return redirect('caisse:mouvements')
    else:
        form = EntreeCaisseForm()

    return render(request, 'caisse/entree_form.html', {
        'form': form,
        'titre': 'Nouvelle entrée en caisse',
        'mode': 'creer',
    })


@login_required
def sortie_creer(request):
    societe, err = _check_droit(request)
    if err:
        messages.error(request, err)
        return redirect('caisse:mouvements')

    if request.method == 'POST':
        form = SortieCaisseForm(societe=societe, data=request.POST)
        if form.is_valid():
            mvt = form.save(commit=False)
            mvt.societe = societe
            mvt.type_mouvement = 'SORTIE'
            mvt.cree_par = request.user
            # Une sortie liée à un client est automatiquement une dette.
            mvt.est_dette = bool(mvt.client_id)
            mvt.save()
            if mvt.est_dette and mvt.client:
                messages.success(
                    request,
                    f"✅ Sortie de {mvt.montant_absolu} BIF enregistrée — "
                    f"dette accordée à « {mvt.client.nom} »."
                )
            else:
                messages.success(
                    request,
                    f"✅ Sortie de caisse de {mvt.montant_absolu} BIF enregistrée avec succès."
                )
            return redirect('caisse:mouvements')
    else:
        form = SortieCaisseForm(societe=societe)

    return render(request, 'caisse/sortie_form.html', {
        'form': form,
        'titre': 'Nouvelle sortie de caisse',
        'mode': 'creer',
    })


@login_required
def supprimer_mouvement(request, pk):
    societe, err = _check_droit(request)
    if err:
        messages.error(request, err)
        return redirect('caisse:mouvements')

    mode = _mode_actif(societe)
    mvt = get_object_or_404(
        MouvementCaisse, pk=pk, societe=societe, obr_mode_envoye=mode
    )

    if request.method == 'POST':
        sens = "Entrée" if mvt.type_mouvement == 'ENTREE' else "Sortie"
        montant = mvt.montant_absolu
        mvt.delete()
        messages.success(request, f"✅ {sens} de {montant} BIF supprimée avec succès.")
        return redirect('caisse:mouvements')

    return render(request, 'caisse/supprimer.html', {'mvt': mvt})


# ═══════════════════════════════════════════════════════════════
#  EXPORT EXCEL — DÉPENSES (SORTIES) DU MOIS / DE L'ANNÉE
# ═══════════════════════════════════════════════════════════════
@login_required
def export_depenses_excel(request):
    societe, err = _check_droit(request)
    if err:
        messages.error(request, err)
        return redirect('caisse:mouvements')

    periode = _periode(request)
    mode = _mode_actif(societe)

    sorties = MouvementCaisse.objects.filter(
        societe=societe, type_mouvement='SORTIE', obr_mode_envoye=mode
    ).select_related('cree_par', 'client').order_by('date_mouvement', 'id')
    sorties = _filtrer(sorties, periode)

    colonnes = ['Date', 'Motif', 'Client', 'Type', 'Enregistré par', 'Montant (BIF)']
    lignes = []
    total = Decimal('0.000')
    for s in sorties:
        total += s.montant
        lignes.append([
            s.date_mouvement.strftime('%d/%m/%Y') if s.date_mouvement else '—',
            s.motif or '—',
            getattr(s.client, 'nom', '—') if s.est_dette and s.client else '—',
            'Dette client' if s.est_dette and s.client else 'Dépense',
            getattr(s.cree_par, 'nom_complet', '—') or '—',
            float(s.montant),
        ])
    lignes.append(['', '', '', '', 'TOTAL DÉPENSES', float(total)])

    date_debut = periode.get('date_debut') or None
    date_fin = periode.get('date_fin') or None
    if periode.get('annee'):
        date_debut = f"{periode['annee']}-01-01"
        date_fin = f"{periode['annee']}-12-31"

    chemin = generer_excel(
        "Dépenses de caisse", colonnes, lignes, "depenses_caisse",
        date_debut=date_debut,
        date_fin=date_fin,
    )
    return redirect(f"/media/{chemin}")
