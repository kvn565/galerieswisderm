# -*- coding: utf-8 -*-
"""
Génère GUIDE_CLIENT.pdf — guide de démarrage rapide pour le client.

Usage :
    python generer_guide_client.py
"""
import os
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable,
)

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'GUIDE_CLIENT.pdf')

BLEU = colors.HexColor('#0d3c8a')
BLEU_CLAIR = colors.HexColor('#e8f1ff')
GRIS_FONCE = colors.HexColor('#3a4754')
VERT = colors.HexColor('#1a6b3a')
ROUGE = colors.HexColor('#b71c1c')

styles = getSampleStyleSheet()
TITRE = ParagraphStyle('Titre', parent=styles['Title'], fontName='Helvetica-Bold',
                       fontSize=20, textColor=BLEU, spaceAfter=2, alignment=TA_CENTER)
SOUS = ParagraphStyle('Sous', parent=styles['Normal'], fontName='Helvetica',
                      fontSize=11, textColor=GRIS_FONCE, alignment=TA_CENTER, spaceAfter=10)
H2 = ParagraphStyle('H2', parent=styles['Heading2'], fontName='Helvetica-Bold',
                    fontSize=13, textColor=colors.white, backColor=BLEU,
                    borderPadding=5, spaceBefore=14, spaceAfter=6, leading=17)
P = ParagraphStyle('P', parent=styles['Normal'], fontName='Helvetica',
                   fontSize=10, leading=14.5, alignment=TA_LEFT, spaceAfter=4)
BULLET = ParagraphStyle('B', parent=P, leftIndent=14, bulletIndent=4, spaceAfter=3)
NOTE = ParagraphStyle('N', parent=P, backColor=colors.HexColor('#fff8e1'),
                      borderColor=colors.HexColor('#f0c24b'), borderWidth=0.8,
                      borderPadding=6, spaceBefore=6, spaceAfter=6, leftIndent=4)
ASTUCE = ParagraphStyle('A', parent=P, backColor=colors.HexColor('#e8f5e9'),
                        borderColor=VERT, borderWidth=0.8, borderPadding=6,
                        spaceBefore=6, spaceAfter=6, leftIndent=4)
DANGER = ParagraphStyle('D', parent=P, backColor=colors.HexColor('#fdecea'),
                        borderColor=ROUGE, borderWidth=0.8, borderPadding=6,
                        spaceBefore=6, spaceAfter=6, leftIndent=4)
CELL = ParagraphStyle('Cell', parent=P, fontSize=9.5, leading=12.5, spaceAfter=0)
CELLH = ParagraphStyle('CellH', parent=CELL, fontName='Helvetica-Bold', textColor=colors.white)

story = []

story.append(Paragraph("Guide de démarrage — Facturation", TITRE))
story.append(Paragraph("Galerie Arcade · application de gestion (facturation, devis, stock, rapports)", SOUS))
story.append(HRFlowable(width='100%', thickness=1.2, color=BLEU, spaceAfter=10))

# ── 1. Démarrer l'application ────────────────────────────────────────────
story.append(Paragraph("1. Démarrer l'application", H2))
story.append(Paragraph("• Double-cliquer sur l'icône <b>Facturation</b> sur le bureau.", BULLET))
story.append(Paragraph("• Patienter <b>5 à 30 secondes</b> : une petite fenêtre « Facturation — Application » puis l'application s'ouvre dans le navigateur (Chrome/Edge…).", BULLET))
story.append(Paragraph("• <b>Ne pas fermer la petite fenêtre de contrôle</b> : elle sert à arrêter l'application proprement (bouton « Quitter »).", BULLET))
story.append(Paragraph("• On peut continuer à travailler pendant que cette fenêtre est ouverte ; elle se réduit comme une fenêtre normale.", BULLET))
story.append(Paragraph("Aucun mot de passe n'est demandé à chaque lancement : l'application est prête automatiquement. Il faut juste patienter quelques secondes.", NOTE))

# ── 2. Se connecter ──────────────────────────────────────────────────────
story.append(Paragraph("2. Se connecter", H2))
story.append(Paragraph("Sur la page d'authentification :", P))
story.append(Paragraph("• Cochez la case <b>« Je ne suis pas un robot »</b> (obligatoire).", BULLET))
data = [
    [Paragraph('<b>Rôle</b>', CELLH), Paragraph('<b>Identifiant</b>', CELLH), Paragraph('<b>Mot de passe</b>', CELLH)],
    [Paragraph('Directeur (gestion complète)', CELL), Paragraph('directeur', CELL), Paragraph('gerant@2026', CELL)],
    [Paragraph('Administrateur (superadmin)', CELL), Paragraph('admin', CELL), Paragraph('Admin@2026', CELL)],
]
t = Table(data, colWidths=[6.4 * cm, 3.2 * cm, 3.2 * cm])
t.setStyle(TableStyle([
    ('BACKGROUND', (0, 0), (-1, 0), BLEU),
    ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, BLEU_CLAIR]),
    ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#c5d3e8')),
    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ('TOPPADDING', (0, 0), (-1, -1), 4),
    ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
]))
story.append(t)
story.append(Paragraph("Dès la première connexion, changez le mot de passe du directeur : menu en haut à droite → « Profil » → section « Changer le mot de passe ».", ASTUCE))

# ── 3. Utiliser depuis un autre PC (réseau) ──────────────────────────────
story.append(Paragraph("3. Travailler depuis un autre PC du même réseau", H2))
story.append(Paragraph("• Sur le PC qui fait tourner l'application, cliquer le bouton <b>« Autoriser réseau »</b> dans la fenêtre de contrôle, puis accepter dans la demande du pare-feu Windows.", BULLET))
story.append(Paragraph("• L'adresse affichée (ex. <b>http://192.168.1.97:8000</b>) permet d'ouvrir l'application depuis un autre PC de l'entreprise, dans le navigateur.", BULLET))
story.append(Paragraph("• Le PC qui fait tourner l'application doit rester allumé.", BULLET))

# ── 4. Sauvegarder vos données ───────────────────────────────────────────
story.append(Paragraph("4. Sauvegarder vos données (important)", H2))
story.append(Paragraph("Toutes les données (clients, factures, produits, stock…) sont dans le dossier de l'application. Pour éviter toute perte :", P))
story.append(Paragraph("• Faites régulièrement une <b>sauvegarde du dossier d'installation</b> (ou utilisez la fonction de sauvegarde de l'application si elle est disponible).", BULLET))
story.append(Paragraph("• Conservez la sauvegarde sur un <b>autre support</b> (clé USB, disque externe, service en ligne) et pas seulement sur le même PC.", BULLET))
story.append(Paragraph("Si le dossier de l'application est supprimé ou si le disque tombe en panne sans sauvegarde, les données peuvent être perdues définitivement.", DANGER))

# ── 5. En cas de problème ────────────────────────────────────────────────
story.append(Paragraph("5. En cas de problème", H2))
data = [
    [Paragraph('<b>Symptôme</b>', CELLH), Paragraph('<b>Solution</b>', CELLH)],
    [Paragraph("Page blanche ou « Ce site est inaccessible »", CELL),
     Paragraph("Fermer l'application (fenêtre de contrôle → Quitter), puis rouvrir et patienter 5 à 30 secondes.", CELL)],
    [Paragraph("« Se souvenir » / connexion refusée « Identifiants incorrects »", CELL),
     Paragraph("Vérifier la casse (majuscules/minuscules), la case anti-robot cochée, puis réessayer. Si besoin, contacter le support pour réinitialiser le mot de passe.", CELL)],
    [Paragraph("Accès impossible depuis un autre PC", CELL),
     Paragraph("Cliquer « Autoriser réseau » sur le PC principal et vérifier que les deux PC sont sur le même réseau.", CELL)],
    [Paragraph("Connexion Internet coupée", CELL),
     Paragraph("L'application fonctionne en local, même sans Internet (sauf pour l'envoi OBR des factures).", CELL)],
]
t2 = Table(data, colWidths=[6.4 * cm, 6.4 * cm])
t2.setStyle(TableStyle([
    ('BACKGROUND', (0, 0), (-1, 0), BLEU),
    ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, BLEU_CLAIR]),
    ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#c5d3e8')),
    ('VALIGN', (0, 0), (-1, -1), 'TOP'),
    ('TOPPADDING', (0, 0), (-1, -1), 4),
    ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
]))
story.append(t2)
story.append(Paragraph("En cas de problème persistant, contacter le support technique : <b>[nom / téléphone / email]</b>. Mentionner le message affiché à l'écran.", NOTE))

# ── Pied de page ─────────────────────────────────────────────────────────
def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont('Helvetica', 8)
    canvas.setFillColor(GRIS_FONCE)
    canvas.drawString(2.1 * cm, 1.1 * cm, "Facturation — Galerie Arcade · Guide de démarrage")
    canvas.drawRightString(A4[0] - 2.1 * cm, 1.1 * cm, "Page %d" % doc.page)
    canvas.restoreState()

doc = SimpleDocTemplate(OUT, pagesize=A4,
                        leftMargin=2.1 * cm, rightMargin=2.1 * cm,
                        topMargin=1.8 * cm, bottomMargin=1.8 * cm,
                        title="Guide de demarrage - Facturation",
                        author="Galerie Arcade")
doc.build(story, onFirstPage=footer, onLaterPages=footer)
print("Guide genere :", OUT)
