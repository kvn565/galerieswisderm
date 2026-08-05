# -*- coding: utf-8 -*-
"""
superadmin/export_utils.py — Jeux de données pour l'export Excel (Superadmin).

Chaque fonction renvoie (titre, colonnes, lignes) :
    - titre   : nom de l'export (utilisé comme titre et nom de feuille)
    - colonnes: liste des en-têtes
    - lignes  : liste de listes de valeurs

Toutes les données sont filtrées par la société et par le mode OBR sélectionné
(HORS_LIGNE / TEST / PRODUCTION), conformément au partitionnement de l'application.
"""
from categories.models import Categorie
from clients.models import Client
from devis.models import Devis
from facturer.models import Facture
from fournisseurs.models import Fournisseur
from produits.models import Produit
from services.models import Service
from stock.models import EntreeStock, SortieStock
from superadmin.models import Utilisateur
from taux.models import TauxTVA


def _fmt_date(d):
    return d.strftime('%d/%m/%Y') if d else '—'


def _export_produits(societe, mode):
    qs = (Produit.objects.filter(societe=societe, obr_mode_envoye=mode)
          .select_related('categorie', 'taux_tva').order_by('designation'))
    colonnes = ['Code', 'Désignation', 'Catégorie', 'Unité', 'Origine',
                'Prix vente HT', 'TVA (%)', 'Prix vente TTC', 'Devise',
                'Statut', 'Stock disponible']
    lignes = [[
        p.code or '',
        p.designation,
        p.categorie.nom if p.categorie_id else '—',
        p.unite or '—',
        p.get_origine_display(),
        p.prix_vente,
        p.taux_tva_valeur,
        p.prix_vente_tvac,
        p.devise,
        p.get_statut_display(),
        p.stock_disponible,
    ] for p in qs]
    return 'Produits', colonnes, lignes


def _export_services(societe, mode):
    qs = (Service.objects.filter(societe=societe, obr_mode_envoye=mode)
          .select_related('taux_tva').order_by('designation'))
    colonnes = ['Désignation', 'Prix vente HT', 'TVA (%)', 'Prix vente TTC', 'Statut']
    lignes = [[
        s.designation,
        s.prix_vente,
        s.taux_tva.valeur if s.taux_tva_id else 0,
        s.prix_vente_tvac,
        s.get_statut_display(),
    ] for s in qs]
    return 'Services', colonnes, lignes


def _export_categories(societe, mode):
    qs = Categorie.objects.filter(societe=societe, obr_mode_envoye=mode).order_by('nom')
    colonnes = ['Nom', 'Description', 'Nombre de produits']
    lignes = [[c.nom, c.description or '—', c.nb_produits] for c in qs]
    return 'Catégories', colonnes, lignes


def _export_taux(societe, mode):
    qs = TauxTVA.objects.filter(societe=societe, obr_mode_envoye=mode).order_by('nom')
    colonnes = ['Nom', 'Valeur (%)', 'Par défaut']
    lignes = [[t.nom, t.valeur, 'Oui' if t.est_defaut else 'Non'] for t in qs]
    return 'Taux TVA', colonnes, lignes


def _export_fournisseurs(societe, mode):
    qs = Fournisseur.objects.filter(societe=societe, obr_mode_envoye=mode).order_by('nom')
    colonnes = ['Nom', 'Adresse', 'Téléphone']
    lignes = [[f.nom, f.adresse or '—', f.telephone or '—'] for f in qs]
    return 'Fournisseurs', colonnes, lignes


def _export_clients(societe, mode):
    qs = (Client.objects.filter(societe=societe, obr_mode_envoye=mode)
          .select_related('type_client', 'package').order_by('nom'))
    colonnes = ['Nom', 'Type', 'NIF', 'Assujetti TVA', 'Téléphone', 'E-mail',
                'Adresse', 'Package']
    lignes = [[
        c.nom,
        c.type_client.nom if c.type_client_id else '—',
        c.nif or '—',
        'Oui' if c.assujeti_tva else 'Non',
        c.telephone or '—',
        c.email or '—',
        c.adresse or '—',
        c.package.nom if c.package_id else '—',
    ] for c in qs]
    return 'Clients', colonnes, lignes


def _export_factures(societe, mode):
    qs = (Facture.objects.filter(societe=societe, obr_mode_envoye=mode)
          .select_related('client').order_by('-date_facture'))
    colonnes = ['Numéro', 'Type', 'Date', 'Client', 'Devise', 'Mode de paiement',
                'Total HT', 'TVA', 'Total TTC', 'Statut OBR']
    lignes = [[
        f.numero or '—',
        f.get_type_facture_display(),
        _fmt_date(f.date_facture),
        f.client.nom if f.client_id else '—',
        f.devise,
        f.get_mode_paiement_display(),
        f.total_ht,
        f.total_tva,
        f.total_ttc,
        f.get_statut_obr_display(),
    ] for f in qs]
    return 'Factures', colonnes, lignes


def _export_devis(societe, mode):
    qs = (Devis.objects.filter(societe=societe, obr_mode_envoye=mode)
          .select_related('client').order_by('-date_devis'))
    colonnes = ['Numéro', 'Date', 'Validité', 'Client', 'Devise',
                'Total HT', 'TVA', 'Total TTC', 'Statut']
    lignes = [[
        d.numero or '—',
        _fmt_date(d.date_devis),
        _fmt_date(d.date_validite),
        d.client.nom if d.client_id else '—',
        d.devise,
        d.total_ht,
        d.total_tva,
        d.total_ttc,
        d.get_statut_display(),
    ] for d in qs]
    return 'Proforma', colonnes, lignes


def _export_entrees(societe, mode):
    qs = (EntreeStock.objects.filter(societe=societe, obr_mode_envoye=mode)
          .select_related('produit', 'fournisseur').order_by('-date_entree'))
    colonnes = ['Référence', 'Date', 'Produit', 'Type', 'Fournisseur',
                'Quantité', 'Prix de revient', 'Montant total', 'Statut OBR']
    lignes = [[
        e.numero_ref or '—',
        _fmt_date(e.date_entree),
        e.produit.designation if e.produit_id else '—',
        e.get_type_entree_display(),
        e.fournisseur.nom if e.fournisseur_id else '—',
        e.quantite,
        e.prix_revient,
        e.montant_total,
        e.get_statut_obr_display(),
    ] for e in qs]
    return 'Entrées de stock', colonnes, lignes


def _export_sorties(societe, mode):
    qs = (SortieStock.objects.filter(societe=societe, obr_mode_envoye=mode)
          .select_related('entree_stock__produit').order_by('-date_sortie'))
    colonnes = ['Code', 'Date', 'Produit', 'Type', 'Quantité', 'Prix',
                'Montant total', 'Statut OBR']
    lignes = [[
        s.code or '—',
        _fmt_date(s.date_sortie),
        s.produit.designation if s.produit else '—',
        s.get_type_sortie_display(),
        s.quantite,
        s.prix,
        s.montant_total,
        s.get_statut_obr_display(),
    ] for s in qs]
    return 'Sorties de stock', colonnes, lignes


def _export_equipe(societe, mode):
    qs = (Utilisateur.objects.filter(societe=societe, is_superuser=False)
          .order_by('nom', 'prenom'))
    colonnes = ['Nom complet', 'Poste', 'Identifiant', 'Actif', 'Droits']
    lignes = []
    for u in qs:
        droits = []
        if u.droit_stock_categorie:
            droits.append('Catégories')
        if u.droit_stock_produit:
            droits.append('Produits')
        if u.droit_stock_fournisseur:
            droits.append('Fournisseurs')
        if u.droit_stock_entree:
            droits.append('Entrées stock')
        if u.droit_stock_sortie:
            droits.append('Sorties stock')
        if u.droit_facture_pnb:
            droits.append('Facturation PNB')
        if u.droit_facture_fdnb:
            droits.append('Facturation FDNB')
        if u.droit_facture_particulier:
            droits.append('Facturation particuliers')
        if u.droit_devis:
            droits.append('Devis')
        if u.droit_rapports:
            droits.append('Rapports')
        lignes.append([
            u.nom_complet,
            u.get_type_poste_display(),
            u.username,
            'Oui' if u.actif else 'Non',
            ', '.join(droits) or '—',
        ])
    return 'Équipe', colonnes, lignes


EXPORT_ENTITES = {
    'produits':    _export_produits,
    'services':    _export_services,
    'categories':  _export_categories,
    'taux':        _export_taux,
    'fournisseurs': _export_fournisseurs,
    'clients':     _export_clients,
    'factures':    _export_factures,
    'devis':       _export_devis,
    'entrees':     _export_entrees,
    'sorties':     _export_sorties,
    'equipe':      _export_equipe,
}

# Fiches affichées sur la page d'export (clé, titre, icône Bootstrap, description)
EXPORT_CARTES = [
    ('produits',    'Produits',            'bi-box-seam',           'Produits avec prix, TVA et stock disponible.'),
    ('services',    'Services',            'bi-gear-wide-connected','Prestations avec prix et TVA.'),
    ('categories',  'Catégories',          'bi-tags',               'Familles de produits et nombre d’articles.'),
    ('taux',        'Taux de TVA',         'bi-percent',            'Taux de TVA configurés.'),
    ('fournisseurs','Fournisseurs',        'bi-truck',              'Coordonnées des fournisseurs.'),
    ('clients',     'Clients',             'bi-people',             'Clients avec NIF, type, adresse et package.'),
    ('factures',    'Factures',            'bi-receipt',            'Factures FN et avoirs FA avec montants.'),
    ('devis',       'Proforma',            'bi-file-earmark-text',  'Devis avec statut et montants.'),
    ('entrees',     'Entrées de stock',    'bi-box-arrow-in-down',  'Entrées avec fournisseur et prix de revient.'),
    ('sorties',     'Sorties de stock',    'bi-box-arrow-up',       'Sorties avec produit, quantité et prix.'),
    ('equipe',      'Équipe',              'bi-people-fill',        'Utilisateurs, postes, droits et statut.'),
]

# Regroupement des fiches par section sur la page d'export
EXPORT_GROUPES = [
    {
        'titre':  'Catalogue',
        'icone':  'bi-box',
        'cles':   ['produits', 'services', 'categories', 'taux', 'fournisseurs'],
    },
    {
        'titre':  'Commercial',
        'icone':  'bi-cart3',
        'cles':   ['clients', 'factures', 'devis'],
    },
    {
        'titre':  'Stock',
        'icone':  'bi-archive',
        'cles':   ['entrees', 'sorties'],
    },
    {
        'titre':  'Société',
        'icone':  'bi-building',
        'cles':   ['equipe'],
    },
]

MODES_OBR = ['HORS_LIGNE', 'TEST', 'PRODUCTION']
