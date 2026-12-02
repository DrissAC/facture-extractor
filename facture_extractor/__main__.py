"""Point d'entrée en ligne de commande.

Usage :
    python -m facture_extractor factures/ -o factures.xlsx
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

from .export import exporter_excel
from .llm import ExtracteurLLM
from .pipeline import traiter_dossier


def main() -> int:
    load_dotenv()
    parser = argparse.ArgumentParser(description="Extrait les données de factures PDF vers Excel grâce à un LLM.")
    parser.add_argument("dossier", type=Path, help="Dossier contenant les factures PDF")
    parser.add_argument("-o", "--sortie", type=Path, default=Path("factures.xlsx"), help="Fichier Excel de sortie")
    parser.add_argument("-m", "--model", help="Modèle à utiliser (défaut : OPENAI_MODEL ou gpt-4.1-mini)")
    parser.add_argument("--sans-cache", action="store_true", help="Ignore le cache et ré-interroge le modèle")
    args = parser.parse_args()

    if not args.dossier.is_dir():
        print(f"Dossier introuvable : {args.dossier}", file=sys.stderr)
        return 1

    if not os.getenv("OPENAI_API_KEY"):
        print("Clé API manquante : renseignez OPENAI_API_KEY dans le fichier .env (voir .env.example).", file=sys.stderr)
        return 1

    extracteur = ExtracteurLLM(model=args.model)
    debut = time.perf_counter()

    resultats = traiter_dossier(
        args.dossier,
        extraire=extracteur.extraire,
        utiliser_cache=not args.sans_cache,
        on_progress=lambda i, n, nom: print(f"[{i}/{n}] {nom}"),
    )
    if not resultats:
        print("Aucun PDF trouvé.")
        return 1

    exporter_excel(resultats, args.sortie)

    ok = sum(r.statut == "OK" for r in resultats)
    a_verifier = sum(r.statut == "À vérifier" for r in resultats)
    erreurs = sum(r.statut == "Erreur" for r in resultats)
    print(
        f"\n{len(resultats)} factures traitées en {time.perf_counter() - debut:.1f} s "
        f"— {ok} OK, {a_verifier} à vérifier, {erreurs} en erreur"
    )
    for r in resultats:
        for rq in r.remarques:
            print(f"  ⚠ {r.fichier} : {rq}")
    print(f"→ {args.sortie}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
