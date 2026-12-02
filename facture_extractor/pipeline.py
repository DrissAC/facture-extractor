"""Orchestration : lecture → extraction LLM (avec cache) → contrôles."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Callable

from .pdf_reader import lire_pdf
from .schema import Facture, ResultatFacture
from .validation import controler, trouver_doublons

CACHE_DIR = Path(".cache")


def _empreinte(chemin: Path) -> str:
    return hashlib.sha256(chemin.read_bytes()).hexdigest()[:16]


def traiter_dossier(
    dossier: Path,
    extraire: Callable,
    utiliser_cache: bool = True,
    on_progress: Callable[[int, int, str], None] | None = None,
) -> list[ResultatFacture]:
    """Traite tous les PDF d'un dossier.

    `extraire` reçoit un ContenuPDF et renvoie une Facture
    (injecté pour pouvoir tester sans appeler l'API).
    """
    fichiers = sorted(p for p in dossier.iterdir() if p.suffix.lower() == ".pdf")
    if utiliser_cache:
        CACHE_DIR.mkdir(exist_ok=True)

    resultats: list[ResultatFacture] = []
    for i, chemin in enumerate(fichiers, start=1):
        if on_progress:
            on_progress(i, len(fichiers), chemin.name)
        resultats.append(_traiter_fichier(chemin, extraire, utiliser_cache))

    # Contrôle transversal : doublons entre factures.
    extraites = [(r.fichier, r.facture) for r in resultats if r.facture]
    for doublon, original in trouver_doublons(extraites).items():
        r = next(r for r in resultats if r.fichier == doublon)
        r.remarques.append(f"Doublon probable de {original}")
        if r.statut == "OK":
            r.statut = "À vérifier"

    return resultats


def _traiter_fichier(chemin: Path, extraire: Callable, utiliser_cache: bool) -> ResultatFacture:
    resultat = ResultatFacture(fichier=chemin.name)
    cache = CACHE_DIR / f"{_empreinte(chemin)}.json"

    try:
        if utiliser_cache and cache.exists():
            data = json.loads(cache.read_text(encoding="utf-8"))
            resultat.facture = Facture.model_validate(data["facture"])
            resultat.source = data["source"]
        else:
            contenu = lire_pdf(chemin)
            resultat.source = "image" if contenu.est_scanne else "texte"
            resultat.facture = extraire(contenu)
            if utiliser_cache:
                cache.write_text(
                    json.dumps({"facture": resultat.facture.model_dump(), "source": resultat.source}, ensure_ascii=False),
                    encoding="utf-8",
                )
    except Exception as e:  # un fichier en échec ne bloque pas le lot
        resultat.statut = "Erreur"
        resultat.remarques.append(f"Extraction impossible : {e}")
        return resultat

    resultat.remarques = controler(resultat.facture)
    if resultat.remarques:
        resultat.statut = "À vérifier"
    return resultat
