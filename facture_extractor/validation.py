"""Contrôles de cohérence sur les données extraites.

Un LLM peut se tromper : chaque facture est vérifiée avant export,
et celles qui posent problème sont marquées « À vérifier ».
"""

from __future__ import annotations

from datetime import date

from .schema import Facture

TOLERANCE = 0.02  # écart d'arrondi accepté, en euros
TAUX_TVA_FRANCE = {0.0, 2.1, 5.5, 10.0, 20.0}


def _parse_date(valeur: str | None) -> date | None:
    if not valeur:
        return None
    try:
        return date.fromisoformat(valeur)
    except ValueError:
        return None


def controler(f: Facture) -> list[str]:
    """Retourne la liste des anomalies détectées (vide si tout est cohérent)."""
    anomalies: list[str] = []

    ecart = round(f.montant_ht + f.montant_tva - f.montant_ttc, 2)
    if abs(ecart) > TOLERANCE:
        anomalies.append(
            f"HT + TVA ≠ TTC ({f.montant_ht:.2f} + {f.montant_tva:.2f} ≠ {f.montant_ttc:.2f}, écart {ecart:+.2f} €)"
        )

    if f.taux_tva is not None:
        if f.taux_tva not in TAUX_TVA_FRANCE:
            anomalies.append(f"Taux de TVA inhabituel : {f.taux_tva} %")
        elif f.montant_ht and abs(f.montant_ht * f.taux_tva / 100 - f.montant_tva) > max(TOLERANCE, 0.01 * f.montant_tva):
            # Peut être normal en cas de taux multiples : simple alerte.
            anomalies.append(f"Montant de TVA incohérent avec le taux de {f.taux_tva} %")

    d_facture = _parse_date(f.date_facture)
    if d_facture is None:
        anomalies.append(f"Date de facture illisible : {f.date_facture!r}")
    elif d_facture > date.today():
        anomalies.append(f"Date de facture dans le futur : {d_facture}")

    d_echeance = _parse_date(f.date_echeance)
    if f.date_echeance and d_echeance is None:
        anomalies.append(f"Date d'échéance illisible : {f.date_echeance!r}")
    elif d_facture and d_echeance and d_echeance < d_facture:
        anomalies.append("Échéance antérieure à la date de facture")

    if f.siret:
        chiffres = "".join(c for c in f.siret if c.isdigit())
        if len(chiffres) not in (9, 14):
            anomalies.append(f"SIRET/SIREN invalide : {f.siret}")

    if f.montant_ttc <= 0:
        anomalies.append("Montant TTC nul ou négatif (avoir ?)")

    return anomalies


def trouver_doublons(factures: list[tuple[str, Facture]]) -> dict[str, str]:
    """Repère les factures en double (même fournisseur + même numéro).

    Retourne {fichier_doublon: fichier_original}.
    """
    vus: dict[tuple[str, str], str] = {}
    doublons: dict[str, str] = {}
    for fichier, f in factures:
        cle = (f.fournisseur.strip().lower(), f.numero_facture.strip().lower())
        if cle in vus:
            doublons[fichier] = vus[cle]
        else:
            vus[cle] = fichier
    return doublons
