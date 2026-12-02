"""Mesure la précision de l'extraction en comparant l'Excel produit
aux valeurs attendues (factures_demo/attendu.json).

Usage : python scripts/evaluer.py factures.xlsx
"""

from __future__ import annotations

import json
import sys
from datetime import date, datetime
from pathlib import Path

import pandas as pd

RACINE = Path(__file__).resolve().parent.parent
CHAMPS = {
    "fournisseur": "Fournisseur",
    "siret": "SIRET",
    "numero_facture": "N° facture",
    "date_facture": "Date",
    "date_echeance": "Échéance",
    "montant_ht": "HT (€)",
    "montant_tva": "TVA (€)",
    "montant_ttc": "TTC (€)",
    "taux_tva": "Taux TVA (%)",
}


def normaliser(v):
    if v is None or (isinstance(v, float) and pd.isna(v)) or v is pd.NaT:
        return None
    if isinstance(v, (datetime, pd.Timestamp)):
        return v.date().isoformat()
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, (int, float)):
        return round(float(v), 2)
    s = str(v).strip().lower()
    return "".join(c for c in s if c.isdigit()) if s.replace(" ", "").isdigit() else s


def main() -> int:
    excel = Path(sys.argv[1] if len(sys.argv) > 1 else "factures.xlsx")
    attendu = json.loads((RACINE / "factures_demo" / "attendu.json").read_text(encoding="utf-8"))
    df = pd.read_excel(excel, sheet_name="Factures", dtype={"SIRET": str, "N° facture": str})
    df = df[df["Fichier"].isin(attendu)].set_index("Fichier")

    justes = total = 0
    for fichier, valeurs in attendu.items():
        if fichier not in df.index:
            print(f"✗ {fichier} : absent de l'export")
            total += len(CHAMPS)
            continue
        for champ, colonne in CHAMPS.items():
            total += 1
            obtenu, voulu = normaliser(df.at[fichier, colonne]), normaliser(valeurs[champ])
            if obtenu == voulu:
                justes += 1
            else:
                print(f"✗ {fichier} · {champ} : obtenu {obtenu!r}, attendu {voulu!r}")

    print(f"\nPrécision : {justes}/{total} champs corrects ({100 * justes / total:.1f} %)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
