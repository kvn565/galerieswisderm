# -*- coding: utf-8 -*-
"""
Génère MANUEL_UTILISATEUR.pdf — manuel utilisateur complet de l'application WIBABI.

Usage :
    python generer_manuel.py
"""
import os
import datetime
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm, mm
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY
from reportlab.platypus import (
    BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer, Table, TableStyle,
    PageBreak, NextPageTemplate,
)
from reportlab.platypus.tableofcontents import TableOfContents

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'MANUEL_UTILISATEUR.pdf')

BLEU = colors.HexColor('#0d3c8a')
BLEU_CLAIR = colors.HexColor('#e8f1ff')
GRIS = colors.HexColor('#8a9aaa')
GRIS_FONCE = colors.HexColor('#3a4754')
VERT = colors.HexColor('#1a6b3a')

styles = getSampleStyleSheet()
H1 = ParagraphStyle('H1', parent=styles['Heading1'], fontName='Helvetica-Bold',
                    fontSize=16, textColor=BLEU, spaceBefore=6, spaceAfter=8,
                    leading=20)
H2 = ParagraphStyle('H2', parent=styles['Heading2'], fontName='Helvetica-Bold',
                    fontSize=12.5, textColor=BLEU, spaceBefore=10, spaceAfter=5,
                    leading=16)
H3 = ParagraphStyle('H3', parent=styles['Heading3'], fontName='Helvetica-Bold',
                    fontSize=11, textColor=GRIS_FONCE, spaceBefore=8, spaceAfter=4,
                    leading=14)
P = ParagraphStyle('P', parent=styles['Normal'], fontName='Helvetica',
                   fontSize=10, leading=14.5, alignment=TA_JUSTIFY, spaceAfter=5)
BULLET = ParagraphStyle('B', parent=P, leftIndent=14, bulletIndent=4, spaceAfter=3)
NOTE = ParagraphStyle('N', parent=P, backColor=colors.HexColor('#fff8e1'),
                      borderColor=colors.HexColor('#f0c24b'), borderWidth=0.8,
                      borderPadding=6, spaceBefore=6, spaceAfter=6, leftIndent=4)
ASTUCE = ParagraphStyle('A', parent=P, backColor=colors.HexColor('#e8f5e9'),
                        borderColor=VERT, borderWidth=0.8, borderPadding=6,
                        spaceBefore=6, spaceAfter=6, leftIndent=4)
CODE = ParagraphStyle('C', parent=P, fontName='Courier', fontSize=8.8, leading=12,
                      backColor=colors.HexColor('#f4f6f8'), borderPadding=5,
                      borderColor=colors.HexColor('#d0d6dd'), borderWidth=0.6,
                      alignment=TA_LEFT, spaceBefore=3, spaceAfter=6)
CELL = ParagraphStyle('Cell', parent=P, fontSize=9, leading=11.5, alignment=TA_LEFT,
                      spaceAfter=0)
CELLH = ParagraphStyle('CellH', parent=CELL, fontName='Helvetica-Bold',
                       textColor=colors.white)
LEGEND = ParagraphStyle('Leg', parent=P, fontSize=9, textColor=GRIS_FONCE,
                        alignment=TA_CENTER)


class ManuelDoc(BaseDocTemplate):
    """DocTemplate A4 avec en-tête / pied de page + table des matières."""

    def __init__(self, filename, **kw):
        super().__init__(filename, pagesize=A4,
                         leftMargin=2.1 * cm, rightMargin=2.1 * cm,
                         topMargin=2.4 * cm, bottomMargin=2.0 * cm, **kw)
        frame = Frame(self.leftMargin, self.bottomMargin,
                      self.width, self.height, id='normal')
        self.addPageTemplates([
            PageTemplate(id='cover', frames=frame, onPage=self._cover_page),
            PageTemplate(id='body', frames=frame, onPage=self._body_page),
        ])
        self._cover = True

    def _cover_page(self, canv, doc):
        pass

    def _body_page(self, canv, doc):
        canv.saveState()
        canv.setFont('Helvetica', 8)
        canv.setFillColor(GRIS)
        canv.drawString(2.1 * cm, doc.height + 1.55 * cm,
                        'WIBABI — Manuel utilisateur')
        canv.drawRightString(doc.width + 2.1 * cm, doc.height + 1.55 * cm,
                             'Facturation OBR')
        canv.setStrokeColor(BLEU)
        canv.setLineWidth(1)
        canv.line(2.1 * cm, doc.height + 1.35 * cm,
                  doc.width + 2.1 * cm, doc.height + 1.35 * cm)
        canv.line(2.1 * cm, 1.65 * cm, doc.width + 2.1 * cm, 1.65 * cm)
        canv.drawCentredString(doc.width / 2 + 2.1 * cm, 1.15 * cm,
                               'Page %d' % doc.page)
        canv.restoreState()

    def afterFlowable(self, flowable):
        if flowable.__class__.__name__ == 'Paragraph':
            style = flowable.style.name
            if style == 'H1':
                self.notify('TOCEntry', (0, flowable.getPlainText(), self.page))
            elif style == 'H2':
                self.notify('TOCEntry', (1, flowable.getPlainText(), self.page))


def h1(t):
    return Paragraph(t, H1)


def h2(t):
    return Paragraph(t, H2)


def h3(t):
    return Paragraph(t, H3)


def p(t):
    return Paragraph(t, P)


def b(t):
    return Paragraph(t, BULLET, bulletText='•')


def num(t):
    return Paragraph(t, BULLET, bulletText='–')


def note(t):
    return Paragraph('<b>NOTE :</b> ' + t, NOTE)


def astuce(t):
    return Paragraph('<b>ASTUCE :</b> ' + t, ASTUCE)


def code(t):
    return Paragraph(t, CODE)


def tbl(rows, col_widths=None, header=True):
    data = []
    for i, row in enumerate(rows):
        cells = []
        for cell in row:
            st = CELLH if (header and i == 0) else CELL
            cells.append(Paragraph(cell, st))
        data.append(cells)
    t = Table(data, colWidths=col_widths, repeatRows=1 if header else 0)
    style = [
        ('BACKGROUND', (0, 0), (-1, 0), BLEU),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, BLEU_CLAIR]),
        ('GRID', (0, 0), (-1, -1), 0.4, colors.HexColor('#c3ccd6')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('LEFTPADDING', (0, 0), (-1, -1), 5),
        ('RIGHTPADDING', (0, 0), (-1, -1), 5),
    ]
    t.setStyle(TableStyle(style))
    return t


def spacer(h=0.3 * cm):
    return Spacer(1, h)


story = []

# ══════════════════════════════════════════════════════════════
#  PAGE DE GARDE
# ══════════════════════════════════════════════════════════════
story.append(Spacer(1, 2.2 * cm))
story.append(Paragraph('WIBABI', ParagraphStyle(
    'Titre', parent=H1, fontSize=40, alignment=TA_CENTER,
    textColor=BLEU, spaceAfter=4, leading=46)))
story.append(Paragraph('Application de facturation OBR',
                       ParagraphStyle('SousTitre', parent=P, fontSize=16,
                                      alignment=TA_CENTER, textColor=GRIS_FONCE,
                                      spaceAfter=30, leading=20)))
story.append(Spacer(1, 1.2 * cm))
story.append(Paragraph('MANUEL UTILISATEUR',
                       ParagraphStyle('Titre2', parent=H1, fontSize=22,
                                      alignment=TA_CENTER, spaceAfter=10)))
story.append(Paragraph('Guide complet de prise en main : produits, stock, clients,<br/>'
                       'devis, facturation, rapports et administration.',
                       ParagraphStyle('SousTitre2', parent=P, fontSize=12,
                                      alignment=TA_CENTER, textColor=GRIS_FONCE,
                                      leading=17)))
story.append(Spacer(1, 2.2 * cm))
story.append(Paragraph('Société : <b>Galerie Arcade</b>',
                       ParagraphStyle('Info', parent=P, fontSize=12,
                                      alignment=TA_CENTER)))
story.append(Paragraph('Version du manuel : 1.0  ·  %s' % datetime.date.today().strftime('%d/%m/%Y'),
                       ParagraphStyle('Info2', parent=P, fontSize=11,
                                      alignment=TA_CENTER, textColor=GRIS)))
story.append(Spacer(1, 3.5 * cm))
story.append(Paragraph('Document confidentiel — destiné aux utilisateurs autorisés.',
                       ParagraphStyle('Info3', parent=P, fontSize=9,
                                      alignment=TA_CENTER, textColor=GRIS)))
story.append(NextPageTemplate('body'))
story.append(PageBreak())

# ══════════════════════════════════════════════════════════════
#  TABLE DES MATIÈRES
# ══════════════════════════════════════════════════════════════
story.append(h1('Table des matières'))
toc = TableOfContents()
toc.levelStyles = [
    ParagraphStyle('TOC0', parent=styles['Normal'], fontName='Helvetica-Bold',
                   fontSize=10.5, leading=17, textColor=BLEU),
    ParagraphStyle('TOC1', parent=styles['Normal'], fontName='Helvetica',
                   fontSize=9.5, leading=14, leftIndent=16, textColor=GRIS_FONCE),
]
story.append(toc)
story.append(PageBreak())

# ══════════════════════════════════════════════════════════════
#  1. INTRODUCTION
# ══════════════════════════════════════════════════════════════
story.append(h1('1. Introduction'))

story.append(h2('1.1 Qu’est-ce que WIBABI ?'))
story.append(p('WIBABI est une application de gestion commerciale et de facturation destinée '
               'aux entreprises burundaises. Elle permet de gérer l’ensemble de votre activité '
               '— produits, services, fournisseurs, clients, stock, devis et factures — et de '
               'transmettre automatiquement vos documents à l’administration fiscale (OBR, '
               'Office Burundais des Recettes) via son API eBMS.'))
story.append(p('L’application fonctionne dans le navigateur Internet (Google Chrome ou Microsoft '
               'Edge recommandés). Elle est fournie sous deux formes :'))
num('la version <b>source</b> (développeur / poste de développement) ;')
num('la version <b>autonome</b> (.exe) : un simple raccourci sur le bureau ouvre l’application '
    'sans installation de Python. C’est la forme la plus courante pour le PC de l’entreprise.')
story.append(spacer())

story.append(h2('1.2 Les trois modes de fonctionnement'))
story.append(p('Chaque document (produit, facture, mouvement de stock…) est enregistré dans un '
               'mode donné. Les données des trois modes sont <b>strictement séparées</b> :'))
tbl([
    ['Mode', 'Description'],
    ['HORS_LIGNE', 'Connexion OBR désactivée : travail normal, les documents restent locaux.'],
    ['TEST', 'Connexion à l’environnement d’essai de l’OBR (port 9443) pour valider votre intégration.'],
    ['PRODUCTION', 'Connexion réelle à l’OBR (port 8443) : les factures sont déclarées officiellement.'],
], col_widths=[4 * cm, 12.4 * cm])
story.append(p('Le Directeur choisit le mode actif dans la configuration de la société '
               '(section « Société »). En mode TEST, les documents comportent la mention '
               'correspondante.'))
story.append(note('En mode PRODUCTION, toute facture envoyée est officiellement enregistrée chez '
                  'l’OBR : assurez-vous d’avoir validé votre paramétrage en mode TEST avant.'))
story.append(PageBreak())

# ══════════════════════════════════════════════════════════════
#  2. DÉMARRAGE RAPIDE
# ══════════════════════════════════════════════════════════════
story.append(h1('2. Démarrage rapide'))

story.append(h2('2.1 Lancer l’application (version autonome .exe)'))
num('Double-cliquer sur l’icône <b>« Facturation »</b> du bureau (ou sur '
    '<b>Facturation.exe</b> du dossier de l’application).')
num('Une fenêtre demande le <b>mot de passe de protection</b> du code. Saisissez-le puis '
    'cliquez sur <b>Démarrer</b>. Sans ce mot de passe, l’application ne démarre pas.')
num('Après quelques secondes, la page de connexion s’ouvre automatiquement dans votre '
    'navigateur, en mode « application » (sans les barres du navigateur).')
num('Une <b>fenêtre de contrôle</b> reste affichée : elle indique les adresses d’accès et '
    'permet de quitter l’application proprement.')
story.append(note('Ne fermez pas la fenêtre de contrôle pendant que vous travaillez : elle '
                  'arrête le serveur si vous cliquez sur « Quitter ».'))

story.append(h2('2.2 Utiliser l’application sur plusieurs ordinateurs (réseau local)'))
num('Dans la fenêtre de contrôle, notez l’adresse <b>Réseau</b> (ex. http://192.168.1.97:8000).')
num('Cliquez sur <b>« Autoriser réseau »</b> pour créer la règle du pare-feu Windows '
    '(autoriser le partage).')
num('Sur chaque autre PC connecté au même réseau, ouvrez un navigateur et saisissez '
    'l’adresse réseau indiquée.')
story.append(p('Les utilisateurs distants se connectent avec leurs propres identifiants '
               '(compte Directeur ou employé), voir chapitre 3.'))
story.append(spacer())

story.append(h2('2.3 Lancer l’application (version source)'))
code('python manage.py runserver')
story.append(p('Puis ouvrez http://127.0.0.1:8000 dans le navigateur. La page d’accueil '
               'redirige vers la connexion.'))
story.append(astuce('Le mot de passe de protection n’est demandé que pour la version .exe. '
                    'Il protège le code source, pas votre session utilisateur.'))

story.append(h2('2.4 Première connexion'))
tbl([
    ['Rôle', 'Identifiant', 'Mot de passe'],
    ['Superadmin', 'admin', 'Admin@2026'],
    ['Directeur', 'directeur', 'Directeur@2026'],
], col_widths=[4.2 * cm, 4.2 * cm, 8.0 * cm])
story.append(p('Ces comptes par défaut doivent être modifiés avant toute utilisation '
               'professionnelle (voir chapitre 3).'))
story.append(PageBreak())

# ══════════════════════════════════════════════════════════════
#  3. CONNEXION ET PROFILS
# ══════════════════════════════════════════════════════════════
story.append(h1('3. Connexion et profils'))

story.append(h2('3.1 Se connecter'))
num('Saisissez votre <b>identifiant</b> (nom d’utilisateur) et votre <b>mot de passe</b>.')
num('Cochez <b>« Se souvenir de moi »</b> pour rester connecté 30 jours ; sinon la session '
    'se termine à la fermeture du navigateur.')
num('Cliquez sur <b>Se connecter</b>.')
story.append(p('Selon votre profil, vous êtes redirigé soit vers l’espace de travail '
               '(Directeur / employés), soit vers l’espace d’administration (Superadmin).'))
story.append(note('Un compte désactivé ne peut plus se connecter (« Votre compte a été '
                  'désactivé ») : contactez le Directeur.'))

story.append(h2('3.2 Les trois profils'))
tbl([
    ['Profil', 'Rôle', 'Accès'],
    ['Superadmin', 'Administrateur technique', 'Espace d’administration : utilisateurs, '
     'sauvegardes, import Excel, configuration OBR, packages. N’accède pas à l’espace de travail.'],
    ['Directeur', 'Gérant de la société', 'Tous les modules de gestion + gestion de l’équipe, '
     'configuration de la société, taux de TVA.'],
    ['Employé', 'Comptable, vendeur, magasinier, assistant…', 'Modules autorisés selon les '
     'droits accordés par le Directeur (stock, facturation, devis, rapports).'],
], col_widths=[2.6 * cm, 3.6 * cm, 10.2 * cm])

story.append(h2('3.3 Les droits des employés'))
story.append(p('Chaque employé reçoit des droits précis, activés ou non par le Directeur :'))
tbl([
    ['Domaine', 'Droits'],
    ['Stock', 'Catégories · Produits · Fournisseurs · Entrées de stock · Sorties de stock'],
    ['Facturation', 'Facturation PNB (assujetti TVA) · Facturation FDNB (non assujetti) · '
     'Facturation particuliers'],
    ['Documents', 'Devis (proforma) · Rapports'],
], col_widths=[3.2 * cm, 13.2 * cm])
story.append(p('Le Directeur dispose de tous les droits par défaut. Un utilisateur sans le '
               'droit requis voit simplement le menu ou la page inaccessible.'))

story.append(h2('3.4 Se déconnecter et historique'))
num('Cliquez sur votre nom (menu du haut) puis <b>Se déconnecter</b>.')
num('Chaque connexion et déconnexion est enregistrée (date, heure, adresse IP, durée) et '
    'consultable dans votre profil.')
story.append(PageBreak())

# ══════════════════════════════════════════════════════════════
#  4. GESTION DE L’ÉQUIPE (DIRECTEUR)
# ══════════════════════════════════════════════════════════════
story.append(h1('4. Gestion de l’équipe'))

story.append(h2('4.1 Créer un employé'))
num('Menu <b>Équipe</b> puis <b>Ajouter un utilisateur</b>.')
num('Renseignez le <b>nom, post-nom, prénom</b>, un <b>identifiant</b> et un <b>mot de passe</b>.')
num('Choisissez le <b>poste</b> : Comptable, Vendeur, Magasinier, Assistant, Autre '
    '(seul le Directeur porte le poste « Directeur »).')
num('Cochez les <b>droits</b> souhaités (stock, facturation PNB/FDNB/particuliers, devis, rapports).')
num('Enregistrez : l’employé peut dès lors se connecter.')

story.append(h2('4.2 Modifier, désactiver, réinitialiser'))
num('Modifier un employé : changez ses informations et ses droits à tout moment.')
num('Désactiver un compte : l’employé ne peut plus se connecter (son historique est conservé).')
num('Réinitialiser le mot de passe : permet à l’employé de se reconnecter après un oubli.')
story.append(note('Le Directeur ne peut ni créer un autre Directeur, ni modifier un compte '
                  'Superadmin. Seul le Superadmin gère ces comptes.'))

# ══════════════════════════════════════════════════════════════
#  5. SOCIÉTÉ ET CONFIGURATION
# ══════════════════════════════════════════════════════════════
story.append(h1('5. Société et configuration'))

story.append(h2('5.1 Coordonnées et identité'))
num('Menu <b>Société</b> : renseignez le nom, le <b>NIF</b> (unique), le registre de commerce, '
    'la boîte postale, le téléphone et l’e-mail.')
num('Adresse complète : province, commune, quartier, avenue, numéro.')
num('<b>Centre fiscal</b> : DGC, DMC, DPMC, Société privée ou Service des unités.')
num('<b>Logo</b> de l’entreprise et <b>en-tête de facture</b> (image 800×250 px).')
num('<b>Pied de page des factures</b> : mentions légales, RIB… affichés sur chaque document.')

story.append(h2('5.2 Taxes et assujettissements'))
story.append(p('Cochez les assujettissements correspondant à votre activité :'))
num('<b>TVA</b> (assujetti TVA) → facturation de type PNB.');
num('<b>Taxe de consommation (TC)</b> ;')
num('<b>Prélèvement forfaitaire libératoire (PFL)</b>.')
story.append(p('Une société non assujettie à la TVA émet des factures <b>FDNB</b> (non '
               'assujetties) au taux de 0 %.'))

story.append(h2('5.3 Envoi d’e-mails (SMTP Gmail)'))
num('Renseignez <b>SMTP email</b> (votre adresse Gmail) et le <b>mot de passe d’application</b> '
    '(16 caractères générés depuis votre compte Google).')
num('Cette configuration permet l’envoi des devis par e-mail directement depuis l’application.')

story.append(h2('5.4 Intégration OBR (eBMS)'))
num('Cochez <b>« Activer l’intégration OBR »</b>.')
num('Mode : <b>Test</b> (port 9443) ou <b>Production</b> (port 8443).')
num('Identifiants API : <b>nom d’utilisateur</b>, <b>mot de passe</b> et <b>System ID</b> '
    'fournis par l’OBR.')
num('<b>Numéro de départ</b> des factures : premier numéro de la séquence (par défaut 1).')
story.append(p('Le mode actif découle directement de ces réglages : HORS_LIGNE si l’intégration '
               'est désactivée, sinon TEST ou PRODUCTION.'))
story.append(PageBreak())

# ══════════════════════════════════════════════════════════════
#  6. CATALOGUE : CATÉGORIES, TVA, FOURNISSEURS, PRODUITS, SERVICES
# ══════════════════════════════════════════════════════════════
story.append(h1('6. Catalogue'))

story.append(h2('6.1 Catégories de produits'))
num('Menu <b>Catégories</b> : créez vos familles de produits (ex. « PACKAGES », « Boissons »…).')
num('Chaque catégorie comporte un nom et une description facultative.')

story.append(h2('6.2 Taux de TVA'))
num('Menu <b>Taux</b> (réservé au Directeur) : définissez vos taux (ex. 18.000 %, 16.667 %, '
    '5.500 %, 0 %).')
num('Un taux peut être marqué <b>par défaut</b>.')
story.append(p('Si la société n’est pas assujettie à la TVA, seuls le taux 0 % et les factures '
               'non assujetties sont proposés.'))

story.append(h2('6.3 Fournisseurs'))
num('Menu <b>Fournisseurs</b> : enregistrez le nom, l’adresse et le téléphone de chaque '
    'fournisseur. Ils sont utilisés lors des entrées de stock.')

story.append(h2('6.4 Produits'))
num('Menu <b>Produits</b> puis <b>Ajouter</b>.')
num('Choisissez la <b>catégorie</b>, saisissez le <b>code</b> (ex. PROD-001) et la '
    '<b>désignation</b>.')
num('Unité (kg, litre, pièce, carton…), <b>prix de vente HT</b> et <b>devise</b> '
    '(BIF, USD, EUR).')
num('Taux de TVA applicable et <b>origine</b> : Produit local ou Produit importé.')
num('Statut : <b>Actif</b>, <b>Inactif</b> ou <b>Brouillon</b>.')
story.append(h3('Produits importés et OBR'))
story.append(p('Pour un produit importé, l’OBR exige des informations complémentaires :'))
num('la <b>référence DMC</b> (déclaration de mise en consommation) ;')
num('la <b>rubrique tarifaire</b> (code douanier) ;')
num('le <b>nombre de pièces par paquet</b> et une <b>description du paquet</b> '
    '(ex. « carton de 12 »).')
story.append(p('L’application peut interroger l’API OBR pour importer les références DMC '
               'disponibles.'))

story.append(h2('6.5 Services'))
num('Menu <b>Services</b> : créez vos prestations (désignation, prix de vente HT, taux de TVA, '
    'statut Actif/Inactif).')
story.append(p('Produits et services sont ensuite utilisés dans les devis et les factures. '
               'Seuls les produits ont un impact sur le stock.'))
story.append(PageBreak())

# ══════════════════════════════════════════════════════════════
#  7. STOCK
# ══════════════════════════════════════════════════════════════
story.append(h1('7. Gestion du stock'))

story.append(h2('7.1 Entrées de stock'))
num('Menu <b>Stock → Entrées</b> puis <b>Nouvelle entrée</b>.')
num('Choisissez le <b>type d’entrée</b> :')
tbl([
    ['Code', 'Type'],
    ['EN', 'Entrée normale (achat)'],
    ['ER', 'Entrée retour (retour client)'],
    ['EI', 'Inventaire'],
    ['EAJ', 'Ajustement'],
    ['ET', 'Transfert'],
    ['EA', 'Autres'],
], col_widths=[3.4 * cm, 13.0 * cm])
num('Sélectionnez le <b>produit</b>, le <b>fournisseur</b>, la <b>quantité</b>, le '
    '<b>prix de revient</b> et la <b>date</b> d’entrée.')
num('Le <b>prix de vente actuel</b> (TTC) est repris du produit, ajustable à la saisie.')
num('Enregistrez : le stock disponible du produit augmente immédiatement.')

story.append(h2('7.2 Sorties de stock'))
num('Menu <b>Stock → Sorties</b> puis <b>Nouvelle sortie</b>.')
num('Choisissez le <b>type de sortie</b> :')
tbl([
    ['Code', 'Type'],
    ['SN', 'Sortie normale / vente'],
    ['SP', 'Perte'],
    ['SV', 'Vol'],
    ['SD', 'Désuétude'],
    ['SC', 'Casse'],
    ['SAJ', 'Ajustement'],
    ['ST', 'Transfert'],
    ['SAU', 'Autres'],
], col_widths=[3.4 * cm, 13.0 * cm])
num('Sélectionnez l’<b>entrée</b> concernée (le stock est suivi par lot), la <b>quantité</b> '
    'et le <b>prix</b>.')
num('Enregistrez : le stock disponible diminue. Une sortie ne peut pas dépasser la quantité '
    'disponible sur l’entrée choisie.')

story.append(h2('7.3 Stock disponible et envoi OBR'))
num('La fiche produit affiche le <b>stock disponible</b> (entrées valides − sorties).')
num('Chaque entrée et sortie peut être transmise à l’OBR (statut En attente → Envoyé / '
    'Échec / Non concerné).')
story.append(astuce('Les factures (FN) diminuent automatiquement le stock ; les avoirs (FA) '
                    'le réaugmentent. Vous n’avez pas à ressaisir ces mouvements.'))

# ══════════════════════════════════════════════════════════════
#  8. CLIENTS
# ══════════════════════════════════════════════════════════════
story.append(h1('8. Clients'))

story.append(h2('8.1 Types de clients'))
story.append(p('Trois types sont créés automatiquement lors de l’installation : '
               '<b>Particulier</b>, <b>Société locale</b> et <b>Société étrangère</b>. '
               'Vous pouvez en ajouter d’autres.'))

story.append(h2('8.2 Créer un client'))
num('Menu <b>Clients</b> puis <b>Ajouter</b>.')
num('Nom / raison sociale, <b>NIF</b>, type de client, téléphone, e-mail, adresse complète.')
num('Cochez <b>Assujetti TVA</b> si le client l’est.')
num('Indiquez le <b>package détenu</b> (forfait en cours, voir chapitre 12 — Packages).')
story.append(p('Le NIF peut être <b>vérifié auprès de l’OBR</b> (bouton de vérification TIN) : '
               'la fiche conserve alors le nom officiel et la date de vérification.'))

story.append(h2('8.3 Modifier / consulter un client'))
num('Depuis la liste, cliquez sur un client pour voir ses devis et factures.')
num('Vous pouvez modifier ses coordonnées, son type ou son package à tout moment.')
story.append(PageBreak())

# ══════════════════════════════════════════════════════════════
#  9. DEVIS / PROFORMA
# ══════════════════════════════════════════════════════════════
story.append(h1('9. Devis / Proforma'))

story.append(h2('9.1 Créer un devis'))
num('Menu <b>Devis</b> puis <b>Nouveau devis</b>.')
num('Choisissez le <b>client</b> (créez-le au besoin), la <b>devise</b> (BIF/USD/EUR) et la '
    '<b>date</b>. La date de validité est fixée à 30 jours par défaut.')
num('Ajoutez des <b>lignes</b> : produit ou service, quantité, prix, éventuellement une '
    '<b>réduction</b> (%).')
num('Les totaux (HT, TVA, TTC) sont calculés automatiquement. Une TVA s’applique si la société '
    'est assujettie et si l’option « appliquer TVA » est cochée.')
num('Enregistrez : le devis reçoit son numéro automatique <b>PROFORMA/n/année</b>.')

story.append(h2('9.2 Cycle de vie d’un devis'))
tbl([
    ['Statut', 'Signification'],
    ['Brouillon', 'En cours de rédaction, non envoyé.'],
    ['En attente', 'Transmis au client, en attente de décision.'],
    ['Validé', 'Accepté par le client (peut être transformé en facture).'],
    ['Refusé', 'Rejeté par le client.'],
    ['Expiré', 'Date de validité dépassée.'],
    ['Transformé', 'Converti en facture.'],
], col_widths=[4.2 * cm, 12.2 * cm])

story.append(h2('9.3 Imprimer et envoyer'))
num('Imprimez le devis en <b>PDF</b> (impression A4) en un clic.')
num('Envoyez-le par <b>e-mail</b> : le PDF est joint et l’e-mail envoyé via votre compte SMTP.')
num('Partagez le <b>lien public</b> (adresse unique) pour que le client consulte son devis '
    'dans son navigateur.')

story.append(h2('9.4 Valider et transformer en facture'))
num('Un devis <b>Validé</b> et non expiré peut être <b>transformé en facture</b> : les lignes, '
    'le client, la devise et les montants sont repris automatiquement.')
num('Le devis passe alors au statut <b>Transformé</b>.')
story.append(note('Un devis transformé ne peut plus être supprimé. Seuls les devis Brouillon, '
                  'En attente, Refusé ou Expiré sont supprimables.'))

story.append(h2('9.5 Packages et options sur un devis'))
story.append(p('L’application gère des <b>forfaits (packages)</b> : par exemple « 1S Factor + '
               '1S Hydro ». Chaque option a un prix HT et peut contenir plusieurs lignes de '
               'produits. Certaines options sont des <b>upgrades</b> : leur prix est calculé '
               'comme la différence entre le package supérieur et le package déjà détenu par le '
               'client.'))
num('Sélectionnez une <b>option de package</b> dans le devis : la ligne produit et sa '
    'réduction apparaissent automatiquement.')
num('Après paiement, le <b>package du client</b> est mis à jour vers le niveau le plus élevé '
    'acheté (mécanisme d’upgrade).')
story.append(PageBreak())

# ══════════════════════════════════════════════════════════════
#  10. FACTURATION
# ══════════════════════════════════════════════════════════════
story.append(h1('10. Facturation'))

story.append(h2('10.1 Créer une facture'))
num('Menu <b>Facturation</b>. Choisissez le type de client pour ouvrir le formulaire adapté :')
num('type <b>PNB</b> (assujetti à la TVA) ;')
num('type <b>FDNB</b> (non assujetti) ;')
num('type <b>Particulier</b>.')
num('Sélectionnez le <b>client</b>, la <b>devise</b>, le <b>mode de paiement</b> et la date.')
num('Ajoutez les <b>lignes</b> (produits/services) : la quantité, le prix et le taux de TVA '
    'sont repris, ajustables.')
num('Le <b>total TTC</b>, le <b>montant en lettres</b> (en français) et le <b>QR code fiscal</b> '
    'sont générés automatiquement.')

story.append(h2('10.2 Règles de TVA'))
num('Société assujettie : le taux du produit ou du service est appliqué.')
num('Société non assujettie : taux 0 % (facture FDNB).')
num('Tous les montants sont <b>tronqués à 3 décimales</b> conformément à l’OBR.')

story.append(h2('10.3 Modes de paiement'))
tbl([
    ['Mode', 'Description'],
    ['Caisse', 'Paiement en espèces au comptoir.'],
    ['Banque', 'Virement ou remise en banque.'],
    ['Crédit', 'Vente à crédit (paiement ultérieur).'],
    ['Autres', 'Autre moyen de paiement.'],
], col_widths=[3.4 * cm, 13.0 * cm])

story.append(h2('10.4 Impression'))
num('<b>Impression A4</b> : facture complète au format page entière, prête à imprimer.')
num('<b>Impression POS</b> (ticket) : format compact pour imprimante de caisse.')
story.append(p('Le document comporte l’en-tête (logo), le pied de page configuré, le montant '
               'en toutes lettres et le QR code fiscal.'))

story.append(h2('10.5 Envoi à l’OBR'))
num('À l’enregistrement, la facture part dans la <b>file d’envoi OBR</b> (statut En attente).')
num('L’application transmet automatiquement la facture à l’API (avec relances en cas d’échec).')
num('En cas de succès, la facture reçoit le <b>numéro d’enregistrement OBR</b>, sa date, la '
    'signature électronique et le QR code officiel.')
num('En cas d’échec, elle reste en attente et peut être <b>renvoyée manuellement</b>.')
story.append(note('Tant qu’une facture est « En attente » à l’OBR, elle <b>expire après 2 '
                  'heures</b> et ne bloque pas la création de nouvelles factures (nettoyage '
                  'automatique).'))

story.append(h2('10.6 Avoirs (notes de crédit)'))
num('Depuis une facture, créez un <b>avoir (FA)</b> en indiquant le <b>motif</b> (retour, '
    'erreur, annulation…).')
num('Sélectionnez les lignes à rembourser (quantités limitées au retournable).')
num('L’avoir <b>réaugmente le stock</b> et est transmis à l’OBR comme document d’annulation.')

story.append(h2('10.7 Annulation et impact sur le stock'))
tbl([
    ['Document', 'Effet sur le stock'],
    ['Facture FN', 'Diminue le stock (sortie de vente) à la validation.'],
    ['Avoir FA', 'Augmente le stock (entrée de retour).'],
    ['Annulation d’avoir', 'Crée une sortie « retour d’avoir » pour solder le mouvement.'],
], col_widths=[5.0 * cm, 11.4 * cm])
story.append(p('La suppression d’une facture en cours nettoie automatiquement les mouvements de '
               'stock qui y sont liés.'))

story.append(h2('10.8 Statuts OBR d’une facture'))
tbl([
    ['Statut', 'Signification'],
    ['En attente', 'Facture créée, en file d’envoi vers l’OBR.'],
    ['Envoyé', 'Enregistrée officiellement (numéro + QR code + signature).'],
    ['Échec', 'L’envoi a échoué, relance possible.'],
    ['Annulé', 'Document annulé auprès de l’OBR.'],
], col_widths=[3.6 * cm, 12.8 * cm])
story.append(PageBreak())

# ══════════════════════════════════════════════════════════════
#  11. RAPPORTS
# ══════════════════════════════════════════════════════════════
story.append(h1('11. Rapports'))

story.append(h2('11.1 Les cinq rapports disponibles'))
tbl([
    ['Rapport', 'Contenu'],
    ['Entrées / Achats', 'Toutes les entrées de stock de la période (achats, retours…).'],
    ['Sorties / Ventes', 'Toutes les sorties de stock de la période (ventes, pertes…).'],
    ['Stock actuel', 'État des stocks : produit, quantité disponible, valeur.'],
    ['Facturation', 'Chiffre d’affaires et factures émises sur la période.'],
    ['Coût du stock vendu', 'Coût des marchandises vendues (coût de revient).'],
], col_widths=[4.6 * cm, 11.8 * cm])

story.append(h2('11.2 Utiliser les rapports'))
num('Menu <b>Rapports</b>, choisissez le type de rapport.')
num('Filtrez par <b>période</b> (date de début / date de fin).')
num('Générez le rapport, puis exportez-le au format <b>PDF</b> ou <b>Excel</b>.')
story.append(p('L’accès aux rapports nécessite le droit « Rapports » (activé par défaut pour '
               'le Directeur).'))
story.append(PageBreak())

# ══════════════════════════════════════════════════════════════
#  12. ESPACE SUPERADMIN
# ══════════════════════════════════════════════════════════════
story.append(h1('12. Espace Superadmin'))

story.append(h2('12.1 Tableau de bord'))
story.append(p('Le tableau de bord d’administration présente les indicateurs clés : chiffre '
               'd’affaires, volume de facturation, entrées/sorties, état des stocks.'))

story.append(h2('12.2 Utilisateurs'))
num('Créez, modifiez et supprimez les comptes <b>Superadmin</b>.')
num('Créez le compte <b>Directeur</b> de la société (poste « Directeur »).')

story.append(h2('12.3 Sauvegardes'))
num('Générez une <b>sauvegarde complète</b> ou <b>partielle</b> des données (format JSON).')
num('Chaque sauvegarde est enregistrée avec sa date, son auteur, sa taille et son statut.')
story.append(astuce('Effectuez une sauvegarde régulière (par exemple en fin de semaine) et '
                    'conservez les fichiers sur un support externe.'))

story.append(h2('12.4 Import de factures depuis Excel'))
num('Préparez un fichier Excel avec les colonnes attendues (client, numéro, date, montants…).')
num('Importez-le : les factures sont créées en masse dans l’application.')

story.append(h2('12.5 Suivi du stock global'))
story.append(p('Vue consolidée des stocks de tous les produits et de leurs mouvements, '
               'indépendamment du détail par lot.'))

story.append(h2('12.6 Réinitialisation'))
story.append(p('Fonction de réinitialisation pour repartir d’une base propre '
               '(à n’utiliser qu’après sauvegarde).'))
story.append(PageBreak())

# ══════════════════════════════════════════════════════════════
#  13. BONNES PRATIQUES ET DÉPANNAGE
# ══════════════════════════════════════════════════════════════
story.append(h1('13. Bonnes pratiques et dépannage'))

story.append(h2('13.1 Bonnes pratiques'))
num('Changez les mots de passe par défaut dès la première utilisation.')
num('Faites une <b>sauvegarde régulière</b> des données (Superadmin → Sauvegardes).')
num('Validez tout le paramétrage en mode <b>TEST</b> avant de passer en PRODUCTION.')
num('Conservez le <b>mot de passe de protection</b> du code dans un endroit sûr : il ne peut '
    'pas être récupéré s’il est perdu.')
num('Fermez l’application avec le bouton <b>Quitter</b> de la fenêtre de contrôle, '
    'pas en tuant le processus.')

story.append(h2('13.2 Dépannage'))
tbl([
    ['Symptôme', 'Solution'],
    ['L’application ne démarre pas', 'Vérifiez le fichier logs/erreur.log à côté de l’exe.'],
    ['Mot de passe de protection incorrect', 'Saisissez exactement le mot de passe communiqué '
     'par le propriétaire ; sans lui, le démarrage est refusé.'],
    ['Page qui ne répond plus (port occupé)', 'Le port 8000 est utilisé : l’application prend '
     'automatiquement le port libre suivant.'],
    ['PDF des factures absents / vides', 'Le dossier GTK (GTK3-Runtime) doit être présent à '
     'côté de l’exe (fourni dans dist/).'],
    ['Impossible d’envoyer un devis par e-mail', 'Vérifiez la configuration SMTP (mot de passe '
     'd’application Gmail à 16 caractères).'],
    ['« Compte désactivé » à la connexion', 'Le Directeur doit réactiver le compte de l’employé.'],
    ['Connexion à l’OBR en échec', 'Vérifiez les identifiants API, le System ID et le mode '
     '(test/production) dans la configuration de la société.'],
    ['Facture « En attente » depuis longtemps', 'Elle est renvoyée automatiquement ; un renvoi '
     'manuel est aussi disponible depuis la liste des factures.'],
], col_widths=[5.4 * cm, 11.0 * cm])
story.append(PageBreak())

# ══════════════════════════════════════════════════════════════
#  14. ANNEXES
# ══════════════════════════════════════════════════════════════
story.append(h1('14. Annexes'))

story.append(h2('14.1 Comptes par défaut'))
tbl([
    ['Rôle', 'Identifiant', 'Mot de passe initial'],
    ['Superadmin', 'admin', 'Admin@2026'],
    ['Directeur', 'directeur', 'Directeur@2026'],
], col_widths=[4.2 * cm, 4.2 * cm, 8.0 * cm])

story.append(h2('14.2 Chemins et fichiers utiles'))
tbl([
    ['Élément', 'Emplacement'],
    ['Application autonome', 'dist/ (copier tout le dossier sur le PC cible)'],
    ['Raccourci bureau', '« Facturation » (créé lors de la construction)'],
    ['Base de données', 'db.sqlite3 (à côté de l’exe)'],
    ['Journaux', 'logs/erreur.log, logs/app.log'],
    ['Médias (logos, QR codes)', 'media/'],
    ['Code protégé (chiffré)', 'build_code/*.enc (illisible sans mot de passe)'],
], col_widths=[5.4 * cm, 11.0 * cm])

story.append(spacer(0.5 * cm))
story.append(Paragraph('Fin du manuel — WIBABI · Facturation OBR · Galerie Arcade', LEGEND))


def main():
    doc = ManuelDoc(OUT)
    doc.multiBuild(story)
    print('Manuel généré : %s' % OUT)


if __name__ == '__main__':
    main()
