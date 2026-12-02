"""Génère des factures PDF fictives pour tester et démontrer l'outil.

Les mises en page varient volontairement (comme dans la vraie vie),
et quelques cas pièges sont inclus :
- une facture d'auto-entrepreneur sans TVA (art. 293 B),
- une facture à 5,5 %,
- une facture avec une erreur de total,
- un doublon,
- une facture scannée (PDF image, sans texte).

Les valeurs attendues sont écrites dans factures_demo/attendu.json
pour mesurer la précision de l'extraction (voir scripts/evaluer.py).

Usage : python scripts/generer_factures_demo.py
"""

from __future__ import annotations

import json
import random
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image, ImageFilter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

SORTIE = Path(__file__).resolve().parent.parent / "factures_demo"
W, H = A4


def eur(x: float) -> str:
    return f"{x:,.2f} €".replace(",", " ").replace(".", ",")


def date_fr(iso: str) -> str:
    a, m, j = iso.split("-")
    return f"{j}/{m}/{a}"


FACTURES = [
    {
        "fichier": "2026-10_ImprimerieDuCanal_F2026-0412.pdf",
        "style": "classique",
        "fournisseur": "Imprimerie du Canal SARL",
        "siret": "81245367900027",
        "adresse": "14 quai de Jemmapes, 75010 Paris",
        "numero_facture": "F2026-0412",
        "date_facture": "2026-10-03",
        "date_echeance": "2026-11-02",
        "lignes": [("Flyers A5 recto-verso (x2000)", 1, 186.00), ("Cartes de visite (x500)", 2, 42.50)],
        "taux_tva": 20.0,
    },
    {
        "fichier": "facture_hebergement_nuagebleu_oct.pdf",
        "style": "moderne",
        "fournisseur": "NuageBleu Hosting SAS",
        "siret": "90213478500019",
        "adresse": "3 rue des Serveurs, 69007 Lyon",
        "numero_facture": "NB-2026-10-88431",
        "date_facture": "2026-10-01",
        "date_echeance": "2026-10-15",
        "lignes": [("Serveur VPS M - octobre 2026", 1, 24.90), ("Sauvegarde externalisée 100 Go", 1, 6.00),
                   ("Nom de domaine .fr (1 an)", 1, 9.99)],
        "taux_tva": 20.0,
    },
    {
        "fichier": "Facture_Marie_Lefort_graphisme.pdf",
        "style": "minimal",
        "fournisseur": "Marie Lefort - Graphiste",
        "siret": "88412375600014",
        "adresse": "22 avenue Jean Jaurès, 33000 Bordeaux",
        "numero_facture": "2026-031",
        "date_facture": "2026-10-12",
        "date_echeance": "2026-11-11",
        "lignes": [("Création logo + charte graphique", 1, 650.00), ("Déclinaison réseaux sociaux", 1, 150.00)],
        "taux_tva": 0.0,
        "mention_293b": True,
    },
    {
        "fichier": "FAC_EpicerieVerte_10-2026.pdf",
        "style": "classique",
        "fournisseur": "L'Épicerie Verte",
        "siret": "75398214600031",
        "adresse": "8 place du Marché, 59000 Lille",
        "numero_facture": "EV-10-2026-117",
        "date_facture": "2026-10-18",
        "date_echeance": None,
        "lignes": [("Plateaux repas séminaire", 12, 14.50), ("Jus de fruits bio 1L", 6, 3.20)],
        "taux_tva": 5.5,
    },
    {
        # Piège : le total TTC imprimé est faux (erreur du fournisseur).
        "fichier": "facture-transports-rapides-TR7781.pdf",
        "style": "moderne",
        "fournisseur": "Transports Rapides du Sud",
        "siret": "52187634900045",
        "adresse": "ZI des Milles, 13290 Aix-en-Provence",
        "numero_facture": "TR7781",
        "date_facture": "2026-10-21",
        "date_echeance": "2026-11-20",
        "lignes": [("Livraison palette Aix > Marseille", 3, 85.00), ("Supplément hayon", 1, 25.00)],
        "taux_tva": 20.0,
        "ttc_errone": 346.00,  # au lieu de 336,00
    },
    {
        # Piège : doublon de la première facture, renommé différemment.
        "fichier": "scan_facture_imprimerie_copie.pdf",
        "style": "classique",
        "copie_de": "2026-10_ImprimerieDuCanal_F2026-0412.pdf",
    },
    {
        "fichier": "facture_scannee_garage_martin.pdf",
        "style": "minimal",
        "scanne": True,
        "fournisseur": "Garage Martin & Fils",
        "siret": "43128796500012",
        "adresse": "112 route de Nantes, 44800 Saint-Herblain",
        "numero_facture": "GM-5521",
        "date_facture": "2026-10-25",
        "date_echeance": "2026-10-25",
        "lignes": [("Révision complète utilitaire", 1, 289.00), ("Plaquettes de frein AV", 1, 96.50),
                   ("Main d'oeuvre (h)", 2, 62.00)],
        "taux_tva": 20.0,
    },
    {
        "fichier": "invoice_cowork_lesateliers_nov.pdf",
        "style": "moderne",
        "fournisseur": "Les Ateliers Coworking",
        "siret": "84726193500022",
        "adresse": "5 rue de la République, 67000 Strasbourg",
        "numero_facture": "LAC-2026-1103",
        "date_facture": "2026-11-03",
        "date_echeance": "2026-11-10",
        "lignes": [("Poste nomade - novembre 2026", 1, 180.00), ("Salle de réunion (demi-journée)", 2, 45.00)],
        "taux_tva": 20.0,
    },
]


def totaux(f: dict) -> tuple[float, float, float]:
    ht = round(sum(q * pu for _, q, pu in f["lignes"]), 2)
    tva = round(ht * f["taux_tva"] / 100, 2)
    return ht, tva, round(ht + tva, 2)


def dessiner(c: canvas.Canvas, f: dict) -> None:
    style = f["style"]
    ht, tva, ttc = totaux(f)
    ttc_affiche = f.get("ttc_errone", ttc)

    if style == "moderne":
        c.setFillColor(colors.HexColor("#1F3A5F"))
        c.rect(0, H - 45 * mm, W, 45 * mm, fill=1, stroke=0)
        c.setFillColor(colors.white)
        c.setFont("Helvetica-Bold", 20)
        c.drawString(20 * mm, H - 22 * mm, f["fournisseur"])
        c.setFont("Helvetica", 9)
        c.drawString(20 * mm, H - 30 * mm, f["adresse"])
        c.drawString(20 * mm, H - 36 * mm, f"SIRET {f['siret']}")
        c.setFont("Helvetica-Bold", 22)
        c.drawRightString(W - 20 * mm, H - 36 * mm, "FACTURE")
        c.setFillColor(colors.black)
        y = H - 60 * mm
        c.setFont("Helvetica", 10)
        c.drawString(20 * mm, y, f"Référence : {f['numero_facture']}")
        c.drawString(20 * mm, y - 6 * mm, f"Émise le {date_fr(f['date_facture'])}")
        if f["date_echeance"]:
            c.drawString(20 * mm, y - 12 * mm, f"À régler avant le {date_fr(f['date_echeance'])}")
    elif style == "minimal":
        c.setFont("Helvetica-Bold", 14)
        c.drawString(20 * mm, H - 25 * mm, f["fournisseur"])
        c.setFont("Helvetica", 9)
        c.drawString(20 * mm, H - 31 * mm, f["adresse"])
        c.drawString(20 * mm, H - 36 * mm, f"SIREN : {f['siret'][:9]}  -  SIRET : {f['siret']}")
        c.setFont("Helvetica-Bold", 12)
        c.drawString(20 * mm, H - 52 * mm, f"Facture n° {f['numero_facture']}")
        c.setFont("Helvetica", 10)
        c.drawString(20 * mm, H - 58 * mm, f"Date : {date_fr(f['date_facture'])}")
        if f["date_echeance"]:
            c.drawString(20 * mm, H - 64 * mm, f"Échéance : {date_fr(f['date_echeance'])}")
        y = H - 60 * mm
    else:  # classique
        c.setFont("Helvetica-Bold", 16)
        c.drawString(20 * mm, H - 25 * mm, f["fournisseur"].upper())
        c.setFont("Helvetica", 9)
        c.drawString(20 * mm, H - 31 * mm, f["adresse"])
        c.drawString(20 * mm, H - 36 * mm, f"N° SIRET : {f['siret']}")
        c.setFont("Helvetica-Bold", 22)
        c.drawRightString(W - 20 * mm, H - 25 * mm, "FACTURE")
        c.setFont("Helvetica", 10)
        c.drawRightString(W - 20 * mm, H - 33 * mm, f"N° {f['numero_facture']}")
        c.drawRightString(W - 20 * mm, H - 39 * mm, f"Le {date_fr(f['date_facture'])}")
        c.setFont("Helvetica", 10)
        c.drawString(120 * mm, H - 55 * mm, "Client :")
        c.drawString(120 * mm, H - 61 * mm, "Société Exemple SAS")
        c.drawString(120 * mm, H - 67 * mm, "10 rue de la Paix, 75002 Paris")
        y = H - 60 * mm

    # Tableau des lignes
    y = H - 90 * mm
    c.setFont("Helvetica-Bold", 10)
    c.line(20 * mm, y + 5 * mm, W - 20 * mm, y + 5 * mm)
    c.drawString(20 * mm, y, "Désignation")
    c.drawRightString(130 * mm, y, "Qté")
    c.drawRightString(160 * mm, y, "P.U. HT")
    c.drawRightString(W - 20 * mm, y, "Total HT")
    c.line(20 * mm, y - 3 * mm, W - 20 * mm, y - 3 * mm)
    c.setFont("Helvetica", 10)
    for designation, q, pu in f["lignes"]:
        y -= 9 * mm
        c.drawString(20 * mm, y, designation)
        c.drawRightString(130 * mm, y, str(q))
        c.drawRightString(160 * mm, y, eur(pu))
        c.drawRightString(W - 20 * mm, y, eur(q * pu))

    # Totaux
    y -= 15 * mm
    c.line(120 * mm, y + 6 * mm, W - 20 * mm, y + 6 * mm)
    lignes_totaux = [("Total HT", eur(ht))]
    if f.get("mention_293b"):
        lignes_totaux.append(("TVA", "—"))
    else:
        lignes_totaux.append((f"TVA {str(f['taux_tva']).replace('.0', '').replace('.', ',')} %", eur(tva)))
    lignes_totaux.append(("NET À PAYER" if style != "moderne" else "Total TTC", eur(ttc_affiche)))
    for i, (lib, val) in enumerate(lignes_totaux):
        c.setFont("Helvetica-Bold" if i == len(lignes_totaux) - 1 else "Helvetica", 11)
        c.drawString(120 * mm, y, lib)
        c.drawRightString(W - 20 * mm, y, val)
        y -= 7 * mm

    c.setFont("Helvetica-Oblique", 8)
    pied = 25 * mm
    if f.get("mention_293b"):
        c.drawString(20 * mm, pied + 6 * mm, "TVA non applicable, art. 293 B du CGI")
    c.drawString(20 * mm, pied, "Pénalités de retard : 3 fois le taux d'intérêt légal. Indemnité forfaitaire de recouvrement : 40 €.")
    c.drawString(20 * mm, pied - 5 * mm, "Document fictif généré pour démonstration.")


def simuler_scan(chemin: Path) -> None:
    """Transforme un PDF texte en PDF image légèrement penché et flou."""
    page = pdfium.PdfDocument(str(chemin))[0]
    img = page.render(scale=150 / 72).to_pil().convert("L")
    img = img.rotate(random.uniform(-1.2, 1.2), expand=False, fillcolor=255, resample=Image.BICUBIC)
    img = img.filter(ImageFilter.GaussianBlur(0.6))
    img.save(chemin, "PDF", resolution=150)


def main() -> None:
    random.seed(42)
    SORTIE.mkdir(exist_ok=True)
    par_nom = {f["fichier"]: f for f in FACTURES}
    attendu = {}

    for f in FACTURES:
        if "copie_de" in f:
            f = {**par_nom[f["copie_de"]], "fichier": f["fichier"]}
        chemin = SORTIE / f["fichier"]
        c = canvas.Canvas(str(chemin), pagesize=A4)
        dessiner(c, f)
        c.save()
        if f.get("scanne"):
            simuler_scan(chemin)

        ht, tva, ttc = totaux(f)
        attendu[f["fichier"]] = {
            "fournisseur": f["fournisseur"],
            "siret": f["siret"],
            "numero_facture": f["numero_facture"],
            "date_facture": f["date_facture"],
            "date_echeance": f["date_echeance"],
            "montant_ht": ht,
            "montant_tva": tva,
            "montant_ttc": f.get("ttc_errone", ttc),  # ce qui est imprimé sur la facture
            "taux_tva": f["taux_tva"],
        }
        print(f"✓ {chemin.name}")

    (SORTIE / "attendu.json").write_text(json.dumps(attendu, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n{len(attendu)} factures générées dans {SORTIE}")


if __name__ == "__main__":
    main()
