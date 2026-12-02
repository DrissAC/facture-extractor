"""Export Excel mis en forme : une feuille de synthèse + une feuille d'anomalies."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .schema import ResultatFacture

COLONNES = {
    "fichier": "Fichier",
    "statut": "Statut",
    "fournisseur": "Fournisseur",
    "siret": "SIRET",
    "numero_facture": "N° facture",
    "date_facture": "Date",
    "date_echeance": "Échéance",
    "montant_ht": "HT (€)",
    "taux_tva": "Taux TVA (%)",
    "montant_tva": "TVA (€)",
    "montant_ttc": "TTC (€)",
    "devise": "Devise",
    "source": "Source",
}

ENTETE = PatternFill("solid", fgColor="1F3A5F")
A_VERIFIER = PatternFill("solid", fgColor="FFF2CC")
ERREUR = PatternFill("solid", fgColor="F8D7DA")


def resultats_vers_dataframe(resultats: list[ResultatFacture]) -> pd.DataFrame:
    lignes = []
    for r in resultats:
        ligne = {"fichier": r.fichier, "statut": r.statut, "source": r.source}
        if r.facture:
            ligne |= r.facture.model_dump()
        lignes.append(ligne)
    df = pd.DataFrame(lignes).reindex(columns=list(COLONNES))
    for col in ("date_facture", "date_echeance"):
        df[col] = pd.to_datetime(df[col], errors="coerce").dt.date
    return df.rename(columns=COLONNES)


def exporter_excel(resultats: list[ResultatFacture], chemin: Path) -> None:
    df = resultats_vers_dataframe(resultats)
    anomalies = pd.DataFrame(
        [{"Fichier": r.fichier, "Statut": r.statut, "Remarque": rq} for r in resultats for rq in r.remarques],
        columns=["Fichier", "Statut", "Remarque"],
    )

    with pd.ExcelWriter(chemin, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name="Factures", index=False)
        anomalies.to_excel(writer, sheet_name="Anomalies", index=False)

    _mettre_en_forme(chemin, nb_lignes=len(df))


def _mettre_en_forme(chemin: Path, nb_lignes: int) -> None:
    wb = load_workbook(chemin)
    noms = list(COLONNES.values())

    for ws in wb.worksheets:
        for cell in ws[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = ENTETE
            cell.alignment = Alignment(horizontal="center", vertical="center")
        ws.freeze_panes = "A2"
        # Impression : paysage, tient sur une page en largeur.
        ws.page_setup.orientation = "landscape"
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
        ws.auto_filter.ref = ws.dimensions
        for i, col in enumerate(ws.columns, start=1):
            largeur = max(len(str(c.value or "")) for c in col)
            ws.column_dimensions[get_column_letter(i)].width = min(max(largeur + 2, 12), 70)

    ws = wb["Factures"]
    idx = {nom: noms.index(nom) + 1 for nom in noms}

    for row in ws.iter_rows(min_row=2, max_row=nb_lignes + 1):
        statut = row[idx["Statut"] - 1].value
        if statut != "OK":
            for cell in row:
                cell.fill = ERREUR if statut == "Erreur" else A_VERIFIER
        for nom in ("HT (€)", "TVA (€)", "TTC (€)"):
            ws.column_dimensions[get_column_letter(idx[nom])].width = 14
            row[idx[nom] - 1].number_format = '#,##0.00 "€"'
        for nom in ("Date", "Échéance"):
            row[idx[nom] - 1].number_format = "DD/MM/YYYY"

    # Ligne de totaux avec de vraies formules Excel.
    total = nb_lignes + 2
    ws.cell(total, 1, "TOTAL").font = Font(bold=True)
    for nom in ("HT (€)", "TVA (€)", "TTC (€)"):
        lettre = get_column_letter(idx[nom])
        c = ws.cell(total, idx[nom], f"=SUM({lettre}2:{lettre}{nb_lignes + 1})")
        c.font = Font(bold=True)
        c.number_format = '#,##0.00 "€"'

    wb.save(chemin)
